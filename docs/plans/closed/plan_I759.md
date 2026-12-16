# I759 計画書: 会員とひとりの利用者が自分で退会する（根幹）

## 基本情報
- **計画書ID**: plan_I759
- **関連イシュー**: #759
- **Draft PR**: #769
- **作成根拠資料**: docs/issues/open/I759.md（GitHub #759 の本文の写し）
- **実装後評価**: docs/reviews/open/I759_review.md
- **作成日**: 2026-12-13

## 1. 背景/目的
- シンプルパターンを画面で通したところ、組織の会員にも、ひとりの利用者（「公式」の組織の一般のメンバー・I734）にも、自分で退会する手段が無かった
- 目的: 本人が設定の画面（`/settings`）から退会し、自分のアカウント・学習の記録・パスキーを消せるようにする（根幹だけ。猶予・取り消し・集計の残し方は #670・#673）

### 調査結果
**原因の概要**: 本人が自分を消す API と、設定の画面の操作がまだ無い。利用者を消す処理そのもの（`delete_account`）は I757 で作ってあるので、それを使い回す。

**詳細**:
1. API: `UserProfileView`（`backend/accounts/views.py:536`・`/api/auth/me/`）は `RetrieveUpdateAPIView` で、参照と更新だけ。権限は `IsAuthenticated` だけ
2. 消す処理: `backend/accounts/account_deletion.py` の `delete_account(*, user)` は `revoke_sessions`（refresh を失効の表へ）→ `user.delete()`。関数の中で `transaction.atomic` を張っておらず、呼ぶ側（`remove_member`）の atomic を前提にしている（#759 のコメント・I757 コードレビュー F3）
3. 消えるもの・残るもの（I757 の調査結果 4 のとおり）: 利用者を CASCADE で参照するもの（パスキー・登録用リンク・クイズの回と回答・間隔反復・分析など）は一緒に消える。`Problem.created_by` は I757 で `SET_NULL` にしてあり、組織の科目・問題は残る
4. ログイン中の状態: `revoke_sessions` で refresh を失効の表に入れると、古い refresh の延長は 401。access は利用者を引き直すので、利用者が無ければ 401（I757 の TC-01 と同じ確かめ方）
5. 本人確認: `HasRecentReauth`（`backend/accounts/permissions.py:8`・ヘッダー `X-Reauth-Token`）。画面は `usePasskeyReauth`（`frontend/src/hooks/usePasskeyReauth.ts`）と `PasskeyReauthDialog`（`frontend/src/components/settings/PasskeyReauthDialog.tsx`）。パスキーの削除・メンバーを外す操作と同じ部品
6. 確かめ直し: `member_management.lock_manageable_target`（`backend/accounts/member_management.py:12`）は、ロックの後に相手が運営（`is_staff`・`is_superuser`）になった場合を見ていない（#759 のコメント・I757 コードレビュー F2）。範囲の外の運営は `MemberViewSet.get_queryset` が先に 404 にしているので、穴は受け付けからロックまでの間に限られる
7. 最後の 1 人の管理者: 管理者の数を数える処理は今どこにも無い。管理者を減らす操作（外す・メンバーに戻す）は、ロックした 2 人の行の確かめ直しで 0 人を防いでいる（I757 AC7・I758）。退会は本人 1 人の操作なので、同じ組織の管理者の行をまとめてロックして数え直す必要がある（2 人の管理者が同時に退会すると、それぞれが「ほかに 1 人いる」と数えて 0 人になりうる）。行のロックは主キーの順に 1 回の問い合わせで取る（本人 → ほかの管理者の順に別々に取ると、2 人が逆の順で待ち合って行き詰まる）
8. 画面に出す印: `/api/auth/me/` とログインの応答の `user` は `UserSerializer`（`backend/accounts/serializers.py:187`）。画面の利用者の型は手書きの `User`（`frontend/src/services/types.ts:16`）で、`can_manage_members` などの印を同じように足してきた。`/api/auth/me/` は OpenAPI の契約（`backend/core/openapi.py` の `CONTRACT_PATHS`）の外だが、パスキーのログイン（契約の中）の応答に `UserSerializer` が入るので、印を足すと `backend/openapi.yaml`・`frontend/src/types/api/schema.d.ts` を作り直す
9. 横断のテスト: `backend/core/tests/test_I446_cross_api_tenant_isolation.py` の `test_route_table_matches_urlconf` は経路の表の食い違いで落ちる。`PUT`・`PATCH api/auth/me/` は `OUT_OF_SCOPE` にあり、`DELETE api/auth/me/` を足す
10. 画面のログアウト: `AuthContext.handleLogout`（`frontend/src/contexts/AuthContext.tsx:88`）は `authService.logout()`（`frontend/src/services/auth.service.ts:23`。ログアウトの API に refresh を送ってから手元の保存を消す）を呼ぶ。退会の後は refresh がもう失効しているので API を呼ばず、手元の保存だけを消す
11. 確認のダイアログ: メンバー管理の確認は共通の部品 `ConfirmActionDialog`（`frontend/src/components/members/ConfirmActionDialog.tsx`。左［やめる］・右に塗りの確定・`aria-labelledby`・押す的 44px）。同じ部品を使い、アプリの中の確認の形をそろえる
12. 設定の画面の並び（`frontend/src/pages/Settings.tsx`）: アカウント情報・学習設定 → 組織の情報 → パスキー → 学ぶ科目 → 表示の設定・通知の設定、の順で、最後は `Grid` の最後の `item`。648 行あるので、退会の欄は別の部品にする（React 規約 §4 の 200 行）
13. 開発の DB の確かめ用の人: 組織 A（`E2E Org A`）の管理者は `e2e_user_a` 1 人だけ（最後の 1 人の管理者の表示を確かめられる）。「公式」の組織は `E2E 公式`（有効）

## 2. 受け入れ条件
- [ ] AC1: 組織の一般のメンバーが設定の画面の［退会する］→ 確認のダイアログの［退会する］→ 本人確認 を通すと、ログインの画面に移って「退会しました」と出て、その人はもうログインできない（同じ ID とパスワード・前の access・前の refresh のどれでも入れない）
- [ ] AC2: ひとりの利用者（「公式」の組織の一般のメンバー）も同じ操作で退会できる
- [ ] AC3: ほかに有効な管理者がいる管理者は退会できる。退会した人のアカウント・学習の記録・パスキーは DB に残らず、組織の科目・問題（その人が作った問題を含む）は残る
- [ ] AC4: 組織にほかの有効な管理者（運営のアカウントを除く）がいない管理者は退会できない。画面は［退会する］が押せず、欄の中に「ほかに管理者がいないため退会できません。先にメンバー管理でほかの人を管理者にしてください。」が出る。API は 400 で断り、何も消えない
- [ ] AC5: 2 人の管理者が同時に退会しても、組織の管理者が 0 人にならない（後の方が 400 になる）
- [ ] AC6: 運営のアカウント（`is_staff`・`is_superuser`）は退会できない。画面に退会の欄が出ず、API は 403
- [ ] AC7: 本人確認の無い・古い呼び出しと、未ログインの呼び出しは断られ（403・401）、何も消えない
- [ ] AC8: 退会でほかの人・ほかの組織のものは消えない（退会の API は番号を受け取らず、指すのはログイン中の本人だけ）

## 3. 影響範囲
- Backend: `accounts`（`views.py` の `UserProfileView`・`account_deletion.py`・`member_management.py`・`permissions.py`・`models.py`〔印の算出〕・`serializers.py`〔印〕）・`backend/openapi.yaml`（作り直し）
- Frontend: 設定の画面（`pages/Settings.tsx`・新しい `components/settings/WithdrawalCard.tsx`）・`contexts/AuthContext.tsx`（退会の後のログアウト）・`services/auth.service.ts`（退会の API・手元の保存を消す処理を分ける）・`services/types.ts`（印）・`types/api/schema.d.ts`（作り直し）
- DB: なし（マイグレーションなし。行を消すのは利用者の操作のときだけ）
- Config/Infra: なし（依存の追加なし）

## 4. 変更点一覧（具体）

### 修正アプローチ
- 消す処理は I757 の `delete_account` を使い回し、本人の退会はその手前に「本人と同じ組織の管理者の行をまとめてロックし、ほかに管理者がいるかを数え直す」処理を置く（`account_deletion.withdraw`）
- API は今の `/api/auth/me/` に `DELETE` を足す（本人の情報の資源をそのまま消す形。番号を受け取らないので、ほかの人を指せない）。運営を断るのは権限クラス、最後の管理者を断るのはサービス
- 画面は「押す前に分かる」ようにする: `/api/auth/me/` に退会できない理由の印（`withdrawal_block`）を足し、設定の画面の最後の欄がそれで出し分ける
- 流れはメンバーを外すときと同じ（確認 → 本人確認 → 呼び出し）。退会の後は手元のログインの情報とキャッシュを消してログインの画面へ

### B1. 退会できない理由の印（`backend/accounts/models.py` の `User`）
達成すること: 画面と API が同じ条件で「退会できない理由」を判定する（`can_manage_members` と同じく 1 か所に書く）。
```python
WITHDRAWAL_BLOCK_STAFF = 'staff'
WITHDRAWAL_BLOCK_LAST_ADMIN = 'last_admin'

def other_org_admins_q(self) -> models.Q:
    """同じ組織のほかの有効な管理者（運営のアカウントは数えない）。退会の最後の管理者の判定（I759）"""
    return (models.Q(organization_id=self.organization_id, role='admin', is_active=True,
                     is_staff=False, is_superuser=False) & ~models.Q(pk=self.pk))

@property
def withdrawal_block(self) -> str | None:
    """本人の退会ができない理由（I759）。'staff'（運営）・'last_admin'（ほかに管理者がいない）・None（できる）"""
    if self.is_staff or self.is_superuser:
        return WITHDRAWAL_BLOCK_STAFF
    if (self.role == 'admin' and self.organization_id is not None
            and not User.objects.filter(self.other_org_admins_q()).exists()):
        return WITHDRAWAL_BLOCK_LAST_ADMIN
    return None
```
- 問い合わせは管理者のときだけ 1 回（`/api/auth/me/`・ログインの応答の 1 人分だけなので N+1 にならない。`AdminUserSerializer` は `UserSerializer` を継がないので運営の一覧には入らない）
- 組織の無い管理者（運営の作った人など）は数えない（組織が無ければ管理する組織も無い）

### B2. 消す処理（`backend/accounts/account_deletion.py`）
達成すること: (1) `delete_account` を単独で呼んでも半端に残らない (2) 本人の退会で、同時に退会しても管理者が 0 人にならない。
```python
LAST_ADMIN = 'ほかに管理者がいないため退会できません。先にメンバー管理でほかの人を管理者にしてください'

def delete_account(*, user: User) -> None:
    """refresh の失効と利用者の削除を 1 つのトランザクションで行う（呼ぶ側の atomic の中でも安全・I759）"""
    with transaction.atomic():
        revoke_sessions(user=user)
        user.delete()


def _is_org_admin(user: User) -> bool:
    return user.role == 'admin' and user.organization_id is not None


def _lock_withdrawal_rows(*, user: User) -> list[User]:
    """本人の行と、本人が組織の管理者ならほかの管理者の行を、主キーの順に 1 回でロックして読み直す

    管理者でない本人（一般のメンバー・ひとりの利用者）は本人の 1 行だけをロックする（ロックを広げない）
    """
    condition = models.Q(pk=user.pk)
    if _is_org_admin(user):
        condition |= user.other_org_admins_q()
    return list(User.objects.select_for_update().filter(condition).order_by('pk'))


def withdraw(*, user: User) -> None:
    """本人が退会する（I759）。ロックしてから確かめ直す

    2 人の管理者が同時に退会すると、後の方はロックを待った後に相手が消えているので、ほかの管理者が
    いないと数えて 400 になる（管理者が 0 人にならない）。受け付けの後に消えた・運営になった本人は止める
    """
    with transaction.atomic():
        locked = _lock_withdrawal_rows(user=user)
        me = next((u for u in locked if u.pk == user.pk), None)
        if me is None:
            raise Http404
        if _is_org_admin(me) and not _is_org_admin(user):
            # 受け付けの後に管理者になった。ほかの管理者の行もロックして数え直す（本人の行はロック済み）
            locked = _lock_withdrawal_rows(user=me)
        if me.is_staff or me.is_superuser:
            raise PermissionDenied
        if _is_org_admin(me) and not any(u.pk != me.pk for u in locked):
            raise ValidationError(LAST_ADMIN)
        delete_account(user=me)
    logger.info('account withdrawn user_id=%s', user.pk)
```
- ロックの範囲（計画レビュー W4）: 一般のメンバー・ひとりの利用者の退会は本人の 1 行だけ。組織の無い人では `other_org_admins_q` を足さない（`organization_id=None` が「組織の無い管理者」全員に当たらない）
- 受け付けの後に管理者になった人の 2 回目のロックは、本人の行を持ったままほかの管理者の行を取るので、主キーの順にならず、同時の操作と待ち合うことがありうる。PostgreSQL が行き詰まりを見つけて片方を失敗にする（データは壊れない・やり直せる）。起きるのは「役割の変更」と「その人の退会」と「ほかの管理者の操作」が同時に重なるときだけ（R7）
- `ValidationError`・`PermissionDenied` は `rest_framework.exceptions` のもの（`core.exceptions.custom_exception_handler` が `{"error": {...}}` の形にする）
- ロックの問い合わせの WHERE は、待った後に PostgreSQL が行を読み直して当てはめ直す（READ COMMITTED。消えた行・役割の変わった行は入らない）ので、ロックの後の `locked` がそのまま「今のほかの管理者」になる
- `remove_member`（`lock_manageable_target` で 2 人の行をロック）と同じく主キーの順で取るので、外す操作と退会が重なっても順番待ちになる
- ログは利用者の番号だけ（規約 §11）

### B3. 確かめ直しに運営の条件を足す（`backend/accounts/member_management.py` の `lock_manageable_target`）
- 条件に `or target_now.is_staff or target_now.is_superuser` を足す（404。受け付けの後に運営になった相手を外さない・役割を変えない）。docstring に 1 行足す

### B4. 権限（`backend/accounts/permissions.py`）
```python
class IsWithdrawableAccount(BasePermission):
    """本人の退会（I759）: 運営のアカウント（is_staff・is_superuser）は退会できない"""
    message = '運営のアカウントは退会できません'

    def has_permission(self, request, view):
        user = request.user
        return not (user.is_staff or user.is_superuser)
```
- `withdrawal_block` の運営の条件と同じ（運営かだけを見るので、管理者の数の問い合わせをしない）
- 403 の文は `custom_exception_handler` が `この操作を実行する権限がありません` にそろえる（I757 と同じ）

### B5. API（`backend/accounts/views.py` の `UserProfileView`）
- 継承を `generics.RetrieveUpdateDestroyAPIView` にし、`get_permissions` で `DELETE` のときだけ足す:
```python
def get_permissions(self):
    """退会（DELETE）だけ、運営を断り・直前の本人確認を求める（I759）。参照・更新は今のまま"""
    if self.request.method == 'DELETE':
        return [permissions.IsAuthenticated(), IsWithdrawableAccount(), HasRecentReauth()]
    return [permissions.IsAuthenticated()]

@extend_schema(request=None, responses={204: None})
def destroy(self, request, *args, **kwargs):
    """本人の退会（I759）。指すのはログイン中の本人だけ。処理は account_deletion.withdraw"""
    account_deletion.withdraw(user=request.user)
    return Response(status=status.HTTP_204_NO_CONTENT)
```

| 経路 | メソッド | 権限（`get_permissions` の結果） | 応答 |
|---|---|---|---|
| `/api/auth/me/` | DELETE | `IsAuthenticated`・`IsWithdrawableAccount`・`HasRecentReauth` | 204（本文なし） |
| `/api/auth/me/` | GET・PUT・PATCH | `IsAuthenticated`（今のまま） | 200（`UserSerializer`。`withdrawal_block` が増える） |

エラーの応答（形は `{"error": {"main_message", "sub_message", "details"}}`）:
| 場合 | 状態 | `sub_message` |
|---|---|---|
| 未ログイン | 401 | （simplejwt の既定の文） |
| 運営のアカウント（`is_staff`・`is_superuser`）・ロックの後に運営になった | 403 | `この操作を実行する権限がありません` |
| 本人確認の印が無い・古い | 403 | `この操作を実行する権限がありません` |
| ほかに有効な管理者がいない管理者（ロックの後の数え直しを含む） | 400 | `ほかに管理者がいないため退会できません。先にメンバー管理でほかの人を管理者にしてください` |
| 受け付けの後に本人が消えていた | 404 | （DRF の既定の文） |

### B6. 印の欄（`backend/accounts/serializers.py` の `UserSerializer`）
- `withdrawal_block = serializers.ChoiceField(choices=[WITHDRAWAL_BLOCK_STAFF, WITHDRAWAL_BLOCK_LAST_ADMIN], allow_null=True, read_only=True)` を足し、`fields`・`read_only_fields` に入れる。コメント「退会できない理由（画面が退会の欄を出し分ける。API の判定と同じ・I759）」
- スキーマと画面の型を `docs/runbooks/common-commands.md` の手順で作り直す（`backend/openapi.yaml`・`frontend/src/types/api/schema.d.ts`。手で直さない。`--fail-on-warn` で警告が出たら、`ENUM_NAME_OVERRIDES` などの設定で直す前に計画を直す）

### B7. 横断のテストの表（`backend/core/tests/test_I446_cross_api_tenant_isolation.py`）
- `OUT_OF_SCOPE` に `"DELETE api/auth/me/": "本人の退会。番号を受け取らず、指すのはログイン中の本人だけ（境界は accounts/tests/test_I759_withdraw.py）"` を足す

### F1. API を呼ぶ関数（`frontend/src/services/auth.service.ts`）
- `withdraw(reauthToken: string): Promise<void>`: `this.client.delete('/api/auth/me/', reauthHeaders(reauthToken))`（`reauthHeaders` は `passkey.service.ts` のものを使う）
- `clearLocalSession(): void` を切り出す（今の `logout` の後半の localStorage の 3 つの削除と `removeAuthToken`）。`logout` はそれを呼ぶ（振る舞いは変えない）

### F2. 利用者の型（`frontend/src/services/types.ts` の `User`）
- `withdrawal_block?: 'staff' | 'last_admin' | null;  // 退会できない理由（API の判定と同じ・I759）`

### F3. 退会の後のログアウト（`frontend/src/contexts/AuthContext.tsx`）
- `withdraw: (reauthToken: string) => Promise<void>` を `AuthContextType` と値に足す: `await authService.withdraw(reauthToken)` → 自動ログアウトの時計を止める → `authService.clearLocalSession()` → `setUser(null)`（ログアウトの API は呼ばない・調査結果 10。知らせは出さない＝呼ぶ側が出す）
- 時計を止める部分は `handleLogout` と同じなので、小さな関数 `clearLogoutTimers` に切り出して両方で使う

### F4. 退会の欄（`frontend/src/components/settings/WithdrawalCard.tsx`・新しい）
達成すること: 押す前に退会できるかが分かり、確認 → 本人確認 → 退会 → ログインの画面、が 1 つの部品で済む。
- `useAuth()` の `user` が `null`（退会の直後・ログアウトの途中）か、`user.withdrawal_block` が `'staff'` なら何も描かない（`null`）
- 退会の後の順序（計画レビュー W2）: `withdraw`（F3）が `setUser(null)` した後、保護の道筋（`ProtectedRoute`）が先にログインの画面へ移すことがある。どちらが先でも、部品は続けて `navigate(LOGIN_PATH, { replace: true })`（戻り先の状態を付けない）で `/login` に置き直すので、行き先は `/login` で、戻るボタンで設定の画面に戻らない（TC-19）
- `Card` の中:
  - 見出し（`Typography variant="h6" component="h2"`）「退会」
  - 説明（`Typography variant="body2" color="text.secondary"`）「退会すると、アカウントと学習の記録が消え、元に戻せません。」
  - `withdrawal_block === 'last_admin'` のとき: `Alert severity="info"`「ほかに管理者がいないため退会できません。先にメンバー管理でほかの人を管理者にしてください。」（ボタンの上。`aria-describedby` でボタンに結ぶ）
  - ボタン: `Button color="error" variant="outlined" sx={{ minHeight: 44 }}`「退会する」。`last_admin` のとき・処理中は `disabled`
- 確認のダイアログ: `ConfirmActionDialog`（調査結果 11）に `title="退会しますか？"`・`body="アカウントと学習の記録・パスキーが消え、元に戻せません。組織の科目と問題は残ります。"`・`confirmLabel="退会する"`・`color="error"`。確定でダイアログを閉じてから処理を呼ぶ（本人確認のダイアログと重ねない）
- 処理: `usePasskeyReauth()` の `withReauth((token) => withdraw(token))`。成功したら `queryClient.clear()`（前の利用者の値を残さない・React 規約 §5）→ `navigate(LOGIN_PATH, { replace: true })` → `toast.success('退会しました')`。`ReauthCancelledError` は何もしない。ほかの失敗は `toast.error(extractApiErrorMessage(error) ?? '退会できませんでした。もう一度お試しください')` で、画面はそのまま（`utils/apiError.ts`・React 規約 §6。今の部品の書き方に合わせる）
- `PasskeyReauthDialog` を部品の中に置く（`PasskeysCard` と同じ形）
- 冒頭のコメントに I759 と流れを書く

### F5. 設定の画面（`frontend/src/pages/Settings.tsx`）
- `Grid container` の最後（表示の設定・通知の設定の後）に `<Grid item xs={12}><WithdrawalCard /></Grid>` を足す。コメント「退会（I759）。ほかの欄と分けていちばん下」

## 5. 実装手順（ステップ）
1. 印と消す処理と API（B1〜B5）と、テスト（T1）→ TC-01〜TC-11（垂直スライスの裏側。ステップ 2 より先）
2. 確かめ直しの運営の条件（B3）と I757・I758 の既存のテスト → TC-12・TC-13（ステップ 1 と並行してよい）
3. 印の欄・スキーマの作り直し・横断の表（B6・B7）→ TC-14・TC-15（ステップ 1 の後）
4. 画面（F1〜F5）とテスト → TC-16〜TC-22（ステップ 3 の後。作り直した型を使う）
5. 画面の確かめ（手動 No.1〜No.6・Playwright MCP。ステップ 4 の後）

- 実装後にサービスの再起動は要らない（ファイルの削除・サービスの停止・マイグレーションは無い）

## 6. テスト計画
### 自動
- テストのレベル: 消す処理・権限・最後の管理者・同時の退会＝pytest（API の結合のテスト・`backend/accounts/tests/test_I759_withdraw.py`）。画面の流れ（出し分け → 確認 → 本人確認 → 呼び出し → ログインの画面）＝Vitest＋Testing Library（`frontend/src/components/settings/__tests__/WithdrawalCard.test.tsx`）。E2E は足さない（退会すると E2E の共通の人が消える。画面を通す流れは手動の画面の確かめで、ログインできないことは pytest で確かめる）
- 規約 §13 の必ず書くテスト: 未ログイン（401）・権限の足りない人（運営 403）・本人確認なし（403）・業務の断り（最後の管理者 400）・正常（204 と消えた物・残った物の具体の数）。ほかの組織: 退会の API は番号を受け取らないので、ほかの組織の人・物が消えないことを正常の TC で数える（AC8）
- 再発防止: `delete_account` の atomic（TC-11 は今のコードで落ちる）・確かめ直しの運営（TC-12 は今のコードで落ちる）
- 詳細は `docs/tests/open/I759_auto_test.md`
### 手動
- 画面の確かめ（Claude・Playwright MCP）: `e2e_user_a`（組織 A の最後の管理者）で押せない表示、確かめ用に作った一般のメンバーとひとりの利用者で退会の流れ。`docs/tests/open/I759_manual_test.md`

## 7. ロールバック
- PR を戻す（revert）。マイグレーションは無い。退会で消えた利用者は戻らない（意図した動き。開発の DB はイシューの初めの控え `backup_I759_before_*.sql` から戻せる）

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: 2 人の管理者が同時に退会して管理者が 0 人になる | 本人とほかの管理者の行を主キーの順に 1 回でロックしてから数え直す（B2）。TC-08・TC-08b | 回避 |
| R2: 退会と外す・役割の変更が重なって行き詰まる（デッドロック） | どれも主キーの順でロックする（B2・調査結果 7） | 回避 |
| R3: `delete_account` の途中の失敗で refresh の失効だけが残る・利用者だけが消える | 関数の中で atomic（B2）。TC-11 | 回避 |
| R4: 古い印（ログインの時点の `withdrawal_block`）で、押せるのに 400・押せないのに実はできる | API が毎回数え直す（正は API）。画面は 400 の文をそのまま出す。画面の読み込みのたびに `/api/auth/me/` を取り直す今の作り（`AuthContext.initializeAuth`）で直る | 受け入れ（R4: 画面の表示が古いだけで、データは壊れない・断られた文で次にすることが分かる） |
| R5: 組織にほかの人がいない管理者は、解約（#760）ができるまで退会の手段が無い | 後に回す項目に書く（#760 で解約を作るときに、退会の欄の文言を見直す） | 受け入れ（R5: データは失わない。根幹の範囲で、#760 が解約の幹） |
| R6: `withdrawal_block` の列挙でスキーマの作り直しに警告が出る | ステップ 3 で `--fail-on-warn` を通す。出たら計画を直してから直す | 回避 |
| R7: 受け付けの後に管理者になった人の退会で、2 回目のロックが同時の操作と待ち合い、片方が PostgreSQL の行き詰まりの検出で失敗する | 起きるのは 3 つの操作が同時に重なるときだけ。失敗しても 1 つのトランザクションごと戻り、データは壊れない（B2） | 受け入れ（R7: データを失わず、ほかの環境に及ばない。やり直せば通る） |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- 最後の 1 人の管理者は退会できない（API は 400・画面は押せず理由を出す）。文言「ほかに管理者がいないため退会できません。先にメンバー管理でほかの人を管理者にしてください。」
- 置き場所: 設定の画面のいちばん下・ほかと分けた「退会」の欄。説明「退会すると、アカウントと学習の記録が消え、元に戻せません。」・赤い枠線の［退会する］
- 確認のダイアログ「退会しますか？」→ 本人確認（メンバーを外すときと同じ）→ ログインの画面へ移り「退会しました」
- 運営のアカウントは退会できない（画面に出さない）・`delete_account` の atomic・`remove_member` の確かめ直しの運営の条件・ロックしてから数え直す
- 消すもの: アカウント・学習の記録・パスキー。残すもの: 組織の科目・問題
Claude が決めた（技術的な選択と理由。UI はユーザーの委任〔2026-12-13「UI/UX 的にベストなものに」〕の範囲で決めた）:
- 確認のダイアログはメンバー管理の共通の部品 `ConfirmActionDialog` を使う。そのため、設計確認メモの「キャンセル」は部品の「やめる」にそろえ、本文は 1 文「アカウントと学習の記録・パスキーが消え、元に戻せません。組織の科目と問題は残ります。」にする。最初のフォーカスはダイアログそのもの（MUI の既定。確定のボタンに置かないので Enter で誤って退会しない）— アプリの中の確認の形と言葉をそろえるほうが迷わない。メモの「キャンセル（最初のフォーカス）」から変えたので、自律判断の記録にも書く
- API は `DELETE /api/auth/me/`（新しい経路を作らない）— 本人の資源を消す REST の形。番号を受け取らないので、ほかの人を指せない（組織の境界の穴を作らない）
- 運営を断るのは権限クラス `IsWithdrawableAccount`（規約 §10「権限クラスで止める」）、最後の管理者はサービスの 400（ロックの後でしか正しく数えられないため）
- 退会できない理由を `/api/auth/me/` の `withdrawal_block` で返す — 押してから断られるより、先に分かるほうがよい（委任の UI の判断）。判定は `User` の 1 か所（`can_manage_members` と同じ形）
- 最後の管理者の数に、無効の管理者と運営のアカウントは入れない — 無効の人・運営は組織を管理する人として頼れない
- 退会の後は手元の保存だけを消し、ログアウトの API は呼ばない（refresh はもう失効している）。キャッシュは `queryClient.clear()` で全部捨てる（前の利用者の値を残さない）
- 画面の型は手書きの `User`（`services/types.ts`）に足す — 今の印（`can_manage_members` など）と同じ置き場所。`/api/auth/me/` を契約に入れるのはこのイシューの範囲の外
- 退会の欄は新しい部品 `WithdrawalCard`（`Settings.tsx` が 648 行・規約 §4）
- 知らせは今の設定の画面と同じく `react-hot-toast` の `toast` を直接使う（I757 の調査結果 12 と同じ理由）
- 一覧 docs/reviews/backlog/I224.md F9・I223.md B1〜B4（`FILE=-`）: 残す — ハーネスの話で、このイシューの変更と関係しない
- セキュリティ: 入力は受け取らない（本文なし）。認可は本人だけ（番号を受け取らない）・運営は 403・本人確認つき（盗まれた access だけでは退会できない）。トークン・個人の情報をログに出さない（番号だけ）。CSRF: 認証は JWT のヘッダーで、Cookie の認証に頼らない今の作りのまま。依存の追加なし（pip-audit・npm audit の対象の変更なし）。bandit は MEDIUM 以上を直す・npm audit は high/critical を直す（今の基準のまま）
- P3/P5/P8: DB の変更なし（10 は「トランザクション境界・同時更新」だけを 4 の B2 に書いた）・外部 API・非同期なし・新しいインフラなし
- P6: 13 の性能・UX は下の 13 に書く
- P9: 15 に書く
Danger Ops（有無。有りのときは 影響範囲・代替案・ロールバック・実行コマンド を書く。DB・Redis のデータの操作だけなら「無」でよい〔承認なし・I725〕。条件と手順は docs/runbooks/danger-ops.md）:
- 無（手動テストで確かめ用の利用者を開発の DB に作って消すだけ。DB の操作は承認なし・控えはイシューの初めに取った）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| 組織にほかの人がいない管理者が抜ける手段（解約）と、そのときの退会の欄の文言 | #760 | 幹を先に（I708）。解約は #760 が幹 |
| 退会の猶予（30 日）・取り消し・組織の集計を人数と合計だけ残す・メンバー管理の「抜けた人」の欄 | #670 | 幹を先に（I708）。設計書 8・11 節の細部 |
| ひとりの利用者の退会の細部（#673 の範囲） | #673 | 幹を先に（I708） |
| 退会の API の回数の制限（スロットル） | #670 | 幹を先に（I708）。本人確認が前にあり、本人だけを消す操作 |
| 退会の失敗の文を丁寧に分ける（通信の失敗・404 など） | #670 | 幹を先に（I708）。細かい使い勝手 |

## 10. データ整合性設計
- DB の制約の変更なし。トランザクション境界: `withdraw` の atomic の中で、ロック → 数え直し → refresh の失効 → 利用者の削除（CASCADE）。`delete_account` も自分で atomic（入れ子は savepoint）
- 同時更新: 本人とほかの管理者の行を主キーの順に 1 回でロックする（B2）。2 回目の退会（同じ人）は、ロックの後に本人がいないので 404（冪等に近い・何も消えない）

## 13. 性能・UX 設計
- 問い合わせ: `withdrawal_block` は管理者のときだけ `exists()` を 1 回（`/api/auth/me/` とログインの応答の 1 人分）
- 表示: 退会の欄は `useAuth()` の利用者から描くので読み込み中・空の状態は無い（設定の画面全体の読み込みは今のまま）。処理中はボタンを押せない。失敗は知らせ（トースト）でサーバーの文
- 破壊的な操作の確認: 確認のダイアログ（赤の塗りの［退会する］・左に［やめる］）→ 本人確認 の 2 段
- アクセシビリティ: 見出しは `h2`（ほかの欄と同じ）。ダイアログは `aria-labelledby`（共通の部品）。押せないボタンの理由は `aria-describedby` で結ぶ。押す的は 44px。色だけで伝えない（文言で「退会する」と書く）

## 15. プライバシー・コンプライアンス設計
- 削除権: 本人の求めで、アカウント・学習の記録・パスキーを消す（C2）。猶予なしですぐ消す（猶予は #670）
- データ所有権: 組織の科目・問題は組織の物なので残す（作った人の欄は空になる・I757）
- テナント分離: 指すのはログイン中の本人だけ。ほかの組織の物に触れない（AC8・TC-01 で数える）
- 未成年データの越境・目的外利用は無い

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | 2 人の管理者が同時に退会しても管理者が 0 人にならない: ロックの後の数え直しを TC-08（古い物での呼び出し）と TC-08b（本物の `withdraw` の `_lock_withdrawal_rows` を、読み直さない形に差し替える失敗の注入）が確かめている |
| V2 | 1 | 読んで可 | 運営・本人確認なし・未ログインで何も消えない、最後の管理者は 400 で何も消えない: TC-04〜TC-06 が DB を読み直して確かめている |
| V3 | 3 | 読んで可 | 退会でほかの人・ほかの組織の物が消えない、組織の科目・問題が残る、退会した人はどの経路でもログインできない: TC-01・TC-03 が数と経路を確かめている |
| V4 | 2 | 読んで可 | `delete_account` の atomic と確かめ直しの運営の条件の TC（TC-11・TC-12）が、直す前のコードで落ちる（見かけだけでない） |

## 計画変更記録
- 2026-12-13 plan-review: 計画書の記載: [B2 の 1 回のロックで本人とほかの管理者をいつもロック・TC-08b は写しの `weak` を差し替える・F4 に `user` が null のときの扱いが無い・手動 No.4 の失敗の文が無い] → 採った方法: ロックは本人が組織の管理者のときだけ広げる（`_lock_withdrawal_rows`。受け付けの後に管理者になった人は数え直しの前にもう一度ロック・R7）。TC-08b は本物の `withdraw` の `_lock_withdrawal_rows` を読み直さない形に差し替える。F4 に null のときは描かない・退会の後の移動の順序を書いた。手動 No.4 にサーバーの文を書いた — 理由: 計画レビューの Warning 4 件への対応（方式・範囲・受け入れ条件は変えない）。計画レビューのやり直し: 不要（findings への対応の追記だけ）
- 2026-12-14 implement: 計画書の記載: [F4 の失敗の文は `extractApiErrorMessage`・本人確認のダイアログの出し方は書いていない・TC-21 は localStorage を見る] → 採った方法: 失敗の文は本人確認の流れの `apiErrorText`・パスキーの有無は `usePasskeys`・TC-19b を足す・TC-21 は `clearLocalSession` を呼んだかを見る・/simplify で `User.is_org_admin`／`User.is_operator` にまとめる — 理由: 既存の部品と書き方にそろえる・false-green を分ける（方式・範囲・受け入れ条件は変えない）。計画レビューのやり直し: 不要

## レビュー結果
- [20261213_2326 判定: ✅ 完了](../../reviews/closed/I759_plan_review_20261213_2326.md)

## セキュリティレビュー結果

**実施日**: 2026-12-13

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Low | 認証・認可 | 本人確認の印（`issue_reauth_token`）は 5 分の間なら何度でも使える（I619 の今の作り）。パスキーの操作の直後に、同じ印で退会もできる | 印は画面のメモリにだけ置く今の作りのまま（localStorage に置かない）。退会のために印を使い切りにはしない（今の印の設計の変更はこのイシューの範囲の外） |
| Low | OWASP Top 10（XSS → 乗っ取り） | access トークンが localStorage にある（#553 の既知の差）。XSS で access を盗まれても、退会には本人確認（パスワードかパスキー）が要るので、それだけでは消せない | `HasRecentReauth` を DELETE に必ず付ける（B5・TC-06）。トークンの置き場所は #553 |
| Low | マルチテナント | なし（API は番号を受け取らず、指すのはログイン中の本人だけ。最後の管理者の数え方は本人の組織の行だけを見る。`other_org_admins_q` は組織の無い人に足さない） | `get_object` を使わず `request.user` だけを渡す（B5）。TC-01 でほかの組織の物が消えないことを数える |
| Low | 機密情報 | 消える前の利用者の情報がログに残る | ログは番号だけ（`account withdrawn user_id=<pk>`・TC-09）。応答は 204 で本文なし |
| なし | 入力検証 | 本文・クエリを受け取らない | — |
| なし | ファイル操作 | なし | — |
| なし | 外部通信 | なし | — |
| なし | 依存ライブラリ | 追加なし | — |

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | `DELETE /api/auth/me/` | 未認証 | 人を消そうとする | 401・何も消えない | Yes: TC-06 (a) | No | なし | Low |
| 2 | `DELETE /api/auth/me/` | 一般（access だけを盗んだ人） | 本人確認なし・古い印・ほかの人の印で退会させる | 403・何も消えない（印は本人の ID と 5 分の期限で縛る） | Yes: TC-06 (b)(c)(d) | No | 5 分の間の印の使い回し（設計 Low 1） | Low |
| 3 | `DELETE /api/auth/me/` | 管理者 | 最後の管理者が抜けて、組織を管理できない状態にする | 400・何も消えない。無効の管理者・運営は数えない | Yes: TC-04 | Yes: 手動 No.1（押せない表示） | なし | Medium |
| 4 | `DELETE /api/auth/me/` を 2 人の管理者が同時に | 管理者 | 同時に抜けて管理者を 0 人にする | ロックの後の数え直しで後の方が 400 | Yes: TC-08 (1)・TC-08b | No | 実際の並行の実測はしない（逐次の再現で確かめる） | Medium |
| 5 | `DELETE /api/auth/me/` | 運営（`is_staff`・`is_superuser`） | 運営のアカウントを消す・受け付けの後に運営になった人を消す | 403（権限クラス）・ロックの後も `PermissionDenied` | Yes: TC-05・TC-08 (3) | No | なし | Low |
| 6 | `DELETE /api/auth/me/` | 一般 | ほかの人・ほかの組織の人や物を消す（IDOR） | 番号を受け取らない。消えるのは本人と本人を CASCADE で参照する物だけ | Yes: TC-01（ほかの人の物の数）・TC-14（経路の表） | No | なし | Low |
| 7 | 退会の後の古いトークン | 退会した人 | 前の access・refresh でまだ使う | access は 401（利用者が無い）・refresh は失効の表で 401 | Yes: TC-01 | Yes: 手動 No.4（同じ ID でログインできない） | なし | Low |
| 8 | `remove_member`・`change_role` の受け付けの後に相手が運営になる | 管理者 | 運営のアカウントを外す・役割を変える | ロックの後の確かめ直しで 404 | Yes: TC-12 | No | なし | Low |

### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 0件 | 0件 |
| Medium  | 0件 | 2件 |
| Low     | 4件 | 6件 |

### 残余リスク処遇
（retro 段階で決定する）
