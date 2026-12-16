"""
組織の境界つきの取り出し方の土台

problems.models からも使うため、モデルを import しない（循環 import を避ける）。
科目・問題の候補の判定（available_subjects・available_problems）は services.tenant_scope にある。
"""
from typing import Optional

from django.core.exceptions import ImproperlyConfigured
from django.db.models import Q, QuerySet


def learning_org_id(user) -> Optional[int]:
    """
    利用者が科目・問題（とそれを指す記録・画像）を読む組織の id（設計書 9.3）

    読む組織は自分の組織だけ（組織に属さない利用者は None）。テナントの分離に例外は無い
    （ひとりで使う人は「公式」の組織のメンバーなので、公式の科目を自分の組織として読む・I734。
    I665 の本人ひとりの組織の例外は消した）。読む組織の決まりをここ 1 か所に置くため、関数として残す。
    """
    return user.organization_id


def scope_to_user_org(
    queryset: QuerySet, user, *, subject_path: str, allow_null: bool = False
) -> QuerySet:
    """
    記録の queryset を、ユーザーが読む組織（learning_org_id）の科目を指すものに絞る

    subject_path は記録から科目への経路（例: 'subject'・'problem__subject'）。
    allow_null=True のとき、科目が空の記録も残す（他組織の中身を含まないため）。
    読む組織が無いユーザーは、allow_null なら科目が空の記録だけ、そうでなければ空。
    """
    null_cond = Q(**{f'{subject_path}__isnull': True})
    org_id = learning_org_id(user)
    if org_id is None:
        return queryset.filter(null_cond) if allow_null else queryset.none()
    cond = Q(**{f'{subject_path}__organization_id': org_id})
    if allow_null:
        cond |= null_cond
    return queryset.filter(cond)


class OrgScopedQuerySet(QuerySet):
    """
    利用者本人の記録を、組織の境界の中に絞る取り出し方を持つ QuerySet の土台

    サブクラスは subject_paths（記録から科目への経路。複数なら全部で絞る）と
    allow_null（科目が空の記録を残すか）を書く。持ち主の利用者を別の記録を経て決めるモデルは
    user_path（記録から持ち主への経路。例: 'session__user'）も書く。どれもクラスの定数だけで決め、
    呼び出しの引数・入力から決めない。絞らずに読むときは、呼び出しの直前に
    「# 組織で絞らない: <理由>」を書く（studylogs のテストが付け忘れを止める）。
    """
    subject_paths: tuple[str, ...] = ()
    allow_null: bool = False
    user_path: str = 'user'  # 記録から持ち主の利用者への経路（I491）

    def for_user(self, user):
        """user 本人の記録で、user の組織の科目を指すもの（allow_null なら科目が空のものも）"""
        if not self.subject_paths:
            raise ImproperlyConfigured(f'{type(self).__name__} に subject_paths がありません')
        queryset = self.filter(**{self.user_path: user})
        for path in self.subject_paths:
            queryset = scope_to_user_org(
                queryset, user, subject_path=path, allow_null=self.allow_null)
        return queryset
