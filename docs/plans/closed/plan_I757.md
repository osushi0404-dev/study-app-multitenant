# I757 計画書: 組織の管理者が会員を組織から外す

## 基本情報
- **計画書ID**: plan_I757
- **関連イシュー**: #757
- **Draft PR**: #765
- **作成根拠資料**: docs/issues/open/I757.md（GitHub #757 の本文の写し）
- **実装後評価**: docs/reviews/open/I757_review.md
- **作成日**: 2026-12-12

## 1. 背景/目的
- シンプルパターン（登録 → 管理 → 学習 → 離れる）を画面で通したところ、組織の管理者がメンバーを組織から外す手段が画面にも API にも無かった
- 目的: 組織の管理者が、メンバー管理の画面（`/members`）から、自分以外のメンバー（一般の会員とほかの管理者）を組織から外せるようにする（根幹だけ。細部は #670・#669）

### 調査結果
**原因の概要**: メンバーを外す API・画面のボタン・利用者を消す処理が、まだ作られていない。さらに、問題の「作った人」の記録が「作った人を消すと問題も消える」設定なので、そのまま利用者を消すと組織の問題まで消えてしまう。

**詳細**:
1. API: `MemberViewSet`（`backend/accounts/views.py:336`）は一覧（`ListModelMixin`）と作成（`CreateModelMixin`）と、資格情報の action（`MemberCredentialActionsMixin`・`views.py:279`）だけで、削除が無い。今の詳細の経路（`/api/members/<pk>/`）は登録されておらず、どの方法でも 404（`backend/accounts/tests/test_I620_registration_links.py:284` の `test_tc02_create_member_forbidden_and_no_detail_route` が確かめている）
2. 画面: 行の操作は `frontend/src/pages/MemberManagement.tsx` の `renderRow` が描き、中身は `MemberCredentialActions`（［登録用リンク］［パスキー］［リンクを取り消す］）。自分の行は「（自分は操作できません）」。イシューに書いた `MemberListBody.tsx` は一覧の外枠（読み込み中・失敗・空・表）で、行の操作は持たない（行は `renderRow` で渡される）。`MemberCredentialActions` は運営の編集画面（`StaffCredentialsCard.tsx`）とも共有している
3. 問題の作った人: `Problem.created_by`（`backend/problems/models.py:95`）は `on_delete=models.CASCADE`・NOT NULL。作った管理者を消すと、その人が作った組織の問題が全部消える。`created_by` は API の応答に出さない（`backend/problems/serializers.py:188`）・`created_by.` の属性をたどるコードも無い（grep で 0 件）ので、null を許しても読む側は壊れない
4. 利用者に付く物（`on_delete` の向き。grep `ForeignKey(User` / `OneToOneField(User`）: 消える（CASCADE）＝パスキー・登録用リンク・本人確認の challenge・メール確認・パスワード再設定・設定・連続学習の日数・クイズの回（→回答）・間隔反復のカード・復習の記録・学習の分析・誤りの傾向・学習の提案・弱点・学ぶ科目と分野の割り当て。残る（SET_NULL）＝登録用リンクの発行者（`issued_by`）・科目と分野の割り当ての付与者（`granted_by`）。組織・科目・問題・画像はどれも利用者を参照しない（`Problem.created_by` を除く）
5. ログイン中の状態: simplejwt の refresh トークンの記録（`OutstandingToken`）は利用者を消しても残る（利用者の参照は SET_NULL）。外す前に `registration_links.revoke_sessions`（`backend/accounts/registration_links.py:68`）で失効の表に入れれば、古い refresh での延長は失効の確かめで先に断られる（`/api/auth/refresh/` は 401。`test_tc04_blacklist_app_works` と同じ確かめ方）。access トークンは利用者を引き直すので、利用者が無ければ 401
6. 本人確認: パスキーの削除・登録用リンクの発行と取り消しは `HasRecentReauth`（`backend/accounts/permissions.py:8`・ヘッダー `X-Reauth-Token`）を求める。mixin の `credential_write_actions` で足している（`views.py:287`）。運営の `AdminUserViewSet`（`views.py:583`・`ModelViewSet`）も同じ mixin を使い、既定の `destroy` を持つので、mixin の側に `'destroy'` を足すと運営の削除にも本人確認が付いてしまう（運営の画面は #677 で撤去の予定・今回は触らない）
7. 相手の確かめ: `registration_links.ensure_target`（`registration_links.py:54`）が自分あて（`CANNOT_TARGET_SELF`・400）を断る。範囲の外（ほかの組織・運営のアカウント）は `MemberViewSet.get_queryset` で絞った結果の 404
8. 公式の組織: `IsOrgMemberManager`（`permissions.py:16`）は `can_manage_members`（公式の組織・共有の personal 組織の管理者は偽）で、そのまま使えば公式の組織では外せない（403）
9. 横断のテスト: `backend/core/tests/test_I446_cross_api_tenant_isolation.py` の `test_route_table_matches_urlconf` は、URL の一覧と表（`ROUTE_TABLE`・`OUT_OF_SCOPE`）の食い違いで落ちる。新しい `DELETE api/members/<pk>/` を表に足す
10. OpenAPI の契約: `backend/core/openapi.py` の `CONTRACT_PATHS` に `/api/members/{id}/` が無い。足して `backend/openapi.yaml` と `frontend/src/types/api/schema.d.ts` を作り直す（`docs/runbooks/common-commands.md`）
11. 循環の import: `accounts/services.py` は `serializers.py` に読まれ、`registration_links.py` は `serializers.py` を読む。`services.py` から `registration_links.revoke_sessions` を読むと循環になるので、消す処理は新しいモジュール `backend/accounts/account_deletion.py` に置く（#759 の退会も同じ関数を使う）
12. 通知: メンバー管理の画面は `react-hot-toast` の `toast` を直接呼んでいる（`MemberCredentialActions.tsx`）。`NotificationContext` が持つのは達成・連続日数の知らせだけで、ふつうのトーストの入口は無い。今の画面と同じく `toast` を使う

## 2. 受け入れ条件
- [ ] AC1: 組織の管理者がメンバー管理の画面で、自分以外のメンバー（一般の会員・ほかの管理者）の行の［外す］→ 確認のダイアログの［外す］→ 本人確認 を通すと、その人が一覧から消え、その人はもうログインできない（access・refresh のトークン・パスキーのどれでも入れない）
- [ ] AC2: 外した人のアカウント・学習の記録（クイズの回と回答・間隔反復・分析など）・パスキー・登録用リンクは DB に残らず、組織の科目・問題（外した人が作った問題を含む）は残る
- [ ] AC3: ほかの組織のメンバー・運営のアカウントは外せず（404）、何も消えない
- [ ] AC4: 自分自身は外せない。自分の行に［外す］が出ず、API でも断る（400）
- [ ] AC5: 本人確認の無い呼び出し・メンバーを管理できない人（一般の会員・公式の組織の管理者・未ログイン）は外せず（403・401）、何も消えない
- [ ] AC6: 確認のダイアログの文言が設計確認メモのとおり（見出し「〇〇 さんを組織から外しますか？」・本文「この人のアカウントと学習の記録が消えます。元に戻せません。作った科目と問題は組織に残ります。」・ボタン「外す」〔赤〕「やめる」）
- [ ] AC7: 管理者どうしが同時にお互いを外しても、組織の管理者が 0 人にならない（どちらか片方だけが通る）

## 3. 影響範囲
- Backend: `accounts`（`views.py` の `MemberViewSet`・新しい `account_deletion.py`）・`problems`（`Problem.created_by`）・`core/openapi.py`（契約の一覧）・`backend/openapi.yaml`（作り直し）
- Frontend: メンバー管理の画面（`pages/MemberManagement.tsx`・新しい `components/members/RemoveMemberAction.tsx`・`hooks/useMembers.ts`・`services/member.service.ts`）・`types/api/schema.d.ts`（作り直し）
- DB: `problems_problem.created_by_id` を NULL 可・`ON DELETE SET NULL` にするマイグレーション（`problems/migrations/0029_problem_created_by_set_null.py`。データは消さない・書き換えない）
- Config/Infra: なし（依存の追加なし）

## 4. 変更点一覧（具体）

### 修正アプローチ
- 消す処理は 1 か所（`account_deletion.py`）にまとめ、API は今の `MemberViewSet` に `destroy` を 1 つ足すだけにする。相手の確かめ（範囲・自分あて）と本人確認は、今の資格情報の操作と同じ部品（`get_queryset`・`ensure_target`・`HasRecentReauth`）を使う
- 問題は組織の物なので、作った人を消しても残す（`created_by` を SET_NULL）
- 画面は、今の行の操作の横に［外す］を足し、確認のダイアログ → 本人確認 → 呼び出し → 一覧の読み直し、の今の流れ（リンクの取り消しと同じ）に乗せる。運営の画面と共有している `MemberCredentialActions` には足さない

### B1. 利用者を消す処理（`backend/accounts/account_deletion.py`・新しい）
達成すること: 外す処理を 1 つのトランザクションで行い、ログイン中の状態も止め、同時に外し合っても管理者が 0 人にならないようにする。#759 の退会も `delete_account` を使う。
```python
"""利用者のアカウントを消す（I757。#759 の退会も delete_account を使う）

消すと、利用者を CASCADE で参照する物（パスキー・登録用リンク・学習の記録など）も DB が一緒に消す。
組織の科目・問題は残る（Problem.created_by は SET_NULL・I757）
"""
import logging

from django.db import transaction
from django.http import Http404

from .models import User
from .registration_links import revoke_sessions

logger = logging.getLogger(__name__)


def delete_account(*, user: User) -> None:
    """呼ぶ側のトランザクションの中で呼ぶ。先に refresh を失効の表に入れる（記録は利用者を消しても残るため）"""
    revoke_sessions(user=user)
    user.delete()


def remove_member(*, actor: User, target: User) -> None:
    """組織の管理者（actor）が、同じ組織のほかの人（target）を外す

    2 人の行を主キーの順にロックしてから確かめ直す。同時にお互いを外したとき、後の方は
    相手（＝自分を外した人）か自分が消えているので 404 になり、管理者が 0 人にならない（AC7）
    """
    with transaction.atomic():
        locked = {u.pk: u for u in User.objects.select_for_update()
                  .filter(pk__in=[actor.pk, target.pk]).order_by('pk')}
        actor_now, target_now = locked.get(actor.pk), locked.get(target.pk)
        if (actor_now is None or target_now is None or not actor_now.is_active
                or not actor_now.can_manage_members
                or actor_now.organization_id != target_now.organization_id):
            raise Http404
        delete_account(user=target_now)
    logger.info('member removed user_id=%s removed_by=%s', target.pk, actor.pk)
```
- ロックの後の確かめ直し: actor がまだいて、有効で（`is_active`）、まだメンバーを管理できて（`can_manage_members`）、target と同じ組織か。外れたら 404（範囲の外と同じ扱い・ほかの組織の物があることを知らせない）
- ログは利用者の ID だけ（規約 §11。ユーザー ID・メールは出さない）

### B2. API（`backend/accounts/views.py` の `MemberViewSet`）
達成すること: `DELETE /api/members/<pk>/` で外せるようにする。
- 継承に `mixins.DestroyModelMixin` を足す
- `credential_write_actions = (*MemberCredentialActionsMixin.credential_write_actions, 'destroy')`（`MemberViewSet` の中だけ。mixin と運営の `AdminUserViewSet` は変えない・調査結果 6）
- `destroy` を上書きする:
```python
@extend_schema(request=None, responses={204: None})
def destroy(self, request, *args, **kwargs):
    """組織から外す（I757）。範囲の外は 404・自分は 400（ensure_target）。消す処理は account_deletion"""
    target = self._credential_target()
    account_deletion.remove_member(actor=request.user, target=target)
    return Response(status=status.HTTP_204_NO_CONTENT)
```
- docstring に「削除（外す）は管理できる組織の管理者だけ・本人確認つき（I757）」を足す

| 経路 | メソッド | 権限（`get_permissions` の結果） | 応答 |
|---|---|---|---|
| `/api/members/<uuid>/` | DELETE | `IsAuthenticated`・`IsOrgMemberManager`・`HasRecentReauth` | 204（本文なし） |

エラーの応答（形は `core.exceptions.custom_exception_handler` の `{"error": {"main_message", "sub_message", "details"}}`）:
| 場合 | 状態 | `sub_message` |
|---|---|---|
| 未ログイン | 401 | （simplejwt の既定の文） |
| メンバーを管理できない（一般の会員・公式の組織の管理者・共有の personal 組織の管理者） | 403 | `この操作を実行する権限がありません`（403 の文は `custom_exception_handler` が 1 つにそろえる） |
| 本人確認の印が無い・古い | 403 | `この操作を実行する権限がありません`（同じ） |
| ほかの組織の人・運営のアカウント・無い番号・ロックの後の確かめ直しで外れた | 404 | （DRF の既定の文） |
| 自分 | 400 | `自分あてには操作できません。ほかの管理者か運営に依頼してください` |
- 詳細の経路ができるので、`GET`・`PUT`・`PATCH /api/members/<pk>/` は 404 から 405 に変わる（変える既存のテストは T1）

### B3. 問題の作った人（`backend/problems/models.py:95`・マイグレーション）
達成すること: 作った人を消しても組織の問題が残るようにする。
```python
# 作った人を消しても組織の問題は残す（SET_NULL・I757）。応答には出さない（serializers.py の I665 のコメント）
created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                               related_name='created_problems')
```
- `backend/problems/migrations/0029_problem_created_by_set_null.py`: `AlterField` だけ（`makemigrations problems` で作る）。データは書き換えない

### B4. OpenAPI の契約（`backend/core/openapi.py`・`backend/openapi.yaml`・`frontend/src/types/api/schema.d.ts`）
- `CONTRACT_PATHS` の I620 のまとまりに `'/api/members/{id}/',  # I757: 組織から外す` を足し、`docs/runbooks/common-commands.md` の手順でスキーマと画面の型を作り直す（手で直さない）

### B5. 横断のテストの表（`backend/core/tests/test_I446_cross_api_tenant_isolation.py`）
- `OUT_OF_SCOPE` に `"DELETE api/members/<pk>/": "利用者の番号は組織で絞る（範囲の外は 404・境界は accounts/tests/test_I757_remove_member.py）"` を足す（今の I620 の行と同じ扱い。ほかの組織の人で 404・何も消えないことは T2 の TC-03 が確かめる）

### F1. API を呼ぶ関数（`frontend/src/services/member.service.ts`）
```ts
async remove(reauthToken: string, memberId: string): Promise<void> {
  await apiClient.delete(`${MEMBERS_BASE}${memberId}/`, reauthHeaders(reauthToken));
},
```
- `memberService` に足す（運営の画面とは共有しない。`credentialApi` には足さない）。冒頭のコメントに「外す（I757）も本人確認の印を付ける」を足す

### F2. フック（`frontend/src/hooks/useMembers.ts`）
- `remove` の mutation を足す: `mutationFn: ({ reauthToken, memberId }: { reauthToken: string; memberId: string }) => memberService.remove(reauthToken, memberId)`・`onSuccess` で `membersKeyRoot(viewerId)` を読み直す（規約 §5）。戻り値を `{ list, create, remove }` にする

### F3. 行の［外す］と確認のダイアログ（`frontend/src/components/members/RemoveMemberAction.tsx`・新しい）
達成すること: 確認 → 本人確認 → 外す → 知らせ、を 1 つの部品にする（`MemberCredentialActions` の取り消しと同じ流れ）。
- props: `{ userId: string; removing: boolean; onRemove: () => Promise<void> }`（呼び出しと本人確認は画面の側〔F4〕が持つ。部品は確認のダイアログと押せる状態だけを持つ）
- ボタン: MUI の `Button`・`size="small"`・`color="error"`・`variant="outlined"`・`startIcon={<PersonRemove />}`・`sx={{ minHeight: 44 }}`・文字「外す」・`disabled={removing}`
- ダイアログ: MUI の `Dialog`（`aria-labelledby` で見出しに結ぶ・規約 §13）
  - 見出し（`DialogTitle`）: `${userId} さんを組織から外しますか？`
  - 本文（`DialogContentText`）: `この人のアカウントと学習の記録が消えます。元に戻せません。作った科目と問題は組織に残ります。`
  - ボタン: 左［やめる］（`onClick` で閉じる・`minHeight: 44`）・右［外す］（`color="error"`・`variant="contained"`・`minHeight: 44`）
  - ［外す］を押すとダイアログを閉じてから `onRemove()` を呼ぶ（本人確認のダイアログと重ねない。リンクの取り消しと同じ）

### F4. 画面（`frontend/src/pages/MemberManagement.tsx`）
- `useMembers` から `remove` を受け取り、`handleRemove(member)` を足す:
```ts
const REMOVE_FAILED = '組織から外せませんでした。もう一度お試しください';
const handleRemove = async (member: Member) => {
  const userId = member.user_id ?? '';
  try {
    await reauth.withReauth((token) => remove.mutateAsync({ reauthToken: token, memberId: member.id }));
    toast.success(`${userId} さんを組織から外しました`);
  } catch (error) {
    if (!(error instanceof ReauthCancelledError)) toast.error(apiErrorText(error, REMOVE_FAILED));
  }
};
```
- `renderRow` の自分でない行の操作の欄: 今の `MemberCredentialActions` と、その右に `RemoveMemberAction` を横に並べる（`Box` の `display: 'flex'`・`gap: 1`・`flexWrap: 'nowrap'`・`alignItems: 'center'`）。`removing` は `remove.isPending && remove.variables?.memberId === member.id`
- 自分の行は今のまま「（自分は操作できません）」（［外す］を出さない・AC4）
- 表の `minWidth`（今 720）は、［外す］を足して横に流れる幅を画面の確かめ（手動 No.1）で見て、要れば 820 に広げる（狭い画面は今の横に流れる枠のまま）
- 冒頭のコメントに「自分以外のメンバーを組織から外す（I757）」を足す

## 5. 実装手順（ステップ）
1. 問題の作った人を SET_NULL にする（B3・マイグレーション）→ TC-05
2. 消す処理と API（B1・B2）と、変わる既存のテスト（T1）・新しいテスト（T2）→ TC-01〜TC-09（ステップ 1 の後。TC-05 は作った人を消すので 1 が先）
3. OpenAPI の契約と横断のテストの表（B4・B5）→ TC-10・TC-11（ステップ 2 の後。経路ができてから作り直す）
4. 画面（F1〜F4）と画面のテスト → TC-12〜TC-15（ステップ 3 の後。作り直した型を使う）
5. 画面の確かめ（手動 No.1〜No.4・Playwright MCP。ステップ 4 の後）

- 実装後にサービスの再起動は要らない（ファイルの削除・サービスの停止は無い）。マイグレーションは backend の起動のときに流れる

## 6. テスト計画
### 自動
- テストのレベル: 消す処理・権限・組織の境界・同時の外し合い＝pytest（API の結合のテスト・`backend/accounts/tests/test_I757_remove_member.py`）。画面の流れ（確認 → 本人確認 → 呼び出し → 知らせ・自分の行に出ない）＝Vitest＋Testing Library（`frontend/src/pages/__tests__/MemberManagement.test.tsx` に足す）。E2E は足さない（今のメンバー管理の E2E は無く、画面を通す流れは手動の画面の確かめで見る。外した後にログインできないことは pytest が 3 つの経路で確かめる）
- 規約 §13 の必ず書くテスト: 未ログイン（401）・ほかの組織（404）・権限の足りない人（403）・自分（400）・本人確認なし（403）・正常（204 と消えた物・残った物の具体の数）
- 再発防止: 作った人を消すと問題が消えること（TC-05 は今のコードで落ちる）
- 詳細は `docs/tests/open/I757_auto_test.md`
### 手動
- 画面の確かめ（Claude・Playwright MCP）: 組織 B の管理者 `e2e_user_b` で、確かめ用のメンバーを追加してから外す。`docs/tests/open/I757_manual_test.md`

## 7. ロールバック
- PR を revert する。マイグレーションは戻す（`migrate problems 0028`）ことができるが、外した人が作った問題（`created_by` が NULL の行）が残っていると NOT NULL に戻せず失敗する。そのときは先に、その行の `created_by` を組織の管理者のだれかに付け直す（DB の操作・承認なし・I725）
- 外した人のアカウント・学習の記録は戻せない（仕様どおり・ダイアログで「元に戻せません」と知らせる）。開発の DB はイシューの初めに取った控え（`backup_I757_before_20261212_185710.sql`）で戻せる

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| 作った管理者を外すと組織の問題が消える | `created_by` を SET_NULL（B3）。TC-05 で問題・選択肢が残ることを確かめる | 回避 |
| ほかの組織の人を番号で指して外せる | `get_queryset` で組織に絞った結果の 404（今の資格情報の操作と同じ）。TC-03 で 404 と何も消えないことを確かめる | 回避 |
| 管理者どうしが同時に外し合って管理者が 0 人になる | 2 人の行をロックして確かめ直す（B1）。TC-08 で確かめ直しを外すと落ちることを確かめる | 回避 |
| 外した人の古い refresh で延長し続けられる | 消す前に失効の表に入れる（B1）。TC-02 で 401 を確かめる | 回避 |
| mixin に足して運営の削除にも本人確認が付く | `MemberViewSet` の中だけで `credential_write_actions` を広げる（B2）。運営の削除は変えない | 回避 |
| R1: 操作の間違いで外すと、アカウントと学習の記録が戻せない | 確認のダイアログで「元に戻せません」を出し、本人確認を通す。猶予・取り消しは細部として #670 に回す（イシューの「含まない」・2026-12-12 ユーザー判断「細部は後で作り込む」。消すのはユーザー本人が選んだ操作の結果で、確認の導線を通る） | 受け入れ |
| R2: 外した人が作った問題の作った人が分からなくなる（NULL） | 作った人は画面にも API にも出していない（I665）。運営が Django の管理画面で見るときだけ空になる | 受け入れ |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- 外せる相手は自分以外の全員（一般の会員とほかの管理者）。自分の行には［外す］を出さない。自分がやめるのは #759
- 「外す」は組織から外す＝アカウントを消す。管理者の役割だけを外す（#758）とは別
- 文言: 行のボタン「外す」／見出し「〇〇 さんを組織から外しますか？」（〇〇はユーザー ID）／本文「この人のアカウントと学習の記録が消えます。元に戻せません。作った科目と問題は組織に残ります。」／ボタン「外す」（赤）・「やめる」
- 公式の組織は対象外（`IsOrgMemberManager` のまま）
- 外す前に本人確認（`HasRecentReauth`）
- 消すもの: アカウント・学習の記録・パスキー。残すもの: 組織の科目・問題（`Problem.created_by` を SET_NULL）

Claude が決めた（技術的な選択と理由）:
- 消す処理を新しいモジュール `account_deletion.py` に置く — `services.py` からは `registration_links` を読むと循環の import になる（調査結果 11）。#759 も `delete_account` を使える
- 消す前に refresh を失効の表に入れる — `OutstandingToken` は利用者を消しても残るため、失効の確かめで先に断らせる（調査結果 5）
- 2 人の行をロックして確かめ直す — 「自分は外せないので管理者は 0 人にならない」（設計確認メモ）を同時の操作でも守るため（データを壊さない側・I708 で省かない）。ロックは主キーの順で取り、デッドロックを避ける
- 確かめ直しで外れたときは 404 — 範囲の外と同じ扱いにして、何が起きたかを外に知らせない（規約 §5）
- `credential_write_actions` は `MemberViewSet` だけで広げる — 運営の `AdminUserViewSet` の既定の削除を変えない（#677 で撤去予定）
- 無効のメンバー（`is_active=False`）も外せる — 外すのは消すことで、発行（`for_issue`）のような有効の条件は要らない（`ensure_target(for_issue=False)`）
- 画面の［外す］は `MemberCredentialActions` に足さず、別の部品にする — `MemberCredentialActions` は運営の画面と共有しており、運営の画面に［外す］を出さないため。部品は 200 行を超えない（規約 §4）
- ボタンの見た目は赤の枠線（`outlined`・`error`）、ダイアログの［外す］は赤の塗り（`contained`・`error`）— 設計確認メモの「外す（赤）」を、今の［リンクを取り消す］・取り消しの確認と同じ見た目の規則で当てた
- 成功の知らせ「〇〇 さんを組織から外しました」・失敗の知らせ「組織から外せませんでした。もう一度お試しください」— 確定した見出しの言い方（「〇〇 さん」「組織から外す」）と、今の画面の知らせ（「登録用リンクを取り消しました」「…できませんでした。もう一度お試しください」）の形に合わせた。サーバーの文があるとき（自分あての 400 など）は `apiErrorText` でサーバーの文を出す（今の画面と同じ）
- トーストは `react-hot-toast` を直接使う — 今のメンバー管理の画面と同じ。`NotificationContext` はふつうのトーストの入口を持たない（調査結果 12）
- 外した後は一覧を読み直すだけ（ページは変えない）— 今の発行・取り消しと同じ。2 ページ目の最後の 1 人を外して空になったときの扱いは細部（後に回す）
- `GET/PUT/PATCH /api/members/<pk>/` が 404 から 405 になる — `DestroyModelMixin` で詳細の経路ができるため。今の `test_tc02_create_member_forbidden_and_no_detail_route` を直す（T1）
- 一覧の要件適合性: 受け入れ条件の範囲の外の仕様は足さない（猶予・取り消し・外した後の知らせのメール・最後の管理者の制限は作らない）

セキュリティ・BP:
- 入力の検証: 受け取るのは URL の利用者の番号（UUID の形は `lookup_value_regex`）と本人確認のヘッダーだけ。本文は読まない
- 認可（最小権限）: 管理できる組織の管理者だけ（`IsOrgMemberManager`）・自分の組織の人だけ（`get_queryset`）・運営のアカウントは対象外（`get_queryset` の `is_staff=False, is_superuser=False`）・本人確認つき（`HasRecentReauth`）。権限は権限クラスで止める（規約 §10）
- 機密データ: 消す前に refresh を失効させる。ログは利用者の ID だけ（ユーザー ID・メールを出さない）
- OWASP: CSRF は JWT のヘッダーの認証で今と同じ。XSS はユーザー ID を React の文字として描くだけ（`dangerouslySetInnerHTML` を使わない）。SQL は ORM だけ。IDOR（番号で他人を指す）は組織の絞り込みの 404 で塞ぐ
- 依存の追加・更新は無い（pip-audit・npm audit の新しい対象なし）。bandit は MEDIUM 以上を直す・LOW は `# nosec` で抑える／npm audit は high・critical を直す（CI のまま）

設計判断の明示（イシューに明記 / 仮定で決めた）:
- 外せる相手・自分の行・文言・公式の組織・本人確認・消すもの残すもの: イシューに明記
- 置き場所（`account_deletion.py`・`RemoveMemberAction.tsx`）・ロックと確かめ直し・失効・エラーの状態・知らせの文・見た目の色の当て方・405 への変化: 仮定で決めた（技術的な選択、または確定した文言と今の画面の形から決まるもの。要件・UI の価値判断の新しい仮定は無い）

- 一覧 docs/reviews/backlog/I224.md F9: 残す — ハーネスの行（`FILE=-`）で、この変更と関係しない
- 一覧 docs/reviews/backlog/I223.md B1〜B4: 残す — ハーネスの行（`FILE=-`）で、bot の停止の後片付け。この変更と関係しない

Danger Ops:
- 無（削除は利用者がアプリの画面で行う操作。開発の DB は控えを取ってある。マイグレーションはデータを消さない）

P3/P5/P8: 運用設計（11）・コスト（12）は影響なし（外部 API・非同期・新しいインフラなし）。データ整合性（10）は下に書く
P6: 13 に書く
P9: 15 に書く

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| 外す前の猶予・取り消し・外した後の復旧 | #670 | 幹を先に（I708）。イシューの「含まない」 |
| 2 ページ目の最後の 1 人を外して空になったときに前のページへ戻す | #670 | 幹を先に（I708）。細かい使い勝手 |
| 管理者どうしの上下の立場（オーナー）・ほかの管理者を外すときの制限 | #669 | 幹を先に（I708）。設計確認メモ |
| 外したことを本人・ほかの管理者に知らせる | #670 | 幹を先に（I708）。知らせ |
| リンクを発行中の行（ボタン 4 つ）は 1280px でも［外す］が表の枠の外になり、横に動かして見る | #670 | 幹を先に（I708）。細かい使い勝手（手動 No.1 で見つけた） |
| 運営の削除（`DELETE /api/admin/users/<pk>/`）は refresh を失効させない。消された人の古い refresh で `/api/auth/refresh/` が 500 になる（simplejwt 5.5.1 が利用者を `objects.get` で引く。implement の失敗の注入で見つけた） | #677 | 今回の範囲の外（運営の画面・#677 で撤去予定）。データは壊れないが 500 が出る。撤去までの間の扱いを retro で決める |

## 10. データ整合性設計
- DB 制約: `problems_problem.created_by_id` を NULL 可・`ON DELETE SET NULL`。ほかの制約は変えない。利用者を参照する CASCADE の物は DB（Django の削除の収集）が一緒に消す
- トランザクションの境界: `remove_member` の `transaction.atomic()` の中で、2 人の行のロック → 確かめ直し → refresh の失効 → 利用者の削除（CASCADE を含む）を行う。途中で失敗すれば全部戻り、半分だけ消えた状態は残らない
- 冪等: 同じ人を 2 回外すと、2 回目は相手がいないので 404（何も消さない）
- 同時の更新: 2 人の行を主キーの順にロックする（デッドロックを避ける）。外し合いは後の方が 404（AC7・TC-08）
- マイグレーションの安全性: `AlterField` で NOT NULL を外し、外部キーの削除の動きを変えるだけ（PostgreSQL は `ALTER COLUMN DROP NOT NULL` と外部キーの付け直し。行の書き換えは無い）。戻すときは NULL の行があると失敗する（7 に書いた）。後方互換: 読む側は `created_by` を応答に出さないので影響なし

## 13. 性能・UX設計
- 性能: 外すのは 1 人ずつ。削除の収集は外す人の記録の数だけ問い合わせが増えるが、1 回の操作で一覧の API ではないのでページ分けは要らない。一覧の API は変えない
- 表示の状態: 一覧の読み込み中・失敗・空・データありは今の `MemberListBody` のまま。外している間はその行の［外す］を押せなくする（二重の送信を防ぐ）
- 確認の導線: 押す → 確認のダイアログ（元に戻せないことを書く）→ 本人確認 → 外す。［やめる］・Esc・外側を押すと何もしない
- アクセシビリティ: MUI の `Dialog`（フォーカスの閉じ込め・Esc）・見出しに結んだ名前・押す的は 44px 以上・色だけで伝えない（文字「外す」がある）

## 15. プライバシー・コンプライアンス設計
- 削除権・保持期間: 外した人の個人の情報（ユーザー ID・メール）と学習の記録を、その場で DB から消す（保持しない・C2）。ログに残すのは内部の ID だけ
- データ所有権: 組織の科目・問題は組織の物として残す（作った人の参照だけ外す）
- テナントの分離: 外せるのは自分の組織の人だけ。応答に他の組織の情報を出さない
- 未成年のデータ: 学習の記録を消す方向の変更で、目的外の利用・組織をまたぐ混在は起きない

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | ほかの組織の人・運営のアカウント・自分・本人確認なし・管理できない人のどれでも、`DELETE /api/members/<pk>/` で何も消えない（TC-03・TC-04・TC-06 が状態コードに加えて、利用者の数と相手の行が残ることを確かめているか） |
| V2 | 1 | 読んで可 | 同時にお互いを外しても管理者が 0 人にならない。TC-08 が「ロックの後の確かめ直し」を外す失敗の注入で落ちることを確かめているか（確かめ直しが無くても通る見かけだけのテストでないか） |
| V3 | 2 | 読んで可 | 外した後にログインできないことを、access・refresh・パスキーの 3 つの経路で確かめているか（TC-02）。refresh の確かめは、失効を外す注入で 401 にならない（＝失効が効いている）ことを確かめているか。注入しても 401 のままなら、失効の表の件数の確かめに替えているか |
| V4 | 3 | 読んで可 | 外した人が作った問題・その選択肢・画像のつながりが残る（TC-05）。今のコード（CASCADE）で落ちることを確かめたか |

## 計画変更記録
- 2026-12-12 implement: 計画書の記載: [B2 は `destroy` を足すだけ] → 採った方法: [`get_queryset` で `self.action == 'destroy'` のときは一覧の集計（パスキーの数・開いたリンクの期限）を付けない] — 理由: /simplify の効率の指摘。外すときに使わない JOIN・相関サブクエリの問い合わせを省く（絞り込みの条件は同じ）。計画レビューのやり直し: 不要（範囲・受け入れ条件を変えない）
- 2026-12-12 implement: 計画書の記載: [F4「表の `minWidth` は要れば 820 に広げる」] → 採った方法: [720 のまま] — 理由: 表の幅は中身で広がり、狭い幅では今の横に流れる枠で［外す］まで届く（手動 No.5）。`minWidth` を広げても見え方は変わらない。リンクを発行中の行（ボタン 4 つ）は 1280px でも右端が枠の外になり横に動かして見るが、細かい使い勝手として後に回す。計画レビューのやり直し: 不要
- 2026-12-12 implement: 計画書の記載: [TC-02 (c)「状態コードは実装の時に実測して 1 つに絞る」] → 採った方法: [400（`パスキーでログインできませんでした`・トークン無し）] — 理由: 実測。計画レビューのやり直し: 不要
- 2026-12-12 implement: 計画書の記載: [403 の `sub_message` は権限クラスの文（`メンバーを管理する権限がありません`・`続けるには、本人であることを確かめてください`）] → 採った方法: [403 はどれも `この操作を実行する権限がありません`（`core/exceptions.py:51` が 403 の文を 1 つにそろえる・今の動き）。TC-06 の期待値を直した] — 理由: 実際の応答の形に合わせた（実装は変えない）。計画レビューのやり直し: 不要（期待値の誤記の直し）
- 2026-12-12 design-security-review: 計画書の記載: [確かめ直しは actor の有無・`can_manage_members`・同じ組織] → 採った方法: [`actor_now.is_active` も確かめる（TC-08 に無効にした actor の場合を足す）] — 理由: `can_manage_members` は有効かを見ないため。ログイン中に無効にされた管理者の、すでに受け付けた操作を止める。計画レビューのやり直し: 不要（findings への対応の追記だけ）
- 2026-12-12 plan-review: 計画書の記載: [V3「失効を外す注入で 200 になる」・TC-02 (c)「400 か 401」] → 採った方法: [V3 を TC-02 と同じ「401 にならない」にそろえ、注入しても 401 のままなら失効の表の件数の確かめに替える。(c) は実装の時に実測して 1 つに絞る] — 理由: 計画レビューの Warning・Info（期待値の食い違い・幅の広い期待値）。計画レビューのやり直し: 不要（findings への対応の追記だけ）

## レビュー結果
- [20261212_1907 判定: ✅ 完了](../../reviews/closed/I757_plan_review_20261212_1907.md)

## セキュリティレビュー結果

**実施日**: 2026-12-12

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Medium | 認証・認可 | ロックの後の確かめ直し（B1）が `can_manage_members` だけだと、外す操作の受け付けの後に無効にされた管理者の操作が通る（`can_manage_members` は `is_active` を見ない） | 必須: 確かめ直しに `actor_now.is_active` を入れる（B1 を直した）。TC-08 に「actor を無効にした後の古い物で呼ぶと 404・相手が残る」を足す |
| Low | 認証・認可 | 本人確認の印（`X-Reauth-Token`）は 5 分の間なら何回でも使える。access トークンと印の両方を盗まれると、その間に組織のメンバーを続けて外せる | 今の資格情報の操作（パスキーの削除・リンクの発行）と同じ設計。1 回きりの印・回数の制限は後に回す（幹を先に・I708「回数や量で悪用するものへの対策」）。受け入れ（残余リスク） |
| Low | 認証・認可 | 運営の `AdminUserViewSet` の既定の削除（`DELETE /api/admin/users/<pk>/`）は、今も本人確認なしで利用者を消せ、作った問題も今は CASCADE で消える（B3 の後は残る） | 変えない（運営だけ・#677 で撤去予定）。B3 で問題が消えなくなるのは良い方向の変化 |
| Low | マルチテナント | 番号で他の組織の人を指す（IDOR） | 必須: `get_queryset` で組織と運営でない人に絞った結果の 404（今の資格情報の操作と同じ・規約 §5）。TC-03 で 404 と何も消えないことを確かめる |
| なし | 入力検証 | 受け取るのは URL の UUID（`lookup_value_regex`）と本人確認のヘッダーだけで、本文を読まない | — |
| Low | 機密情報 | 外した人の refresh が残って延長できる・ログに個人の情報が出る | 必須: 消す前に `revoke_sessions`（TC-02）。ログは内部の ID だけ（TC-09） |
| なし | OWASP Top 10 | XSS: ユーザー ID は React の文字として描く（`dangerouslySetInnerHTML` なし）。SQLi: ORM だけ。CSRF: 認証は JWT のヘッダー（Cookie で認証しない）。IDOR は上の行 | — |
| なし | ファイル操作 | 無し（画像の行は利用者を参照せず、問題と一緒に残る） | — |
| なし | 外部通信 | 無し | — |
| なし | 依存ライブラリ | 追加・更新なし | — |

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | `DELETE /api/members/<pk>/` | 未認証 | 番号を当てて消す | 401・何も消えない | Yes: TC-06 (a) | No | なし | High |
| 2 | 同 | 一般の会員 | 管理者や他の会員を消す（権限の昇格） | 403（`IsOrgMemberManager`）・何も消えない | Yes: TC-06 (b) | No | なし | High |
| 3 | 同 | 組織 A の管理者 | 組織 B の人・運営のアカウント・公式の組織の人を番号で消す | 404・何も消えない | Yes: TC-03 | No | なし | High |
| 4 | 同 | 公式の組織の管理者 | ひとりで使う人を消す | 403（`can_manage_members` が偽） | Yes: TC-06 (c) | No | なし | High |
| 5 | 同 | 組織の管理者（盗まれた access だけ） | 本人確認を通さずに消す | 403（`HasRecentReauth`）・古い印も 403 | Yes: TC-06 (d)(e) | No | 印も盗まれた場合は 5 分の間続けて外せる（設計レビューの Low） | Medium |
| 6 | 同 | 組織の管理者 2 人 | 同時にお互いを外して組織の管理者を 0 人にする／無効にされた後の受け付け済みの操作 | 行のロックの後の確かめ直しで後の方が 404 | Yes: TC-08（失敗の注入の記録つき） | No | なし | Medium |
| 7 | `POST /api/auth/refresh/`・`GET /api/auth/me/`・パスキーのログイン | 外された人 | 古いトークン・パスキーで使い続ける | どれも入れない | Yes: TC-02 | No | access トークンは利用者を引き直すので即時に 401 | High |
| 8 | 同（作った人の削除） | 組織の管理者 | 問題を作った管理者を外して組織の問題を消す（データの破壊） | 問題・選択肢が残る（SET_NULL） | Yes: TC-05 | No | なし | High |
| 9 | 画面の［外す］ | 組織の管理者 | 自分の行から自分を外す | 自分の行に出ない・API も 400 | Yes: TC-04・TC-12 | Yes: 手動 No.1 | なし | Low |

### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 0件 | 0件（High の 5 件はどれも設計とテストで守られている） |
| Medium  | 1件（計画を直した） | 2件 |
| Low     | 4件 | 1件 |

### 残余リスク処遇
（retro・2026-12-12）
- 設計レビューの Medium（`actor_now.is_active` の確かめ直し）は implement で直した（TC-08）。Blocker・High は無い
- 受け入れて後へ回す: ロック後に相手が運営のアカウントになる競合（Low）と、`delete_account` のトランザクションの前提（Low）→ #759 に同梱（退会で同じ関数を使い回すときに直す）
- 範囲の外: 運営の削除で古い refresh が 500 になる（データは壊れない）→ #677 に同梱
