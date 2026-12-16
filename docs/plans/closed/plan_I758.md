# I758 計画書: 組織の管理者がメンバーを管理者にする・メンバーに戻す

## 基本情報
- **計画書ID**: plan_I758
- **関連イシュー**: #758
- **Draft PR**: #768
- **作成根拠資料**: docs/issues/open/I758.md（GitHub #758 の本文の写し）
- **実装後評価**: docs/reviews/open/I758_review.md
- **作成日**: 2026-12-13

## 1. 背景/目的
- シンプルパターンを画面で通したところ、組織の管理者は組織を作った 1 人のままで、ほかの人を管理者にする手段も、管理者をメンバーに戻す手段も無かった
- 目的: 組織の管理者が、メンバー管理の画面（`/members`）から、自分以外のメンバーを管理者にし、自分以外の管理者をメンバーに戻せるようにする（根幹だけ。細部は #669）

### 調査結果
**原因の概要**: 役割（管理者かメンバーか）を変える API と画面のボタンが、まだ作られていない。役割そのものは利用者の欄（`role`）に 1 つあり、管理の権限はどれもこの欄を操作のたびに読むので、欄を書き換えればすぐに効く。

**詳細**:
1. API: `MemberViewSet`（`backend/accounts/views.py:336`）は一覧・作成・外す（`destroy`・I757）と、資格情報の action（`MemberCredentialActionsMixin`・`views.py:279`）だけで、役割を変える操作が無い。`MemberSerializer`（`backend/accounts/serializers.py:223`）の項目はすべて読むだけ
2. 役割を読む箇所: 問題・科目の管理は `IsOrgAdmin`（`backend/problems/views.py:52`・`user.role == 'admin'`）、メンバー管理は `IsOrgMemberManager`（`backend/accounts/permissions.py:16`・`can_manage_members`＝`role == 'admin'` かつ招待で迎えられる組織・`backend/accounts/models.py:201`）。どちらも JWT の認証が毎回 DB から引き直した利用者で判定するので、役割を書き換えると次の呼び出しから効く（access トークンに役割は入っていない）
3. キャッシュ: 科目のキャッシュのキーは組織だけ（`backend/core/subject_service.py:72` の `subjects_org_{org_id}_…`）で、役割を含まない。利用者の情報のキャッシュ（`core/cache_service.py:94` の `get_user_profile_cache`）は呼ぶ箇所が無い。役割を変えても古いキャッシュは残らない
4. 画面の役割の判定: メニューの「問題管理」「科目管理」は `user.role === 'admin'`（`frontend/src/components/Layout.tsx:75`）、ルートの守りは `OrgAdminRoute`、メンバー管理は `can_manage_members`。どれも `/api/auth/me/` の値で、変えられた本人の画面は次に読み込んだとき（ログイン・再読み込み）に切り替わる。画面に残っていても API は断る（調査結果 2）
5. 外す（I757）の部品: `account_deletion.remove_member`（`backend/accounts/account_deletion.py:23`）が、2 人の行を主キーの順にロックしてから「actor がまだいる・有効・メンバーを管理できる・同じ組織」を確かめ直している。役割の変更でも、管理者どうしが同時にお互いをメンバーに戻すと管理者が 0 人になりうるので、同じ確かめ直しが要る
6. 相手の確かめ: `registration_links.ensure_target`（`backend/accounts/registration_links.py:54`）が自分あてを 400（`CANNOT_TARGET_SELF`）で断る。範囲の外（ほかの組織・運営のアカウント）は `MemberViewSet.get_queryset` で絞った結果の 404
7. 本人確認: `MemberViewSet.credential_write_actions`（`views.py:347`）に action の名前を足すと `HasRecentReauth`（ヘッダー `X-Reauth-Token`）が付く。mixin と運営の `AdminUserViewSet` は変えない
8. 経路: 詳細の経路 `/api/members/<pk>/` は I757 で DELETE だけになり、GET・PATCH・PUT は 405（`backend/accounts/tests/test_I620_registration_links.py:288` が確かめている）。役割の変更は別の経路 `/api/members/<pk>/role/` にして、この 405 の確かめを変えない
9. 横断のテスト: `backend/core/tests/test_I446_cross_api_tenant_isolation.py` の `test_route_table_matches_urlconf` は URL の一覧と表の食い違いで落ちる。新しい `PATCH api/members/<pk>/role/` を `OUT_OF_SCOPE` に足す
10. OpenAPI の契約: `backend/core/openapi.py:22` の `CONTRACT_PATHS` に `/api/members/{id}/role/` を足し、`backend/openapi.yaml` と `frontend/src/types/api/schema.d.ts` を作り直す（`docs/runbooks/common-commands.md`）
11. 画面: 行の操作は `frontend/src/pages/MemberManagement.tsx` の `renderRow` が描き、［登録用リンク］［パスキー］［リンクを取り消す］（`MemberCredentialActions`・運営の画面と共有）と［外す］（`RemoveMemberAction`・I757）が並ぶ。イシューに書いた `MemberListBody.tsx` は一覧の外枠で、行の操作は持たない（I757 の調査結果 2 と同じ）。役割の欄の文字は `memberRoleLabel`（`MemberListBody.tsx:26`・「管理者」「メンバー」）
12. アイコン: `@mui/icons-material` に `AdminPanelSettings`・`RemoveModerator` がある（コンテナの `node_modules` で確かめた）。依存の追加は要らない

## 2. 受け入れ条件
- [ ] AC1: 組織の管理者がメンバー管理の画面で、自分以外のメンバーの行の［その他の操作］（⋮）の［管理者にする］→ 確認のダイアログの［管理者にする］→ 本人確認 を通すと、一覧のその人の役割が「管理者」になり、その人は問題管理・科目管理・メンバー管理の画面と API を使える
- [ ] AC2: 自分以外の管理者の行の［その他の操作］（⋮）の［メンバーに戻す］→ 確認のダイアログの［メンバーに戻す］→ 本人確認 を通すと、一覧のその人の役割が「メンバー」になり、その人は管理の API を使えなくなる（403）。その人のアカウント・学習の記録は変わらない
- [ ] AC3: ほかの組織の人・運営のアカウントの役割は変えられず（404）、役割は変わらない
- [ ] AC4: 自分の役割は変えられない。自分の行に［その他の操作］が出ず、API でも断る（400）
- [ ] AC5: 本人確認の無い呼び出し・メンバーを管理できない人（一般のメンバー・公式の組織の管理者・未ログイン）は役割を変えられず（403・401）、役割は変わらない
- [ ] AC6: 管理者どうしが同時にお互いをメンバーに戻しても、組織の管理者が 0 人にならない（どちらか片方だけが通る）
- [ ] AC7: ボタン・確認のダイアログ・知らせの文言が「9. 確定事項と自律判断」の表のとおり
- [ ] AC8: 登録用リンクを発行中の行でも、横幅 1280 の画面で行のすべての操作（［その他の操作］を含む）が横に流さずに見える（I757 の［外す］を含めて、行の操作が表の外に押し出されない）

## 3. 影響範囲
- Backend: `accounts`（`views.py` の `MemberViewSet`・`serializers.py`・新しい `member_management.py`・`account_deletion.py`〔確かめ直しを共通の関数に移す〕）・`core/openapi.py`（契約の一覧）・`backend/openapi.yaml`（作り直し）
- Frontend: メンバー管理の画面（`pages/MemberManagement.tsx`・`components/members/` の 3 つの部品（2026-12-13 計画変更で名前を変える: `ConfirmActionButton.tsx`→`ConfirmActionDialog.tsx`・`ChangeRoleAction.tsx`→`memberActions.tsx`・`RemoveMemberAction.tsx`〔I757〕→`MemberMoreActions.tsx`）・画面のテスト `pages/__tests__/MemberManagement.test.tsx`（I757 と I758 の画面のテストの押す所を書き換える）・`hooks/useMembers.ts`・`services/member.service.ts`）・`types/api/schema.d.ts`（作り直し）
- DB: なし（`role` の欄は今のまま。マイグレーションなし）
- Config/Infra: なし（依存の追加なし）

## 4. 変更点一覧（具体）

### 修正アプローチ
- 役割を書き換える処理は 1 か所（`member_management.change_role`）にまとめ、API は `MemberViewSet` に action を 1 つ足すだけにする。相手の確かめ（範囲・自分あて）と本人確認は、I757 の［外す］と同じ部品（`get_queryset`・`ensure_target`・`HasRecentReauth`）を使う
- 同時の操作で管理者が 0 人にならないよう、I757 の「2 人の行をロックして確かめ直す」を共通の関数に移し、外すと役割の変更の両方で使う（写しを 2 つ持たない）
- 画面は、今の行の操作の［外す］の左に［管理者にする］か［メンバーに戻す］を 1 つ足し、確認のダイアログ → 本人確認 → 呼び出し → 一覧の読み直し、の I757 と同じ流れに乗せる。運営の画面と共有している `MemberCredentialActions` には足さない

### B1. 確かめ直しと役割の変更（`backend/accounts/member_management.py`・新しい）
達成すること: 役割の変更を 1 つのトランザクションで行い、同時に戻し合っても管理者が 0 人にならないようにする。確かめ直しは外す（I757）と共通にする。
```python
"""組織の管理者がメンバーを扱う操作の確かめ直し（I757・I758）と、役割の変更（I758）"""
import logging

from django.db import transaction
from django.http import Http404

from .models import User

logger = logging.getLogger(__name__)


def lock_manageable_target(*, actor: User, target: User) -> User:
    """呼ぶ側の transaction.atomic() の中で呼ぶ。2 人の行を主キーの順にロックしてから確かめ直す

    同時にお互いを外す・メンバーに戻すとき、後の方は actor が消えているか管理者でなくなっているので
    404 になり、管理者が 0 人にならない。受け付けの後に無効にされた actor の操作も 404 で止める。
    確かめ直した target（ロックした行）を返す
    """
    locked = {user.pk: user for user in User.objects.select_for_update()
              .filter(pk__in=[actor.pk, target.pk]).order_by('pk')}
    actor_now, target_now = locked.get(actor.pk), locked.get(target.pk)
    if (actor_now is None or target_now is None or not actor_now.is_active
            or not actor_now.can_manage_members
            or actor_now.organization_id != target_now.organization_id):
        raise Http404
    return target_now


def change_role(*, actor: User, target: User, role: str) -> None:
    """組織の管理者（actor）が、同じ組織のほかの人（target）の役割を role（'admin'/'user'）にする"""
    with transaction.atomic():
        target_now = lock_manageable_target(actor=actor, target=target)
        if target_now.role != role:
            target_now.role = role
            target_now.save(update_fields=['role', 'updated_at'])
    logger.info('member role changed user_id=%s role=%s changed_by=%s', target.pk, role, actor.pk)
```
- 同じ役割への変更は何も書き換えない（200 で返す・冪等）
- ログは内部の ID と役割だけ（規約 §11。ユーザー ID・メールは出さない）

### B2. 外す処理を共通の確かめ直しに替える（`backend/accounts/account_deletion.py`）
達成すること: 確かめ直しの条件を 1 か所にする（振る舞いは変えない。I757 のテストがそのまま通る）。
```python
from .member_management import lock_manageable_target

def remove_member(*, actor: User, target: User) -> None:
    """組織の管理者（actor）が、同じ組織のほかの人（target）を外す（確かめ直しは lock_manageable_target）"""
    with transaction.atomic():
        delete_account(user=lock_manageable_target(actor=actor, target=target))
    logger.info('member removed user_id=%s removed_by=%s', target.pk, actor.pk)
```
- `from django.http import Http404` が要らなくなれば外す

### B3. 入力（`backend/accounts/serializers.py`）
達成すること: 受け取るのは役割だけにする（ほかの欄は読まない）。
```python
class MemberRoleSerializer(serializers.Serializer):
    """役割の変更（I758）。受け取るのは role だけ（組織・有効などは受け取らない）"""
    role = serializers.ChoiceField(
        choices=User.ROLE_CHOICES,
        error_messages={'required': '役割を指定してください',
                        'null': '役割を指定してください',
                        'invalid_choice': '役割は admin か user で指定してください'})
```
- `MemberCreateSerializer` の近く（メンバー管理の節）に置く

### B4. API（`backend/accounts/views.py` の `MemberViewSet`）
達成すること: `PATCH /api/members/<pk>/role/` で役割を変えられるようにする。
- `credential_write_actions = (*MemberCredentialActionsMixin.credential_write_actions, 'destroy', 'change_role')`（コメントに I758 を足す）
- action を足す:
```python
@extend_schema(request=MemberRoleSerializer, responses={200: MemberSerializer})
@action(detail=True, methods=['patch'], url_path='role')
def change_role(self, request, pk=None):
    """役割を変える（I758）。範囲の外は 404・自分は 400（ensure_target）。書き換えは member_management"""
    target = self._credential_target()
    serializer = MemberRoleSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    role = serializer.validated_data['role']
    member_management.change_role(actor=request.user, target=target, role=role)
    target.role = role  # 一覧の集計（パスキーの数・リンクの期限）は get_object の注釈のまま返す
    return Response(MemberSerializer(target, context=self.get_serializer_context()).data)
```
- 相手を先に確かめてから入力を確かめる（範囲の外の人には、入力の誤りの 400 より先に 404 を返す。ほかの組織の人がいるかを入力の誤りで探れないようにする）
- docstring に「役割の変更（管理者にする・メンバーに戻す）も管理できる組織の管理者だけで、本人確認つき（I758）」を足す

| 経路 | メソッド | 権限（`get_permissions` の結果） | 本文 | 応答 |
|---|---|---|---|---|
| `/api/members/<uuid>/role/` | PATCH | `IsAuthenticated`・`IsOrgMemberManager`・`HasRecentReauth` | `{"role": "admin"}` か `{"role": "user"}` | 200・`Member`（`id`・`user_id`・`email`・`role`〔変えた後〕・`is_active`・`last_login`・`created_at`・`passkey_count`・`registration_link_expires_at`・`is_self`） |

エラーの応答（形は `core.exceptions.custom_exception_handler` の `{"error": {"main_message", "sub_message", "details"}}`）:
| 場合 | 状態 | `sub_message` |
|---|---|---|
| 未ログイン | 401 | （simplejwt の既定の文） |
| メンバーを管理できない（一般のメンバー・公式の組織の管理者・共有の personal 組織の管理者） | 403 | `この操作を実行する権限がありません`（403 の文は `custom_exception_handler` が 1 つにそろえる・I757 と同じ） |
| 本人確認の印が無い・古い | 403 | `この操作を実行する権限がありません`（同じ） |
| ほかの組織の人・運営のアカウント・無い番号・ロックの後の確かめ直しで外れた | 404 | （DRF の既定の文） |
| 自分 | 400 | `自分あてには操作できません。ほかの管理者か運営に依頼してください` |
| `role` が無い・null | 400 | `details.role` に `役割を指定してください` |
| `role` が `admin`・`user` 以外 | 400 | `details.role` に `役割は admin か user で指定してください` |
- GET・POST・PUT・DELETE の `/api/members/<pk>/role/` は 405（DRF の既定）

### B5. OpenAPI の契約（`backend/core/openapi.py`・`backend/openapi.yaml`・`frontend/src/types/api/schema.d.ts`）
- `CONTRACT_PATHS` の I620 のまとまりに `'/api/members/{id}/role/',  # I758: 役割を変える` を足し、`docs/runbooks/common-commands.md` の手順でスキーマと画面の型を作り直す（手で直さない）

### B6. 横断のテストの表（`backend/core/tests/test_I446_cross_api_tenant_isolation.py`）
- `OUT_OF_SCOPE` の I757 の行の下に `"PATCH api/members/<pk>/role/": "利用者の番号は組織で絞る（範囲の外は 404・境界は test_I758_change_member_role.py）"` を足す（I757 の行と同じ扱い。ほかの組織の人で 404・役割が変わらないことは TC-03 が確かめる）

### F1. API を呼ぶ関数（`frontend/src/services/member.service.ts`）
```ts
/** 役割を変える（管理者にする・メンバーに戻す・I758）。運営の画面には無い操作なので credentialApi に入れない */
async changeRole(reauthToken: string, memberId: string, role: MemberRole): Promise<Member> {
  return (await apiClient.patch<Member>(`${MEMBERS_BASE}${memberId}/role/`, { role }, reauthHeaders(reauthToken))).data;
},
```
- `MemberRole` は作り直した型の `Member['role']`（`'user' | 'admin'`）を `types/api` から使う（無ければ `Member['role']` をそのまま使い、新しい型を手で書かない）
- 冒頭のコメントに「役割の変更（I758）も本人確認の印を付ける」を足す

### F2. フック（`frontend/src/hooks/useMembers.ts`）
- `changeRole` の mutation を足す: `mutationFn: ({ reauthToken, memberId, role }) => memberService.changeRole(reauthToken, memberId, role)`・`onSuccess: refresh`（規約 §5）。戻り値を `{ list, create, remove, changeRole }` にする。冒頭のコメントに I758 を足す

### F3. 行の［その他の操作］のメニューと確認のダイアログ（2026-12-13 計画変更）
達成すること: 役割の変更と［外す］（I757）を、行ごとの［その他の操作］（⋮）のメニューにまとめる（行の操作が増えても表の外に押し出されない・AC8）。確認 → 本人確認 → 変更 → 知らせ、の流れは変えない。
ファイルは消さずに名前を変える（`git mv`）:
- `ConfirmActionButton.tsx` → `ConfirmActionDialog.tsx`: 開閉を呼ぶ側が持つ確認のダイアログ。props `{ open: boolean; title: string; body: string; confirmLabel: string; color?: 'primary' | 'error'; onCancel: () => void; onConfirm: () => void }`。MUI の `Dialog`（`aria-labelledby` で見出しに結ぶ・`useId`）。左［やめる］・右に確定（`variant="contained"`・`color`）。どちらも `minHeight: 44`
- `ChangeRoleAction.tsx` → `memberActions.tsx`: 文言の表（9）と `roleChangeOf(role)`（今の役割から、変えた後の役割・文言を選ぶ）・`roleChangedText(role, userId)`（変えた後の役割から成功の知らせを選ぶ）・［外す］の文言（I757 のまま）
- `RemoveMemberAction.tsx` → `MemberMoreActions.tsx`: props `{ userId: string; role: Member['role']; busy: boolean; onChangeRole: () => void; onRemove: () => void }`
  - ボタン: MUI の `IconButton`（操作の欄の右端にそろえる `ml: 'auto'`・`<MoreVert />`・`aria-label="〇〇 さんのその他の操作"`・`aria-haspopup="menu"`・`aria-expanded`・`aria-controls`・`sx={{ width: 44, height: 44 }}`。処理の間もボタンは押せるまま残す）
  - メニュー: MUI の `Menu`（`MenuListProps` の `aria-labelledby` でボタンに結ぶ）。項目は上から［管理者にする］か［メンバーに戻す］（`ListItemIcon` に `AdminPanelSettings`／`RemoveModerator`）・区切り（`Divider`）・［組織から外す］（`PersonRemove`・文字とアイコンは `error.main`。取り消せない操作を下に離す）
  - 処理の間（`busy`）はメニューの項目を `disabled` にする（二重の送信を防ぐ）。ボタンを押せなくすると、確定の後にダイアログが戻すフォーカスの行き先が無くなり、キーボードの利用者が位置を失うため（画面で確かめた）
  - 項目を選ぶとメニューを閉じ、その確認のダイアログを開く。確定でダイアログを閉じてから `onChangeRole()`／`onRemove()` を呼ぶ（本人確認のダイアログと重ねない）。ダイアログを閉じた後のフォーカスは［その他の操作］のボタンに戻る（MUI の Menu と Dialog が開く前の要素へ戻す。キーボードの利用者が位置を失わない・TC-14 で確かめる）
- 書き換えるテスト（`frontend/src/pages/__tests__/MemberManagement.test.tsx`）: I757 の［外す］の TC-12〜TC-15 と I758 の TC-12〜TC-15 は、行のボタンを押す所を「行の［その他の操作］→ メニューの項目」に替える（ダイアログの見出し・本文・確定のボタンの名前・呼び出しの引数・知らせの期待値は変えない）。I757 の TC-12 の「自分以外の行に［外す］を出し、自分の行には出さない」は「自分以外の行の［その他の操作］に［組織から外す］があり、自分の行には［その他の操作］が無い」に替える。確かめる内容は弱めない — 押す所が 1 段深くなるだけで、出し分け・確定までの流れ・本人確認・API の引数・知らせを同じく確かめる。`src/components/members/__tests__` の既存のテスト（`StaffCredentialsCard.test.tsx`）は運営の画面の部品のテストで、名前を変える 3 つの部品を読まない（変えない）

### F4. 画面（`frontend/src/pages/MemberManagement.tsx`）
- `useMembers` から `changeRole` を受け取り、`handleChangeRole(member, userId)` を足す:
```ts
const ROLE_CHANGE_FAILED = '役割を変えられませんでした。もう一度お試しください';
const handleChangeRole = async (member: Member, userId: string) => {
  const { next } = roleChangeOf(member.role);
  try {
    const updated = await reauth.withReauth((token) =>
      changeRole.mutateAsync({ reauthToken: token, memberId: member.id, role: next }));
    toast.success(roleChangedText(updated.role, userId)); // 知らせはサーバーの応答の役割で決める（手元の一覧の役割に頼らない・レビュー F3）
  } catch (error) {
    if (!(error instanceof ReauthCancelledError)) toast.error(apiErrorText(error, ROLE_CHANGE_FAILED));
  }
};
```
- `renderRow` の自分でない行の操作の欄: 並びを［登録用リンク］［パスキー］（［リンクを取り消す］）→［その他の操作］（⋮・右端）にする。`busy` はその行の役割の変更か外す処理が動いている間（`changeRole.isPending && changeRole.variables?.memberId === member.id` または同じ形の `remove`）
- 自分の行は今のまま「（自分は操作できません）」（［その他の操作］を出さない・AC4）
- 冒頭のコメントに「自分以外のメンバーを管理者にする・管理者をメンバーに戻す（I758）」を足す
- 表の `minWidth`（720）は変えない（狭い幅は横に流れる枠で届く。手動 No.6 で見る）。横幅 1280 でリンクを発行中の行の操作が表の中に収まることは手動 No.7 で見る（AC8）

## 5. 実装手順（ステップ）
1. 確かめ直しの共通の関数と、外す処理の置き換え（B1 の `lock_manageable_target`・B2）→ TC-10（I757 のテストがそのまま通る）
2. 役割の変更の処理・入力・API（B1 の `change_role`・B3・B4）と新しいテスト → TC-01〜TC-09（ステップ 1 の後）
3. OpenAPI の契約と横断のテストの表（B5・B6）→ TC-11（ステップ 2 の後。経路ができてから作り直す）
4. 画面（F1〜F4）と画面のテスト → TC-12〜TC-15（ステップ 3 の後。作り直した型を使う）
5. 画面の確かめ（手動 No.1〜No.6・Playwright MCP。ステップ 4 の後）

- 実装後にサービスの再起動は要らない（ファイルの削除・サービスの停止は無い。マイグレーションも無い）

## 6. テスト計画
### 自動
- テストのレベル: 役割の変更・権限・組織の境界・同時の戻し合い＝pytest（API の結合のテスト・`backend/accounts/tests/test_I758_change_member_role.py`）。画面の流れ（確認 → 本人確認 → 呼び出し → 知らせ・自分の行に出ない・役割でボタンが替わる）＝Vitest＋Testing Library（`frontend/src/pages/__tests__/MemberManagement.test.tsx` に足す）。E2E は足さない（メンバー管理の E2E は無く、画面を通す流れと、変えられた本人の画面の切り替わりは手動の画面の確かめで見る。管理の API が使える・使えないは pytest が確かめる）
- 規約 §13 の必ず書くテスト: 未ログイン（401）・ほかの組織（404）・権限の足りない人（403）・自分（400）・本人確認なし（403）・入力の誤り（400）・正常（200 と変わった役割・管理の API の 200/403）
- 再発防止: 同時に戻し合っても管理者が 0 人にならない（TC-08 は確かめ直しを外すと落ちる）
- 詳細は `docs/tests/open/I758_auto_test.md`
### 手動
- 画面の確かめ（Claude・Playwright MCP）: 組織 A の管理者 `e2e_user_a` で、組織 A のメンバー `e2e_user_c` を管理者にしてから、`e2e_user_c` でログインして管理のメニューが出ることを見る。最後に `e2e_user_c` をメンバーに戻す（E2E の前提を元に戻す）。`docs/tests/open/I758_manual_test.md`

## 7. ロールバック
- PR を revert する。DB の変更は無い（マイグレーションなし）。変えた役割は残るので、戻したい人は revert の前に画面か Django の管理画面で戻す（開発の DB はイシューの初めに取った控え `backup_I758_before_20261213_014520.sql` で戻せる）

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| ほかの組織の人を番号で指して管理者にできる | `get_queryset` で組織に絞った結果の 404（I757 と同じ）。TC-03 で 404 と役割が変わらないことを確かめる | 回避 |
| 一般のメンバーが自分や他人を管理者にする（権限の昇格） | `IsOrgMemberManager`・本人確認（`HasRecentReauth`）・自分あての 400。TC-04・TC-06 | 回避 |
| 管理者どうしが同時に戻し合って管理者が 0 人になる | 2 人の行をロックして確かめ直す（B1）。TC-08 で確かめ直しを外すと落ちることを確かめる | 回避 |
| 確かめ直しを共通にして外す（I757）の振る舞いが変わる | 条件は I757 のまま移すだけ。I757 のテスト（TC-08 を含む）をそのまま流す（TC-10） | 回避 |
| mixin に足して運営の操作にも本人確認が付く | `MemberViewSet` の中だけで `credential_write_actions` を広げる（B4） | 回避 |
| R1: 管理者は全員同じ立場なので、後から管理者になった人が組織を作った人をメンバーに戻せる | 設計確認メモ（2026-12-13）で決めた仕様。戻された人もデータは失わず、ほかの管理者がまた管理者にできる。「持ち主」の立場は #669 | 受け入れ |
| R2: メンバーに戻された人の画面には、次に読み込むまで管理のメニューが残る | API は次の呼び出しから断る（調査結果 2）。画面の切り替えの知らせは細部（後に回す） | 受け入れ |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ・2026-12-13）:
- 行のボタンの文言: ［管理者にする］（メンバーの行）／［メンバーに戻す］（管理者の行）。［外す］と取り違えないため
- 確認のダイアログ → 管理者自身のパスキーでの本人確認（［外す］と同じ）→ 変更
- 管理者は全員同じ立場（組織を作った人を特別扱いしない）
- 自分の役割は変えられない（自分の行に出さない・API は 400）。「公式」の組織の管理者は見るだけ（出さない・API も断る）
- 役割の変更はすぐに効く

文言（設計確認でユーザーが「UI/UX 的にベストなものに」と委ねた範囲。ボタンの文言・流れは確定済みで、ダイアログと知らせの文はその言い方と I757 の形に合わせて Claude が決めた）:
| 場面 | 管理者にする（メンバーの行） | メンバーに戻す（管理者の行） |
|---|---|---|
| 行の［その他の操作］（⋮）のメニューの項目 | 管理者にする（アイコン `AdminPanelSettings`） | メンバーに戻す（アイコン `RemoveModerator`） |
| ダイアログの見出し | `〇〇 さんを管理者にしますか？` | `〇〇 さんをメンバーに戻しますか？` |
| ダイアログの本文 | `管理者は、問題・科目・メンバーを管理できます。ほかの人を組織から外すこともできます。` | `問題・科目・メンバーの管理ができなくなります。アカウントと学習の記録はそのまま残ります。` |
| ダイアログのボタン | 左［やめる］・右［管理者にする］ | 左［やめる］・右［メンバーに戻す］ |
| 成功の知らせ | `〇〇 さんを管理者にしました` | `〇〇 さんをメンバーに戻しました` |
| 失敗の知らせ | `役割を変えられませんでした。もう一度お試しください`（サーバーの文があるときはその文・`apiErrorText`） | 同じ |
（〇〇 はユーザー ID）

Claude が決めた（技術的な選択と理由）:
- 経路は `PATCH /api/members/<pk>/role/`（詳細の経路の PATCH にしない）— 詳細の経路は I757 で DELETE だけにして、GET・PATCH・PUT の 405 を既存のテストが確かめている（調査結果 8）。役割だけを受け取る経路を分けると、ほかの欄を書き換える入口ができない
- 応答は 200 で変えた後の `Member` — 画面は一覧を読み直すが、API の利用者が結果を確かめられる形にする。集計の値は `get_object` の注釈をそのまま使い、問い合わせを足さない
- 確かめ直しを `member_management.lock_manageable_target` に移し、外す（I757）と共通にする — 同じ条件の写しを 2 つ持つと、片方だけ直して穴になる。置き場所を `account_deletion.py` にしないのは、役割の変更が消す処理ではないため
- 同じ役割への変更は書き換えずに 200 — 二重に押した・画面が古いときにエラーにしない（冪等）
- 相手の確かめ（404・自分の 400）を入力の確かめ（400）より先にする — 範囲の外の人の有無を入力の誤りで探らせない（規約 §5）
- 無効のメンバー（`is_active=False`）の役割も変えられる — `ensure_target(for_issue=False)`（I757 の外すと同じ）。ログインできない人の役割を変えても害は無く、断る理由を足すのは細部
- 役割の変更と［外す］は［その他の操作］（⋮）のメニューにまとめる（2026-12-13 計画変更）— 行の操作が 5 つになり、リンクを発行中の行で［外す］が表の外に押し出された（横幅 1280 で確かめた）。よく使う［登録用リンク］［パスキー］は見えるまま残し、たまにしか使わない役割の変更と、取り消せない［外す］をメニューに入れるのが表の行の操作の定石（Material Design のデータの表・GitHub の組織のメンバーの画面と同じ形）。メニューの中で［組織から外す］は区切りの下・赤にし、役割の変更と離す
- 画面の部品は `MemberMoreActions.tsx` にし、`MemberCredentialActions` に足さない — 運営の画面と共有しているため（I757 と同じ）。部品は 200 行を超えない（規約 §4）
- 役割の変更のダイアログの確定は既定（青）の塗り — 取り消せる操作なので赤（取り消せない［外す］の色）にしない
- トーストは `react-hot-toast` を直接使う — 今のメンバー管理の画面と同じ（I757 の調査結果 12）
- 変えた後は一覧を読み直すだけ — 今の外す・発行と同じ
- 受け入れ条件の範囲の外の仕様は足さない（「持ち主」の立場・最後の管理者の特別な制限・変えたことの知らせのメール・追加のときに役割を選ぶ）

セキュリティ・BP:
- 入力の検証: 受け取るのは URL の利用者の番号（`lookup_value_regex` の UUID の形）・本人確認のヘッダー・本文の `role`（`ChoiceField` で `admin`/`user` だけ）。ほかの欄は読まない（mass assignment を起こさない）
- 認可（最小権限）: 管理できる組織の管理者だけ（`IsOrgMemberManager`）・自分の組織の人だけ（`get_queryset`）・運営のアカウントは対象外（`is_staff=False, is_superuser=False`）・自分は不可（`ensure_target`）・本人確認つき（`HasRecentReauth`）。権限は権限クラスで止める（規約 §10）。管理者にできるのは `admin` までで、運営（`is_staff`・`is_superuser`）にする入口は無い
- 機密データ: 応答は今の一覧の行と同じ項目だけ。ログは内部の ID と役割だけ
- OWASP: CSRF は JWT のヘッダーの認証で今と同じ。XSS はユーザー ID を React の文字として描くだけ（`dangerouslySetInnerHTML` を使わない）。SQL は ORM だけ。IDOR は組織の絞り込みの 404 で塞ぐ
- 依存の追加・更新は無い（pip-audit・npm audit の新しい対象なし）。bandit は MEDIUM 以上を直す・LOW は `# nosec` で抑える／npm audit は high・critical を直す（CI のまま）

設計判断の明示（イシューに明記 / 仮定で決めた）:
- ボタンの文言・本人確認・全員同じ立場・自分は不可・公式の組織は見るだけ・すぐに効く: イシューに明記
- ダイアログと知らせの文: 設計確認でユーザーが委ねた範囲で決めた（上の表）
- 経路・応答・確かめ直しの共通化・冪等・確かめの順・無効の人・部品の分け方・色と並び: 仮定で決めた（技術的な選択、または確定した文言と今の画面の形から決まるもの。要件・UI の価値判断の新しい仮定は無い）

- 一覧 docs/reviews/backlog/I224.md F9: 残す — ハーネスの行（`FILE=-`）で、この変更と関係しない
- 一覧 docs/reviews/backlog/I223.md B1〜B4: 残す — ハーネスの行（`FILE=-`）で、bot の停止の後片付け。この変更と関係しない

Danger Ops:
- 無（役割の変更は利用者がアプリの画面で行う操作で、取り消せる。マイグレーションなし。開発の DB は控えを取ってある）

P3/P5/P8: データ整合性（10）は下に書く。運用設計（11）・コスト（12）は影響なし（外部 API・非同期・新しいインフラなし）
P6: 13 に書く
P9: 15 に書く

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| 組織の「持ち主」のような特別な立場・組織を作った人を戻せなくする制限 | #669 | 幹を先に（I708）。設計確認メモ |
| 役割を変えたことを本人・ほかの管理者に知らせる／変えられた本人の画面をすぐに切り替える | #669 | 幹を先に（I708）。知らせ・細かい使い勝手 |
| メンバーを追加するときに役割を選ぶ | #669 | 幹を先に（I708）。追加の後に［管理者にする］で足りる |
| 無効のメンバーの役割の変更を断る・ボタンを出さない | #669 | 幹を先に（I708）。細かい使い勝手 |
| 本人確認の印（5 分間・何回でも使える）を 1 回きりにする・回数を制限する | #669 | 幹を先に（I708）。回数や量で悪用するものへの対策（I757 と同じ設計・セキュリティ設計レビューの Low） |
| メンバーに戻される前に受け付けた 1 件の処理を止める | #669 | 幹を先に（I708）。細かい使い勝手（セキュリティ設計レビューの Low） |
| メンバーに戻された人が管理者の時に発行した登録用リンクを取り消す | #669 | 幹を先に（I708）。細かい使い勝手（セキュリティ設計レビューの Low） |

## 10. データ整合性設計
- DB 制約: 変えない（`role` は今の `CharField(max_length=10, choices=ROLE_CHOICES, default='user')`）
- トランザクションの境界: `change_role` の `transaction.atomic()` の中で、2 人の行のロック → 確かめ直し → `role` の書き換えを行う
- 冪等: 同じ役割への変更は書き換えない（200）
- 同時の更新: 2 人の行を主キーの順にロックする（デッドロックを避ける）。戻し合いは後の方が 404（AC6・TC-08）。外すと役割の変更が重なっても、同じロックの順で片方ずつ通る
- マイグレーション: なし

## 13. 性能・UX設計
- 性能: 変えるのは 1 人ずつ。問い合わせはロック 1 回と書き換え 1 回。一覧の API は変えない
- 表示の状態: 一覧の読み込み中・失敗・空・データありは今の `MemberListBody` のまま。変えている間はその行のボタンを押せなくする（二重の送信を防ぐ）
- 確認の導線: 押す → 確認のダイアログ（何ができる・できなくなるかを書く）→ 本人確認 → 変える。［やめる］・Esc・外側を押すと何もしない
- アクセシビリティ: MUI の `Dialog`（フォーカスの閉じ込め・Esc）・見出しに結んだ名前・押す的は 44px 以上・色だけで伝えない（文字とアイコン）

## 15. プライバシー・コンプライアンス設計
- 個人の情報は増やさない・新しく出さない（応答は今の一覧の行と同じ項目）。ログは内部の ID だけ
- テナントの分離: 変えられるのは自分の組織の人だけ。応答に他の組織の情報を出さない
- 管理者にされた人は組織のメンバーの一覧（ユーザー ID・役割）を見られるようになる。同じ組織の中の情報で、管理者の役目に要るもの（組織が管理者を選ぶ）

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | ほかの組織の人・運営のアカウント・自分・本人確認なし・管理できない人・入力の誤りのどれでも、`PATCH /api/members/<pk>/role/` で役割が変わらない（TC-03・TC-04・TC-05・TC-06 が状態コードに加えて、相手の `role` を DB から読み直して確かめているか） |
| V2 | 1 | 読んで可 | 同時に戻し合っても管理者が 0 人にならない。TC-08 が「ロックの後の確かめ直し」を外す失敗の注入で落ちることを、常設の TC-08b（`mock.patch` で確かめ直しを弱めた写しに替えると管理者が 0 人になる）が確かめているか（確かめ直しが無くても通る見かけだけのテストでないか） |
| V3 | 2 | 読んで可 | 管理者にした人が管理の API（問題・科目・メンバー）を使え、戻した人が使えなくなることを、役割の値ではなく、変える前に作った本物の access トークンを使い回した API の 200／403 で確かめているか（TC-02） |
| V4 | 3 | 読んで可 | 確かめ直しを共通の関数に移した後も、I757 の外すの確かめ（TC-08 の 3 つの場合）がそのまま通るか（TC-10） |

## 計画変更記録
- 2026-12-13 plan-review: 計画書の記載: [TC-02 は `force_authenticate`・TC-08 の失敗の注入は実装の時の一時の確かめ] → 採った方法: [TC-02 は変える前に作った本物の access トークンを使い回す。TC-08 の失敗の注入を常設の TC-08b（`mock.patch`）にする。手動テストに失敗の時の戻し方を足す] — 理由: 計画レビューの Warning 2 件・Info 1 件。応答を `target_now` から返す Info は、集計の注釈を持つのが `target` の側なので採らない（ロック後に書き換わる経路は無い）。計画レビューのやり直し: 不要（findings への対応の追記だけ）
- 2026-12-13 implement: 計画書の記載: [F3 `ChangeRoleAction.tsx` は `RemoveMemberAction` と同じ形の別の部品・F4 は画面が次の役割と知らせの文を三項で決める] → 採った方法: [確認のダイアログを共通の部品 `frontend/src/components/members/ConfirmActionButton.tsx`（label・icon・color・title・body・busy・onConfirm）にし、`RemoveMemberAction.tsx`（I757）と `ChangeRoleAction.tsx` はその薄い包みにした。次の役割・ダイアログ・知らせの文は `ChangeRoleAction.tsx` の 1 つの表にまとめ、画面は `roleChangeOf(member.role)` で読む] — 理由: /simplify の再利用・簡潔さ・位置の 3 つの点検が同じ写しを指摘した（約 35 行の写し・ダイアログの直しが 2 か所になる）。表は添字で引かず 2 つの枝で選ぶ（ESLint の `security/detect-object-injection` を無効にしない）。見た目・文言・振る舞いは変えない（I757 の画面のテストがそのまま通り、画面でも［外す］のダイアログが前と同じことを確かめた）。計画レビューのやり直し: 不要（範囲・受け入れ条件を変えない）
- 2026-12-13 implement: /simplify で採らなかった指摘: (1) 役割の変更で一覧の集計（パスキーの数・リンク）を問い合わせる・画面が応答を使わず一覧を読み直す（効率）— 応答は 200 で変えた後の `Member` と計画で決めた形。操作はまれで、1 回の問い合わせの差 (2) テストの下準備が I757 と重なる（簡潔さ）— このプロジェクトはイシューごとのテストのファイルに下準備を持つ形。共通にするのは別の整理 (3) 応答を `target_now` から返す — 計画レビューの Info と同じ理由で採らない。計画レビューのやり直し: 不要
- 2026-12-13（マージの前・ユーザーの「BP の観点でベストなやり方で」の依頼から）: 行の操作を［その他の操作］（⋮）のメニューにまとめる（F3・F4・AC1・AC2・AC4 の言い方・AC8 を足した）。理由: 横幅 1280 でリンクを発行中の行の［外す］が表の外に押し出されていた（今回のボタンで悪くなった）。あわせてレビューの F3（知らせを手元の一覧の役割で決める）を直し、知らせはサーバーの応答の役割で決める。部品のファイルは消さずに名前を変える（`git mv`）。方式・範囲・受け入れ条件を変えるので計画レビューを通し直す
- 2026-12-13 plan-review（2 回目・0322）: Blocker「後に回す項目の表に、残余リスクで #669 に回した 3 件が無い」→ 表に 3 行を足した。Warning「書き換える既存のテストと理由が無い」→ F3 に「書き換えるテスト」を足した。Warning「計画変更の記録が散らばっている・AC の順」→ 変更の記録をこの節に集め、AC8 を AC7 の後へ動かした。方式・範囲・受け入れ条件は前回の計画変更から変えていない
- 2026-12-13 plan-review（3 回目・0324・HIGHRISK）: Warning「影響範囲の Frontend の欄が名前を変える前のまま」→ 新しい名前と書き換える画面のテストを書いた（再レビューは要らない・範囲は変えない）
- 2026-12-13 implement（計画変更の後）: 計画書の記載: [確認のダイアログの `onExited` でフォーカスを［その他の操作］へ戻す] → 採った方法: [書かない。MUI の Menu と Dialog がすでに開く前の要素へ戻す] — 理由: 戻しの処理を外しても TC-14 のフォーカスの確かめが通り、画面（Playwright）でも閉じた後のフォーカスが［その他の操作］にあった。同じことを 2 か所で行う写しになるため。TC-14 のフォーカスの確かめは振る舞いの確かめとして残す（失敗の注入はしない）。計画レビューのやり直し: 不要（範囲・受け入れ条件を変えない）
- 2026-12-13 implement（計画変更の後・画面の確かめから）: 計画書の記載: [［その他の操作］のボタンを処理の間 `disabled`] → 採った方法: [ボタンは押せるまま、メニューの項目を `disabled`] — 理由: 確定の後にボタンが押せなくなり、フォーカスがページの本体へ落ちた（Playwright で確かめた）。二重の送信は項目で防げる。計画レビューのやり直し: 不要（範囲・受け入れ条件を変えない）
- 2026-12-13 implement（計画変更の後・/simplify）: 採った: (1) メニューの開閉を `anchorEl` の 1 つの状態にまとめる（MUI の決まった形・ref を使わない）(2) 成功の知らせの文言を役割の表 `ROLE_CHANGE` の `done` に戻し、`roleChangedText` は応答の役割で表の組を選ぶだけにする。採らなかった: (a) 確認のダイアログを 1 つにまとめる — 閉じる動きの途中で文言が入れ替わる（2 つのままが安全）(b) 行の外に部品をまとめる — 効率の点検で、閉じた Dialog・Menu は何も描かず、行の数も少ないので得るものが無い (c) ほかの確認のダイアログ（`IssueLinkConfirmDialog`・パスキーの削除の 2 か所）を `ConfirmActionDialog` に寄せる — 差分の外。#669 に同梱する（retro）。計画レビューのやり直し: 不要

## レビュー結果
- [20261213_0324 判定: ✅ 完了](../../reviews/closed/I758_plan_review_20261213_0324.md)
- [20261213_0322 判定: 差し戻し（Blocker 1件）](../../reviews/closed/I758_plan_review_20261213_0322.md)
- [20261213_0217 判定: ✅ 完了](../../reviews/closed/I758_plan_review_20261213_0217.md)

## セキュリティレビュー結果

**実施日**: 2026-12-13

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Low | 認証・認可 | 本人確認の印（`X-Reauth-Token`）は 5 分の間なら何回でも使える。access トークンと印の両方を盗まれると、その間に組織のメンバーを続けて管理者にできる | 今の資格情報の操作・外す（I757）と同じ設計。1 回きりの印・回数の制限は後に回す（幹を先に・I708「回数や量で悪用するものへの対策」）。受け入れ（残余リスク） |
| Low | 認証・認可 | 管理者にされた人は、ほかの管理者（組織を作った人を含む）をメンバーに戻し・外せる | 設計確認メモ（2026-12-13）で決めた仕様（全員同じ立場）。「持ち主」は #669。確認のダイアログの本文で「ほかの人を組織から外すこともできます」と知らせる |
| Low | 認証・認可 | メンバーに戻された人が、戻される前に権限の確かめを通った処理（問題の保存など）は最後まで進む | 権限は呼び出しごとに確かめる（調査結果 2）。次の呼び出しから 403。受け付け済みの 1 件は止めない（I757 の確かめ直しと違い、データの破壊・管理者 0 人には当たらない）。受け入れ |
| Low | 認証・認可 | メンバーに戻された人が管理者の時に発行した登録用リンクは、期限まで使える | 発行はその時点で正当な操作。リンクで迎えるのは同じ組織の、管理者が作ったメンバー本人だけ（I620）。ほかの管理者は［リンクを取り消す］で止められる。受け入れ |
| Low | マルチテナント | 番号で他の組織の人を指す（IDOR）・入力の誤りで他の組織の人の有無を探る | 必須: `get_queryset` で組織と運営でない人に絞った結果の 404 を、入力の確かめより先に返す（B4）。TC-03・TC-05 (e) |
| Low | 入力検証 | 本文の他の欄（`is_staff`・`organization` など）で権限や組織を書き換える（mass assignment） | 必須: `MemberRoleSerializer` は `role` の `ChoiceField`（`admin`/`user`）だけ。書き換えは `update_fields=['role', 'updated_at']`。TC-05 (d) |
| なし | 機密情報 | 応答は今の一覧の行と同じ項目。ログは内部の ID と役割だけ（TC-09） | — |
| なし | OWASP Top 10 | XSS: ユーザー ID は React の文字として描く。SQLi: ORM だけ。CSRF: 認証は JWT のヘッダー。IDOR は上の行 | — |
| なし | ファイル操作 | 無し | — |
| なし | 外部通信 | 無し | — |
| なし | 依存ライブラリ | 追加・更新なし（アイコンは今の `@mui/icons-material`） | — |

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | `PATCH /api/members/<pk>/role/` | 未認証 | 番号を当てて管理者にする | 401・役割が変わらない | Yes: TC-06 (a) | No | なし | High |
| 2 | 同 | 一般のメンバー | 自分や他人を管理者にする（権限の昇格） | 403（`IsOrgMemberManager`）・自分は 400 | Yes: TC-06 (b)・TC-04 | No | なし | High |
| 3 | 同 | 組織 A の管理者 | 組織 B の人・公式の組織の人・運営のアカウントの役割を変える | 404・役割が変わらない | Yes: TC-03 | No | なし | High |
| 4 | 同 | 公式の組織の管理者 | ひとりで使う人を管理者にする | 403（`can_manage_members` が偽） | Yes: TC-06 (c) | No | なし | High |
| 5 | 同 | 組織の管理者（盗まれた access だけ） | 本人確認を通さずに仲間を管理者にする | 403（`HasRecentReauth`）・古い印も 403 | Yes: TC-06 (d)(e) | No | 印も盗まれた場合は 5 分の間続けて変えられる（設計レビューの Low） | Medium |
| 6 | 同 | 組織の管理者 | 本文に `is_staff`・`organization` を混ぜて運営にする・他の組織へ移す | `role` だけを読む | Yes: TC-05 (d) | No | なし | High |
| 7 | 同 | 組織の管理者 2 人 | 同時にお互いをメンバーに戻して管理者を 0 人にする／無効にされた後・外された後の受け付け済みの操作 | ロックの後の確かめ直しで後の方が 404 | Yes: TC-08・TC-08b（失敗の注入を常設） | No | なし | Medium |
| 8 | 管理の API（問題・科目・メンバー） | メンバーに戻された人（古い access トークン） | 戻された後も管理を続ける | 次の呼び出しから 403 | Yes: TC-02（変える前のトークンを使い回す） | Yes: 手動 No.5 | 受け付け済みの 1 件は最後まで進む（設計レビューの Low） | High |
| 9 | 画面の［管理者にする］［メンバーに戻す］ | 組織の管理者 | 自分の行から自分の役割を変える | 自分の行に出ない・API も 400 | Yes: TC-04・TC-12 | Yes: 手動 No.1 | なし | Low |

### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 0件 | 0件（High の 6 件はどれも設計とテストで守られている） |
| Medium  | 0件 | 2件 |
| Low     | 6件 | 1件 |

### 計画変更（2026-12-13・行の操作のメニュー）の追加の確かめ
- セキュリティ設計レビュー: 設計上のリスクなし（API・権限・入力・ログは変えない。画面の配置と、知らせの文を応答の役割で決めるだけ。ユーザー ID は今までどおり React の文字として描き、メニューの項目にも HTML を差し込まない）
- 攻撃シナリオレビュー: 新しい入口なし。［その他の操作］は自分の行に出さず（AC4・TC-12）、API の 400 も変わらない。取り消せない［組織から外す］は区切りの下・赤・確認のダイアログつきで、役割の変更と取り違えにくい（誤操作の防ぎは I757 と同じ確認と本人確認）
- サマリー: Blocker 0・High 0・Medium 0・Low 0

### 残余リスク処遇
（retro・2026-12-13）
- Blocker・High・Medium は無い
- 受け入れて後へ回す（Low）: 本人確認の印の 5 分の使い回し・戻される前に受け付けた 1 件・戻された人が発行したリンク → #669 に同梱（I757 と同じ設計で、データの破壊・組織の越境に当たらない）
