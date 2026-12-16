from rest_framework import generics, viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.exceptions import APIException, NotFound, PermissionDenied
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser
from django.db import IntegrityError, transaction
from django.db.models import Prefetch
from django.http import HttpResponse
from django.utils.cache import get_conditional_response
from django.utils import timezone
from drf_spectacular.utils import extend_schema
import json
import uuid
from .difficulty import LEVEL_BY_LABEL
from .models import (
    Subject, Problem, Choice, QuizSession, QuizAnswer,
)
from .serializers import (
    SubjectSerializer, ProblemSerializer, ProblemAdminSerializer, ProblemDisplaySerializer,
    AnswerExplanationSerializer, QuizSessionSerializer, QuizSessionDetailSerializer,
    SubmitAnswerSerializer, MediaAssetSerializer, ImageUploadSerializer, SubjectDeletionSummarySerializer
)
from .services import ProblemService, QuizService
from .services.subject_cache import invalidate_subject_caches, subject_learner_ids
from .services.subject_deletion import SubjectInUseError, delete_subject, get_subject_deletion_summary
from .services.quiz_service import (
    ActiveSessionConflictError, IdempotencyKeyReusedError, spaced_repetition_service,
)
from .selectors import media_asset_data, visible_media_assets
from .services.tenant_scope import available_problems, available_subjects, scope_to_user_org
from .services.user_subject_service import add_subject_to_org_members
from .utils import ALLOWED_IMAGE_FORMATS
from core.cache_service import cache_service
from core.exceptions import create_error_response
from core.subject_service import subject_service
from common.mixins import MultipartFormDataMixin


# 同じ組織に同じ名前の科目があるとき（作成・更新で同じ文・I541）
DUPLICATE_SUBJECT_NAME = '同名の科目が既に存在します'
SUBJECT_IN_USE_MESSAGE = 'ほかの科目の問題がこの科目の画像を使っているため、削除できません'


class SubjectInUse(APIException):
    """ほかの科目の問題がこの科目の画像を使っていて消せない（今の状態と食い違う操作なので 409・I753）"""
    status_code = status.HTTP_409_CONFLICT
    default_detail = SUBJECT_IN_USE_MESSAGE
    default_code = 'subject_in_use'


class IsOrgAdmin(permissions.BasePermission):
    """組織管理者（role='admin'）のみを許可するパーミッション

    ひとりで使う人は「公式」の組織の一般のメンバー（role='user'）なので断られる（科目・問題は読むだけ・
    設計書 9.1・I734）。この判定から role を外さない。組織の無い管理者は通し、読み書きの絞り込みで何も当たらない（I446）
    """
    message = '管理者権限が必要です'

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.role == 'admin')


class SubjectViewSet(viewsets.ModelViewSet):
    serializer_class = SubjectSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        # 統一サービスを使用して組織フィルタリング付きで取得
        return subject_service.get_user_subjects(
            self.request.user,
            use_cache=True,
            annotate_count=True
        )

    def get_permissions(self):
        """参照(list/retrieve)は認証ユーザー、更新系(create/update/partial_update/destroy)は
        組織管理者(role=='admin')限定（I104）。未認証の公開の科目一覧（public）は I668 で撤去した。"""
        if self.action in ('create', 'update', 'partial_update', 'destroy', 'deletion_summary'):
            return [permissions.IsAuthenticated(), IsOrgAdmin()]
        return [permissions.IsAuthenticated()]

    def perform_create(self, serializer):
        import uuid as _uuid
        from django.db import transaction
        from django.utils.text import slugify

        name = serializer.validated_data.get('name', '')
        slug = slugify(name)
        if not slug:
            slug = f"s-{str(_uuid.uuid4())[:8]}"

        org_id = self.request.user.organization_id
        base_slug, counter = slug, 2
        while Subject.objects.filter(slug=slug, organization_id=org_id).exists():
            slug = f"{base_slug}-{counter}"
            counter += 1

        try:
            with transaction.atomic():
                serializer.save(organization_id=org_id, slug=slug)
                # 作った時点の組織の全員の学ぶ科目に入れる（科目の作成と同じトランザクション・I543）
                add_subject_to_org_members(subject=serializer.instance, granted_by=self.request.user)
                subject_service.invalidate_cache(org_id)
                # 画像は DB に保存するので、科目ごとのフォルダは作らない（I587）
        except IntegrityError:
            raise DRFValidationError({'name': [DUPLICATE_SUBJECT_NAME]})

    def perform_update(self, serializer):
        try:
            with transaction.atomic():
                serializer.save()
        except IntegrityError:
            # 同じ組織の別の科目と同じ名前（unique_together の name・organization）。作成と同じ文（I541）
            raise DRFValidationError({'name': [DUPLICATE_SUBJECT_NAME]})
        # 科目の一覧・問題の一覧（科目名を含む・I541）と、この科目の問題の復習のカードを持つ人の取り置き
        # （科目名を含む・I753）を、確定の後に消す
        subject = serializer.instance
        org_id, subject_id = subject.organization_id, subject.id
        learner_ids = subject_learner_ids(subject=subject)
        transaction.on_commit(lambda: invalidate_subject_caches(
            org_id=org_id, subject_id=subject_id, learner_ids=learner_ids))

    def perform_destroy(self, instance):
        # 問題・解答などの記録ごと 1 つのトランザクションで消し、確定の後にキャッシュを消す（I541）
        try:
            delete_subject(subject=instance, deleted_by=self.request.user)
        except SubjectInUseError:
            raise SubjectInUse()

    @extend_schema(responses=SubjectDeletionSummarySerializer)
    @action(detail=True, methods=['get'], url_path='deletion-summary')
    def deletion_summary(self, request, pk=None):
        """科目を消すと一緒に消える問題・解答・学ぶ人の数（組織の管理者だけ・get_permissions・I541）"""
        summary = get_subject_deletion_summary(subject=self.get_object())
        return Response(SubjectDeletionSummarySerializer(summary).data)


class ProblemViewSet(MultipartFormDataMixin, viewsets.ModelViewSet):
    """
    問題管理API（イシュー#031対応: 画像アップロード機能追加）

    Notes:
        - ページネーション: 無効（フロントエンドでクライアントサイドページネーション実装）
        - キャッシュ: user_idベースで分離（全データをキャッシュ）
        - 画像アップロード: multipart/form-data対応（問題登録時）
        - QueryDict変換: MultipartFormDataMixinで自動処理
    """
    # I078: 管理経路のみ is_correct 露出（I102 で admin 限定のため無条件切替でよい）
    serializer_class = ProblemAdminSerializer
    # I102: 問題管理は組織管理者（role=='admin'）限定。参照・更新系・AI生成・画像の
    # 全アクションに一律適用（custom action に permission override は無い）。
    permission_classes = [permissions.IsAuthenticated, IsOrgAdmin]
    pagination_class = None  # ページネーション無効化
    parser_classes = [MultiPartParser, FormParser]  # 画像アップロード対応

    # multipart/form-dataでリストとして受け取るフィールド
    multipart_list_fields = ['choices']

    def get_queryset(self):
        # 利用者の組織の未削除の問題（組織に属さない利用者は空・全体共有の科目は含めない・I446）
        queryset = available_problems(self.request.user)

        # クエリパラメータによるフィルタリング
        subject_id = self.request.query_params.get('subject')
        difficulty = self.request.query_params.get('difficulty')

        if subject_id:
            queryset = queryset.filter(subject_id=subject_id)
        if difficulty:
            # フロントエンドから送られる文字列('easy', 'medium', 'hard')を数値に変換
            difficulty_value = LEVEL_BY_LABEL.get(difficulty)
            if difficulty_value:
                queryset = queryset.filter(difficulty=difficulty_value)

        return queryset.select_related('subject').prefetch_related('choices')

    def list(self, request, *args, **kwargs):
        """
        問題一覧取得（全データ返却）

        Returns:
            配列形式: [{"id": 1, ...}, {"id": 2, ...}, ...]

        Future Improvement:
            データ量が増加した場合（500件以上）は、カーソルページネーションへの
            移行を検討。その際はフロントエンドも合わせて改修が必要。
        """
        import logging
        from django.utils import timezone

        logger = logging.getLogger(__name__)
        start_time = timezone.now()

        subject_id = request.query_params.get('subject')
        difficulty = request.query_params.get('difficulty')

        # キャッシュから問題一覧を取得を試みる
        cached_problems = cache_service.get_problems_cache(
            subject_id=int(subject_id) if subject_id else None,
            difficulty=difficulty,
            user_id=request.user.id
        )

        if cached_problems is not None:
            return Response(cached_problems)

        # ページネーションを無効化して全データを取得
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        response_data = serializer.data

        # 全データをキャッシュに保存
        cache_service.set_problems_cache(
            response_data,
            subject_id=int(subject_id) if subject_id else None,
            difficulty=difficulty,
            user_id=request.user.id
        )

        # パフォーマンス監視
        elapsed = (timezone.now() - start_time).total_seconds()
        if elapsed > 2.0:
            logger.warning(
                f"Slow API response: /api/problems/ took {elapsed:.2f}s "
                f"(subject_id={subject_id}, count={len(response_data)})"
            )

        return Response(response_data)

    def perform_create(self, serializer):
        """
        問題作成（イシュー#031対応: 画像アップロード機能統合）

        処理フロー:
            1. バリデーション済みデータの取得
            2. 画像ファイルの取得（問題用・解説用）
            3. ProblemServiceによる一括作成（トランザクション管理）
            4. キャッシュ無効化
        """
        from problems.services import ProblemService

        # バリデーション済みデータ
        validated_data = serializer.validated_data

        # I103: 越境 subject への作成を拒否（テナント境界）。シリアライザ（OrgSubjectField）が
        # 先に存在しない科目と同じ 400 で断るので、ここは多層防御（I446）。
        # subject は Problem.subject=NOT NULL・serializer required のため create 時は必ず存在。
        subject = validated_data['subject']
        if subject.organization_id != self.request.user.organization_id:
            raise PermissionDenied('他組織の科目には問題を作成できません')

        # 画像ファイルの取得（multipart/form-data）
        question_images = []
        explanation_images = []

        # 問題用画像（最大5枚）
        for i in range(1, 6):
            image_key = f'question_image_{i}'
            if image_key in self.request.FILES:
                question_images.append(self.request.FILES[image_key])

        # 解説用画像（最大5枚）
        for i in range(1, 6):
            image_key = f'explanation_image_{i}'
            if image_key in self.request.FILES:
                explanation_images.append(self.request.FILES[image_key])

        # ProblemServiceを使用して問題・画像を一括作成
        instance = ProblemService.create_problem_with_images(
            validated_data=validated_data,
            question_images=question_images if question_images else None,
            explanation_images=explanation_images if explanation_images else None,
            created_by_user=self.request.user
        )

        # 問題作成時に関連キャッシュを無効化
        cache_service.invalidate_problems_cache(instance.subject.id)

        # シリアライザーにインスタンスを設定（レスポンス用）
        serializer.instance = instance

    def perform_update(self, serializer):
        """
        問題更新（イシュー#073対応: 画像差分の一括更新）

        処理フロー:
            1. SEC-1: subject の他組織付け替えを拒否
            2. 新規ファイル・order 配列の取り出し（multipart）
            3. ProblemService による差分更新（追加・削除・並び替え・トランザクション）
            4. キャッシュ無効化
        """
        from rest_framework.exceptions import ValidationError as DRFValidationError
        from problems.services import ProblemService

        instance = serializer.instance
        validated_data = serializer.validated_data
        request = self.request

        # 1. SEC-1: subject の他組織付け替えを拒否（越境データ注入・越境ファイル書き込み防止）。
        #    シリアライザ（OrgSubjectField）が先に存在しない科目と同じ 400 で断るので、ここは多層防御（I446）
        new_subject = validated_data.get('subject')
        if new_subject and new_subject.organization_id != request.user.organization_id:
            raise DRFValidationError({'subject': ['他組織の科目には変更できません']})

        # 2. 新規ファイル収集（question_image_* / explanation_image_*）
        question_files = {
            key: request.FILES[key]
            for key in request.FILES
            if key.startswith('question_image_')
        }
        explanation_files = {
            key: request.FILES[key]
            for key in request.FILES
            if key.startswith('explanation_image_')
        }

        # order 配列のパース（フィールド非送信は None＝当該種別無変更）
        def parse_order(field):
            raw = request.data.get(field)
            if raw is None:
                return None
            if isinstance(raw, list):
                return raw
            try:
                parsed = json.loads(raw)
            except (json.JSONDecodeError, TypeError):
                raise DRFValidationError({field: ['不正なJSON形式です']})
            if not isinstance(parsed, list):
                raise DRFValidationError({field: ['画像の順序指定はJSON配列で指定してください']})
            return parsed

        question_order = parse_order('question_images_order')
        explanation_order = parse_order('explanation_images_order')

        # 3. 差分更新（トランザクション管理）
        instance = ProblemService.update_problem_with_images(
            problem=instance,
            validated_data=validated_data,
            question_files=question_files,
            explanation_files=explanation_files,
            question_order=question_order,
            explanation_order=explanation_order,
        )

        # 4. 問題更新時に関連キャッシュを無効化
        cache_service.invalidate_problems_cache(instance.subject.id)
        serializer.instance = instance

    def perform_destroy(self, instance):
        from problems.services import ProblemService
        subject_id = instance.subject.id
        # 問題削除（論理削除 + 実ファイル即時物理削除）
        ProblemService.delete_problem(instance)
        # 問題削除時に関連キャッシュを無効化
        cache_service.invalidate_problems_cache(subject_id)

    @action(detail=False, methods=['post'])
    def generate_ai(self, request):
        """AI問題生成エンドポイント"""
        from .ai_generator import AIQuestionGenerator
        from core.monitoring import UserActivityMonitor

        subject_id = request.data.get('subject_id')
        difficulty = request.data.get('difficulty', 'medium')
        problem_type = request.data.get('problem_type', 'multiple_choice')
        count = request.data.get('count', 1)
        topic = request.data.get('topic')
        save_to_db = request.data.get('save_to_db', True)

        if not subject_id:
            return Response({
                'error': '科目IDが必要です'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            # 他組織・全体共有の科目は、存在しない科目と同じ 404（save_to_db に関わらず生成前に停止・I446）
            subject = available_subjects(request.user).get(id=subject_id)
        except Subject.DoesNotExist:
            return Response({
                'error': '指定された科目が見つかりません'
            }, status=status.HTTP_404_NOT_FOUND)

        try:
            # AI生成器の初期化
            generator = AIQuestionGenerator()

            # ユーザーアクティビティログ
            UserActivityMonitor.log_user_activity(
                user=request.user,
                activity_type='ai_generate_problems',
                details={
                    'subject_id': subject_id,
                    'difficulty': difficulty,
                    'count': count
                }
            )

            if count == 1:
                # 単一問題生成
                problem_data = generator.generate_problem(
                    subject=subject,
                    difficulty=difficulty,
                    problem_type=problem_type,
                    topic=topic
                )

                if save_to_db:
                    problem = self._save_ai_problem_to_db(problem_data, request.user)
                    cache_service.invalidate_problems_cache(subject.id)
                    return Response({
                        'success': True,
                        'problem': ProblemSerializer(problem).data
                    })
                else:
                    return Response({
                        'success': True,
                        'problem_data': problem_data
                    })

            else:
                # 複数問題生成
                problems_data = generator.generate_batch_problems(
                    subject=subject,
                    count=count
                )

                if save_to_db:
                    saved_problems = []
                    for problem_data in problems_data:
                        problem = self._save_ai_problem_to_db(problem_data, request.user)
                        saved_problems.append(problem)

                    cache_service.invalidate_problems_cache(subject.id)
                    return Response({
                        'success': True,
                        'problems': ProblemSerializer(saved_problems, many=True).data,
                        'count': len(saved_problems)
                    })
                else:
                    return Response({
                        'success': True,
                        'problems_data': problems_data,
                        'count': len(problems_data)
                    })

        except Exception as e:
            return Response({
                'error': f'AI問題生成に失敗しました: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def _save_ai_problem_to_db(self, problem_data, user):
        """生成された問題をデータベースに保存"""

        # Problemインスタンスの作成
        problem = Problem(
            title=problem_data['title'],
            description=problem_data['description'],
            problem_type=problem_data['problem_type'],
            difficulty=problem_data['difficulty'],
            subject=problem_data['subject'],
            estimated_time_minutes=problem_data.get('estimated_time_minutes', 5),
            explanation=problem_data.get('explanation', ''),
            created_by=user,
            created_at=timezone.now(),
            updated_at=timezone.now()
        )

        problem.save()

        # 問題形式別の追加データ（選択肢）
        if problem_data['problem_type'] == 'multiple_choice' and 'choices' in problem_data:
            choices_data = problem_data.get('choices', [])
            correct_answer = problem_data.get('correct_answer', '')

            for i, choice_text in enumerate(choices_data):
                choice = Choice(
                    problem=problem,
                    text=choice_text,
                    is_correct=(choice_text == correct_answer),
                    order=i
                )
                choice.save()

        return problem

    @action(detail=False, methods=['post'])
    def generate_adaptive(self, request):
        """適応的問題生成エンドポイント"""
        from .ai_generator import AIQuestionGenerator
        from core.monitoring import UserActivityMonitor

        subject_id = request.data.get('subject_id')

        if not subject_id:
            return Response({
                'error': '科目IDが必要です'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            # 他組織・全体共有の科目は、存在しない科目と同じ 404（I446）
            subject = available_subjects(request.user).get(id=subject_id)
        except Subject.DoesNotExist:
            return Response({
                'error': '指定された科目が見つかりません'
            }, status=status.HTTP_404_NOT_FOUND)

        try:
            # ユーザーの最近のパフォーマンス分析
            recent_performance = self._analyze_user_performance(request.user, subject)

            # AI生成器による適応的問題生成
            generator = AIQuestionGenerator()
            problem_data = generator.generate_adaptive_problem(
                user=request.user,
                subject=subject,
                recent_performance=recent_performance
            )

            # データベースに保存
            problem = self._save_ai_problem_to_db(problem_data, request.user)
            cache_service.invalidate_problems_cache(subject.id)

            # ユーザーアクティビティログ
            UserActivityMonitor.log_user_activity(
                user=request.user,
                activity_type='adaptive_problem_generation',
                details={
                    'subject_id': subject_id,
                    'problem_id': problem.id,
                    'performance_data': recent_performance
                }
            )

            return Response({
                'success': True,
                'problem': ProblemSerializer(problem).data,
                'adaptation_info': {
                    'user_accuracy': recent_performance.get('accuracy', 0),
                    'difficulty_selected': problem_data['difficulty'],
                    'weak_areas_targeted': recent_performance.get('weak_topics', [])
                }
            })

        except Exception as e:
            return Response({
                'error': f'適応的問題生成に失敗しました: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def _analyze_user_performance(self, user, subject):
        """ユーザーの最近のパフォーマンスを分析"""
        from django.db.models import Avg, Count
        from datetime import timedelta

        # 過去30日間のデータを分析
        recent_date = timezone.now() - timedelta(days=30)

        # 科目別の回答履歴
        recent_answers = QuizAnswer.objects.filter(
            session__user=user,
            problem__subject=subject,
            created_at__gte=recent_date
        )

        if not recent_answers.exists():
            return {
                'accuracy': 0.7,  # デフォルト値
                'weak_topics': [],
                'total_attempts': 0
            }

        # 正答率の計算
        accuracy = recent_answers.aggregate(
            accuracy=Avg('is_correct')
        )['accuracy'] or 0

        # 弱点トピックの分析（正答率が低い問題のキーワード）
        weak_problems = recent_answers.filter(is_correct=False)
        weak_topics = []

        # 簡易的な弱点分析（実際にはより詳細な分析が必要）
        weak_difficulties = weak_problems.values('problem__difficulty').annotate(
            count=Count('id')
        ).order_by('-count')

        for item in weak_difficulties[:3]:
            weak_topics.append(item['problem__difficulty'])

        return {
            'accuracy': float(accuracy),
            'weak_topics': weak_topics,
            'total_attempts': recent_answers.count(),
            'recent_performance': recent_answers.count()
        }

    @action(
        detail=True,
        methods=['post'],
        parser_classes=[MultiPartParser, FormParser],
        url_path='images/upload'
    )
    def upload_image(self, request, pk=None):
        """
        問題に画像を 1 枚足す（POST /api/problems/{problem_id}/images/upload/）

        Request (multipart/form-data): file（画像）・usage_kind（'problem' | 'explanation'）
        Response: 201 と MediaAsset。入力・画像の誤りは 400（custom_exception_handler の形）
        画面からは使われていない（作成・更新は ProblemViewSet の create・update が画像を受ける）
        """
        problem = self.get_object()  # 組織の管理者の、自分の組織の問題だけ（それ以外は 404）
        serializer = ImageUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        media_asset = ProblemService.add_image(
            problem=problem,
            image_file=serializer.validated_data['file'],
            usage_kind=serializer.validated_data['usage_kind'],
        )
        cache_service.invalidate_problems_cache(problem.subject_id)
        return Response(MediaAssetSerializer(media_asset).data, status=status.HTTP_201_CREATED)

    @action(
        detail=True,
        methods=['delete'],
        # UUID の形だけを受ける（配信の <uuid:asset_id> と同じ。形の違う値は経路で 404）
        url_path=r'images/delete/(?P<asset_id>[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})'
    )
    def delete_image(self, request, pk=None, asset_id=None):
        """
        問題から画像を 1 枚外す（DELETE /api/problems/{problem_id}/images/delete/{asset_id}/）

        Response: 200 と message。自分の問題の、自分の組織の画像の有効な紐づけが無ければ 404
        """
        problem = self.get_object()
        ProblemService.remove_image(problem=problem, asset_id=uuid.UUID(asset_id))
        cache_service.invalidate_problems_cache(problem.subject_id)
        return Response({'message': '画像を削除しました'}, status=status.HTTP_200_OK)


# 画像の応答の見出し（I587）。本人のブラウザにだけ持たせ、別のタブで開いてもスクリプトを動かさない
MEDIA_CACHE_CONTROL = 'private, max-age=3600'
MEDIA_SECURITY_HEADERS = {
    'X-Content-Type-Options': 'nosniff',
    'Content-Security-Policy': "default-src 'none'; sandbox",
    'Content-Disposition': 'inline',
}


class MediaAssetContentView(generics.GenericAPIView):
    """
    画像の中身を返す（GET /api/media/<asset_id>/・I587）

    ログインした利用者の組織の、消されていない画像だけを返す。それ以外は 404（他の組織の画像があることを知らせない）。
    同じ画像の 2 回目（If-None-Match）は、中身を読まずに 304 を返す（判定は Django・RFC 9110 の弱い比較）。
    """
    permission_classes = [permissions.IsAuthenticated]
    # 1 件を返すビューなので、一覧の絞り込み・並べ替え・ページ分けを効かせない（I587 F8。
    # 全体の OrderingFilter は serializer_class の無いビューで ?ordering= があると例外になる）
    filter_backends = []
    pagination_class = None
    lookup_field = 'id'
    lookup_url_kwarg = 'asset_id'

    def get_queryset(self):
        return visible_media_assets(self.request.user)

    def get(self, request, asset_id):
        asset = self.get_object()

        # checksum が空の行は ETag を付けない（違う画像が同じ ETag にならないように）
        etag = f'"{asset.checksum_sha256}"' if asset.checksum_sha256 else None
        response = get_conditional_response(request, etag=etag) if etag else None
        if response is None:
            data = media_asset_data(asset)
            if data is None:
                raise NotFound()
            mime = asset.mime_type if asset.mime_type in ALLOWED_IMAGE_FORMATS else 'application/octet-stream'
            response = HttpResponse(data, content_type=mime)
        # 304・412 にも付ける（I590 F9。中身の無い応答でも守りの見出しをそろえる）
        for header, value in MEDIA_SECURITY_HEADERS.items():
            response[header] = value
        if etag:
            response['ETag'] = etag
        response['Cache-Control'] = MEDIA_CACHE_CONTROL
        return response


IDEMPOTENCY_KEY_HEADER = 'Idempotency-Key'


class QuizSessionViewSet(viewsets.ModelViewSet):
    serializer_class = QuizSessionSerializer
    permission_classes = [permissions.IsAuthenticated]
    # セッションの書き換え・削除は API として提供しない（終了は end アクションのみ）
    http_method_names = ['get', 'post', 'head', 'options']

    def get_queryset(self):
        user = self.request.user
        # 他組織・全体共有の科目の回は存在しないものとして扱う（科目なしの回は残す・I446）
        sessions = QuizSession.objects.for_user(user)
        if self.action in ('retrieve', 'end'):
            # 回答を出す応答（QuizSessionDetailSerializer）は、組織の問題の回答だけを出す
            # （I166 より前のデータ・表示だけの絞り込み。回の件数・正解数の欄は変えない）
            answers = scope_to_user_org(
                QuizAnswer.objects.all(), user, subject_path='problem__subject')
            sessions = sessions.prefetch_related(Prefetch('answers', queryset=answers))
        return sessions

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return QuizSessionDetailSerializer
        return QuizSessionSerializer

    def create(self, request):
        raw_key = request.headers.get(IDEMPOTENCY_KEY_HEADER)
        try:
            client_request_id = uuid.UUID(raw_key) if raw_key is not None else None
        except ValueError:
            return create_error_response(
                '入力内容にエラーがあります',
                'Idempotency-Key は UUID 形式で指定してください',
                status.HTTP_400_BAD_REQUEST,
            )

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            session, created = QuizService.start_session(
                user=request.user,
                subject=serializer.validated_data.get('subject'),
                client_request_id=client_request_id,
                mode=serializer.validated_data.get('mode', QuizSession.MODE_NORMAL),
            )
        except IdempotencyKeyReusedError:
            return create_error_response(
                'Idempotency-Key が別の内容で使用されています',
                '新しいキーで再度お試しください',
                status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        except ActiveSessionConflictError:
            return create_error_response(
                'クイズの開始が競合しました',
                'しばらくしてから再度お試しください',
                status.HTTP_409_CONFLICT,
            )

        return Response(
            self.get_serializer(session).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @action(detail=True, methods=['get'])
    def next_problem(self, request, pk=None):
        """次の問題を取得"""
        session = self.get_object()

        if not session.is_active:
            return Response(
                {'error': 'Session is not active'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # サービス層を使用してビジネスロジックを実行
        picked = QuizService.get_next_problem(session)

        is_review = session.mode == QuizSession.MODE_REVIEW
        if not picked.problem and (is_review or picked.total_problems_in_subject > 0):
            # 回の問題を答え終えた（回を終えるのは画面が end を呼ぶ）。今日の復習は対象が無くなったら終わり、
            # いつものクイズ・苦手を優先は全部答えたら終わり（既出の問題は出し直さない・I540）
            return Response({
                'review_complete' if is_review else 'quiz_complete': True,
                'total_problems': session.total_problems,
                'completed_problems': session.completed_problems,
                'correct_answers': session.correct_answers,
            })

        if not picked.problem:
            return Response(
                {'error': 'No problems available in this subject'},
                status=status.HTTP_404_NOT_FOUND
            )

        # レスポンス作成
        serializer = ProblemDisplaySerializer(picked.problem)
        response_data = serializer.data
        response_data['total_problems_in_subject'] = picked.total_problems_in_subject
        # 苦手を優先の回で、解答が少なくいつもの順で出しているか（I466。ほかのモードは常に False）
        response_data['is_weak_fallback'] = picked.is_weak_fallback

        return Response(response_data)

    @action(detail=True, methods=['post'])
    def submit_answer(self, request, pk=None):
        session = self.get_object()

        if not session.is_active:
            return Response(
                {'error': 'Session is not active'},
                status=status.HTTP_400_BAD_REQUEST
            )

        serializer = SubmitAnswerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        problem_id = serializer.validated_data['problem_id']
        selected_choice_ids = serializer.validated_data.get('selected_choice_ids', [])
        text_answer = serializer.validated_data.get('text_answer', '')
        time_taken = serializer.validated_data.get('time_taken', 0)

        try:
            problem = QuizService.available_problems(
                session.user, session.subject
            ).get(id=problem_id)
        except Problem.DoesNotExist:
            return Response(
                {'error': 'Problem not found'},
                status=status.HTTP_404_NOT_FOUND
            )

        # Check if already answered
        if session.answers.filter(problem=problem).exists():
            return Response(
                {'error': 'Problem already answered'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # 回答・正誤・回の集計・復習の予定（間隔反復のカード）を 1 つのトランザクションで記録する
        # （カードの更新に失敗したら回答も残さず、回答とカードを食い違わせない）
        with transaction.atomic():
            # Create answer
            answer = QuizAnswer.objects.create(
                session=session,
                problem=problem,
                text_answer=text_answer,
                time_taken=time_taken
            )

            # Add selected choices
            if selected_choice_ids:
                choices = Choice.objects.filter(id__in=selected_choice_ids, problem=problem)
                answer.selected_choices.set(choices)

            # Check if answer is correct
            is_correct = False
            if problem.problem_type == 'text':
                # For text answers, this would need more sophisticated checking
                # For now, just mark as needs review
                is_correct = False
            else:
                correct_choices = set(problem.choices.filter(is_correct=True).values_list('id', flat=True))
                selected_choices = set(selected_choice_ids)
                is_correct = correct_choices == selected_choices

            answer.is_correct = is_correct
            answer.save()

            # Update session statistics
            session.completed_problems += 1
            if is_correct:
                session.correct_answers += 1

            # 無制限クイズのため、セッション完了チェックを削除
            # ユーザーが中断するまで問題を出し続ける
            # 集計列だけを保存する（別タブの開始が終了させた is_active を書き戻さない）
            session.save(update_fields=['completed_problems', 'correct_answers'])

            # 次の復習日を決める（その日の最初の回答だけ・problem は組織で絞って取ったもの）
            spaced_repetition_service(session.user).record_quiz_answer(
                problem, is_correct, time_taken)

            # 応答も同じトランザクションの中で作る（作るのに失敗したら回答・集計・復習の予定を残さない）
            result = {
                'is_correct': is_correct,
                **AnswerExplanationSerializer(problem).data,
                'correct_choices': list(problem.choices.filter(is_correct=True).values('id', 'text')),
                'session_complete': not session.is_active,
                'session': QuizSessionSerializer(session).data,  # 追加: 更新されたセッション情報
                'session_stats': {  # 後方互換性のため残す
                    'completed': session.completed_problems,
                    'total': session.total_problems,
                    'correct': session.correct_answers
                }
            }

        return Response(result)

    @action(detail=True, methods=['post'])
    def end(self, request, pk=None):
        session = self.get_object()

        if not session.is_active:
            return Response(
                {'error': 'Session is already ended'},
                status=status.HTTP_400_BAD_REQUEST
            )

        session.is_active = False
        session.ended_at = timezone.now()
        session.save(update_fields=['is_active', 'ended_at'])

        serializer = QuizSessionDetailSerializer(session)
        return Response(serializer.data)
