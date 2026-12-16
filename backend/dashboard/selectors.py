"""
ダッシュボードの数字（読み取り専用の集計・I473）

数字の出どころはクイズの答えの記録（QuizAnswer）だけ。QuizAnswer を読むのは _answers() の 1 か所に限り、
ほかの集計はすべてその戻り値から作る（本人の答えで、自組織の科目の問題へのものだけになる）。
日付は日本時間（settings.TIME_ZONE）で区切る。
"""
from datetime import date, datetime, time, timedelta
from typing import Optional

from django.contrib.auth import get_user_model
from django.db.models import QuerySet, Sum, Value
from django.db.models.functions import Coalesce, Least, TruncDate
from django.utils import timezone

from core.subject_service import subject_service
from problems.models import Problem, Subject
from problems.services.tenant_scope import available_problems
from problems.services.weakness import (
    ANSWER_SECONDS_CAP, WEAK_MIN_ANSWERED, answer_counts, is_weak, rate, rushed_mistakes,
    user_answers, weak_difficulties,
)

RECENT_DAYS = 7                     # 直近の日数（推移・「この 7 日間解いていない」）
LIST_LIMIT = 3                      # 間違いやすい分野・おすすめの最大件数
STREAK_WINDOW_DAYS = 365            # 連続日数を数えるときに 1 回で読む日数（1 回の行数の上限・I491）

KIND_WEAK = 'weak_subject'
KIND_UNSTUDIED = 'unstudied_subject'


def _answers(user) -> QuerySet:
    """本人の答えのうち、自組織の科目の問題へのもの（組織に属さない利用者は空。苦手を優先の出題と同じ読み方・I466）"""
    return user_answers(user)


def _counts() -> dict:
    """学習時間（1 問 300 秒まで）・解答数・正解数の集計式"""
    return {
        'study_seconds': Coalesce(
            Sum(Least('time_taken', Value(ANSWER_SECONDS_CAP))), 0),
        **answer_counts(),
    }


def _percent(value: float) -> int:
    """画面の Math.round と同じく、0.5 は切り上げる"""
    return int(value * 100 + 0.5)


def _start_of(day: date) -> datetime:
    """その日（日本時間）の 0 時"""
    return timezone.make_aware(datetime.combine(day, time.min))


def _with_rate(counts: dict) -> dict:
    return {**counts, 'accuracy_rate': rate(counts['correct_count'], counts['answered_count'])}


COUNT_KEYS = ('study_seconds', 'answered_count', 'correct_count')
ZERO_COUNTS = dict.fromkeys(COUNT_KEYS, 0)


def _between(answers: QuerySet, first: date, last: date) -> QuerySet:
    """first〜last（両端を含む・日本時間）の答え"""
    return answers.filter(answered_at__gte=_start_of(first),
                          answered_at__lt=_start_of(last + timedelta(days=1)))


def _daily_rows(answers: QuerySet, first: date, last: date) -> dict:
    """first〜last の日ごとの学習時間・解答数・正解数（答えのある日だけ・1 クエリ）"""
    rows = (
        _between(answers, first, last)
        .annotate(day=TruncDate('answered_at'))
        .values('day')
        .annotate(**_counts())
        .order_by()  # 既定の並び（answered_at）で GROUP BY が崩れないように外す
    )
    return {row['day']: {key: row[key] for key in COUNT_KEYS} for row in rows}


def _last_days(answers: QuerySet, today: date) -> list:
    """今日を含む直近 7 日（古い順・答えが無い日も 0 で必ず 7 件）"""
    first = today - timedelta(days=RECENT_DAYS - 1)
    by_day = _daily_rows(answers, first, today)
    days = []
    for offset in range(RECENT_DAYS):
        day = first + timedelta(days=offset)
        days.append({'date': day.isoformat(), **by_day.get(day, ZERO_COUNTS)})
    return days


def _answer_days(answers: QuerySet, first: date, last: date) -> set:
    """first〜last（両端を含む・日本時間）の、答えのある日（1 クエリ・行数は日数まで）"""
    return set(
        _between(answers, first, last)
        .annotate(day=TruncDate('answered_at'))
        .values_list('day', flat=True)
        .order_by()
        .distinct()
    )


def _current_streak(answers: QuerySet, today: date, *, window_days: int = STREAK_WINDOW_DAYS) -> int:
    """
    答えのある日が今日（今日がまだなら昨日）から何日続いているか（頭打ちにしない・I491）

    window_days 日ずつ読み、連続がその窓の始まりの日まで続いたときだけ、その前の窓を読み足す。
    ふつうは 1 クエリで、1 回に読む行数は window_days まで。最初の答えより前の窓は空なので必ず終わる。
    """
    if window_days < 2:
        # 今日がまだのとき、昨日が最初の窓に入っている必要がある
        raise ValueError('window_days は 2 以上にしてください')
    first = today - timedelta(days=window_days - 1)
    days = _answer_days(answers, first, today)
    cursor = today if today in days else today - timedelta(days=1)
    streak = 0
    while True:
        while cursor >= first and cursor in days:
            streak += 1
            cursor -= timedelta(days=1)
        if cursor >= first:  # 窓の中で途切れた
            return streak
        # 窓の始まりまで続いた → その前の窓を読む
        last = first - timedelta(days=1)
        first = last - timedelta(days=window_days - 1)
        days = _answer_days(answers, first, last)


def _weak_subjects(answers: QuerySet) -> list:
    """5 問以上答えた科目のうち、正答率 70% 未満を低い順（同じなら科目名順）に 3 件"""
    rows = (
        answers.values('problem__subject_id', 'problem__subject__name')
        .annotate(**answer_counts())
        .filter(answered_count__gte=WEAK_MIN_ANSWERED)
        .order_by()
    )
    weak = [
        {
            'subject_id': row['problem__subject_id'],
            'subject_name': row['problem__subject__name'],
            'answered_count': row['answered_count'],
            'accuracy_rate': rate(row['correct_count'], row['answered_count']),
        }
        for row in rows
        if is_weak(row['answered_count'], row['correct_count'])
    ]
    weak.sort(key=lambda w: (w['accuracy_rate'], w['subject_name']))
    return weak[:LIST_LIMIT]


def _recommendations(user, answers: QuerySet, weak: list, today: date) -> list:
    """
    おすすめ（最大 3 件）: 間違いやすい分野の科目 → 利用者が選んだ科目のうち、
    この 7 日間に答えが無く、自組織の未削除の問題がある科目（科目名順）

    クエリ数をデータの量で変えないため、件数が足りていても候補の集計は省かない。
    """
    recent_from = _start_of(today - timedelta(days=RECENT_DAYS - 1))
    recent_subject_ids = set(
        answers.filter(answered_at__gte=recent_from)
        .values_list('problem__subject_id', flat=True)
        .order_by()
        .distinct()
    )
    selected = list(subject_service.get_user_selected_subjects(user, use_cache=True))
    # 組織の問題の全体ではなく、選んだ科目の問題だけを見る
    subjects_with_problems = set(
        available_problems(user).filter(subject__in=selected)
        .values_list('subject_id', flat=True).order_by().distinct())

    recommendations = [
        {
            'kind': KIND_WEAK,
            'subject_id': w['subject_id'],
            'subject_name': w['subject_name'],
            'reason': f"正答率が {_percent(w['accuracy_rate'])}% です。復習しましょう",
        }
        for w in weak
    ]
    weak_ids = {w['subject_id'] for w in weak}
    for subject in selected:
        if (subject.id in weak_ids or subject.id in recent_subject_ids
                or subject.id not in subjects_with_problems):
            continue
        recommendations.append({
            'kind': KIND_UNSTUDIED,
            'subject_id': subject.id,
            'subject_name': subject.name,
            'reason': f'この {RECENT_DAYS} 日間、解いていません',
        })
    return recommendations[:LIST_LIMIT]


def build_overview(user, subject=None, *, now: Optional[datetime] = None) -> dict:
    """
    GET /api/dashboard/overview/ の中身（形は serializers.OverviewSerializer）

    subject があれば、今日・連続日数・直近 7 日・全期間の数字をその科目だけで数える。
    間違いやすい分野とおすすめは、科目をまたいで比べる一覧なので常に全科目から出す。
    now は日付の境界を確かめるテストのため（省略時は今）。
    """
    now = now or timezone.now()
    today = timezone.localdate(now)
    answers = _answers(user)
    scoped = answers.filter(problem__subject=subject) if subject is not None else answers

    last_days = _last_days(scoped, today)
    today_counts = {k: v for k, v in last_days[-1].items() if k != 'date'}
    totals = scoped.aggregate(**answer_counts())
    weak = _weak_subjects(answers)

    return {
        'has_data': totals['answered_count'] > 0,
        'today': _with_rate(today_counts),
        'streak': {'current_days': _current_streak(scoped, today)},
        'totals': _with_rate(totals),
        'last_7_days': last_days,
        'weak_subjects': weak,
        'recommendations': _recommendations(user, answers, weak, today),
        # 難易度別の苦手・急いだ間違いも、科目をまたいで見る傾向なので全科目から出す（I466）
        'weak_difficulties': weak_difficulties(answers),
        'rushed_mistakes': rushed_mistakes(answers, now),
    }


# ---- 学習統計（analytics・I488）----
TREND_DAY_MAX_DAYS = 31     # days がこれ以下なら日ごと
TREND_WEEK_MAX_DAYS = 180   # days がこれ以下なら週ごと（月曜始まり）、超えたら月ごと

GRANULARITY_DAY = 'day'
GRANULARITY_WEEK = 'week'
GRANULARITY_MONTH = 'month'


def _granularity(days: int) -> str:
    """期間の日数から、推移の区切りを決める"""
    if days <= TREND_DAY_MAX_DAYS:
        return GRANULARITY_DAY
    if days <= TREND_WEEK_MAX_DAYS:
        return GRANULARITY_WEEK
    return GRANULARITY_MONTH


def _bucket_start(day: date, granularity: str) -> date:
    """その日を含む区切りの始まり（期間で切る前）"""
    if granularity == GRANULARITY_WEEK:
        return day - timedelta(days=day.weekday())  # 月曜
    if granularity == GRANULARITY_MONTH:
        return day.replace(day=1)
    return day


def _buckets(first: date, last: date, granularity: str) -> list:
    """first〜last を区切った (始まり, 終わり) の並び（古い順・端は期間で切る）"""
    starts = []
    day = first
    while day <= last:
        start = max(_bucket_start(day, granularity), first)
        if not starts or starts[-1] != start:
            starts.append(start)
        day += timedelta(days=1)
    ends = [next_start - timedelta(days=1) for next_start in starts[1:]] + [last]
    return list(zip(starts, ends))


def _subject_breakdown(answers: QuerySet) -> list:
    """科目ごとの学習時間・解答数・正解数（学習時間 → 解答数の多い順、同じなら科目名順）"""
    rows = (
        answers.values('problem__subject_id', 'problem__subject__name')
        .annotate(**_counts())
        .order_by()
    )
    subjects = [
        {
            'subject_id': row['problem__subject_id'],
            'subject_name': row['problem__subject__name'],
            **{key: row[key] for key in COUNT_KEYS},
        }
        for row in rows
    ]
    subjects.sort(key=lambda s: (-s['study_seconds'], -s['answered_count'], s['subject_name']))
    return [_with_rate(s) for s in subjects]


def build_analytics(user, days: int, subject=None, *, now: Optional[datetime] = None) -> dict:
    """
    GET /api/dashboard/analytics/ の中身（形は serializers.AnalyticsSerializer）

    期間は今日（日本時間）を含む days 日。subject があれば、推移と合計をその科目だけで数える。
    科目別の内訳は、科目をまたいで比べる一覧なので常に全科目から出す。
    has_data は科目・期間に関係なく、答えが 1 件でもあるか（まだ一度も解いていないかの区別）。
    now は日付の境界を確かめるテストのため（省略時は今）。
    """
    now = now or timezone.now()
    today = timezone.localdate(now)
    first = today - timedelta(days=days - 1)
    granularity = _granularity(days)
    answers = _answers(user)
    scoped = answers.filter(problem__subject=subject) if subject is not None else answers

    by_day = _daily_rows(scoped, first, today)
    buckets = _buckets(first, today, granularity)
    by_bucket = {start: dict(ZERO_COUNTS) for start, _ in buckets}
    totals = dict(ZERO_COUNTS)
    for day, row in by_day.items():
        bucket = by_bucket[max(_bucket_start(day, granularity), first)]
        for key in COUNT_KEYS:
            bucket[key] += row[key]
            totals[key] += row[key]
    trend = [
        {'start_date': start, 'end_date': end, **_with_rate(by_bucket[start])}
        for start, end in buckets
    ]
    # by_day は答えのある日だけ（GROUP BY の行）なので、その数が学習した日数
    totals['studied_days'] = len(by_day)

    return {
        'has_data': answers.exists(),
        'period': {'days': days, 'start_date': first, 'end_date': today, 'granularity': granularity},
        'totals': _with_rate(totals),
        'trend': trend,
        'subject_breakdown': _subject_breakdown(_between(answers, first, today)),
    }


def build_getting_started(user) -> dict[str, bool]:
    """組織の管理者の「はじめにすること」の済みの判定（I678）。数えるのは user の組織のものだけ

    - 問題は科目の組織で数える（Problem.organization は null を許す移行中の列で、取りこぼしうる）
    - メンバーはメンバー管理の一覧（accounts.views.MemberViewSet）と同じく、運営の利用者を数えない
    """
    org_id = user.organization_id
    return {
        'has_subject': Subject.objects.filter(organization_id=org_id).exists(),
        'has_problem': Problem.objects.filter(subject__organization_id=org_id, is_deleted=False).exists(),
        'has_other_member': (get_user_model().objects
                             .filter(organization_id=org_id, is_staff=False, is_superuser=False)
                             .exclude(pk=user.pk).exists()),
    }
