# I760 計画書: 組織の管理者が組織を解約する（根幹）

## 基本情報
- **計画書ID**: plan_I760
- **関連イシュー**: #760
- **Draft PR**: #772
- **作成根拠資料**: docs/issues/open/I760.md（GitHub #760 の本文の写し）
- **実装後評価**: docs/reviews/open/I760_review.md
- **作成日**: 2026-12-15

## 1. 背景/目的
- シンプルパターンを画面で通したところ、組織の管理者が組織を解約する手段が無かった（`docs/proposals/simple_pattern_check_20261212.md` の観点 13）
- 目的: 組織の管理者が設定の画面（`/settings`）から組織を解約し、組織とその中のすべて（メンバー全員のアカウント・パスキー・科目・問題・画像・学習の記録・登録用リンク）を消せるようにする。根幹だけ（猶予・取り消し・削除予定の画面・知らせは #673・#691）
- あわせて、I759 からの引き継ぎ（#760 のコメント）: 退会の欄の「ほかに管理者がいない」ときの理由の文を、解約ができる組織とできない組織で分ける（R5・F3）。退会のロックの順番（F1）をそろえる

### 調査結果
**原因の概要**: 組織を消す API・画面の操作・消す処理がまだ無い。組織を指す外部キーはすべて `on_delete=CASCADE` なので、組織の行を消せば中身は一緒に消える（開発の DB の全部の組織で、消さずに集めるだけの確かめをして、止まるものが無いことを確かめた）。

**詳細**:
1. API: `OrganizationSettingsView`（`backend/accounts/views.py:560`・経路 `/api/organization/`・`backend/accounts/urls.py:48`）は `APIView` で GET・PUT だけ。権限は `IsAuthenticated`・`IsOrgSettingsManager`（`backend/accounts/permissions.py:45`。`User.can_manage_members`＝管理者で、組織が `Organization.objects.invitable()`〔有効・公式でない・共有の personal でない〕）。`/api/organization/` は OpenAPI の契約の中（`backend/core/openapi.py:35`）なので、DELETE を足したら `backend/openapi.yaml`・`frontend/src/types/api/schema.d.ts` を作り直す
2. 組織を指す外部キー（`Organization._meta.related_objects` を開発の DB で読んだ）: `User.organization`・`Subject.organization`・`Problem.organization`・`MediaAsset.organization`・`ProblemMediaAsset.organization`。どれも `CASCADE`。利用者・科目・問題の先（パスキー・登録用リンク・クイズの回と回答・間隔反復・分析・学ぶ科目の割り当て・選択肢・分野・画像の中身）も `CASCADE`。`ProblemMediaAsset.asset` は `RESTRICT`（`backend/problems/models.py:422`）だが、紐づけも画像も同じ組織の削除で一緒に消えるので止まらない
3. スパイク（2026-12-15・開発の DB・消さない）: 全部の組織 17 件で `django.db.models.deletion.Collector(using='default').collect([org])` を流し、`ProtectedError`・`RestrictedError` は 0 件（例: `e2e-org-a` は User 6・Subject 4・Problem 1・Choice 2・MediaAsset 7・QuizSession 7 を集めた）。組織の外を指す `PROTECT` は `Organization.category`（組織の側から指すだけなので消すのを止めない）だけ
4. 運営のアカウント: 組織に属する運営（`is_staff`・`is_superuser`）がいる組織が開発の DB に 2 つある（`e2e-org-a`〔pk 2〕・`e2e-org-staff`〔pk 28〕）。組織を消すと運営のアカウントも消える
5. ログイン中の状態: 退会と同じく、refresh は `registration_links.revoke_sessions`（`backend/accounts/registration_links.py:68`）で失効の表に入れる（失効の表の行は利用者を消しても残る）。access は利用者を引き直すので、利用者が無ければ 401
6. 本人確認: `HasRecentReauth`（`backend/accounts/permissions.py:8`・ヘッダー `X-Reauth-Token`）。画面は `usePasskeyReauth`・`PasskeyReauthDialog`（退会の欄 `WithdrawalCard` と同じ）
7. 退会の欄（`frontend/src/components/settings/WithdrawalCard.tsx`）の流れ（確認 → 本人確認 → 呼び出し → キャッシュを捨てる → `/login` へ置き換え → 知らせ）は、解約でもそのまま同じ。部品に 2 つ同じ処理を書かないよう、フックに切り出す
8. 退会の理由の文: `account_deletion.LAST_ADMIN`（`backend/accounts/account_deletion.py:18`）と `WithdrawalCard.tsx:21` の `LAST_ADMIN_REASON`。テスト `backend/accounts/tests/test_I759_withdraw.py:34`・`frontend/src/components/settings/__tests__/WithdrawalCard.test.tsx:37` も同じ文を持つ（ほかの場所・E2E には無い）。解約ができる組織かは `User.can_manage_members` と同じ条件（画面には `/api/auth/me/` の `can_manage_members` が既にある）
9. 退会のロック（F1・`account_deletion.py:55`）: 受け付けの後に管理者になった人の 2 回目のロックは、本人の行を持ったままほかの管理者の行を取るので主キーの順にならない
10. 同時の作成: メンバーの追加・問題の作成が解約と同時に走ると、Django の外部キーは PostgreSQL で `DEFERRABLE INITIALLY DEFERRED` なので、後から確定した方が外部キーの違反で失敗し、どちらかのトランザクションごと戻る（半端なデータは残らない）
11. キャッシュ: 科目の一覧のキャッシュ `subjects_org_<組織 id>_…`（`backend/core/subject_service.py:72`）は期限まで残るが、組織の id は使い回されず（AutoField）、その組織の人もいなくなるので読まれない。利用者ごとのキャッシュも同じ
12. 設定の画面（`frontend/src/pages/Settings.tsx:354`）: 「組織の情報」の欄は `user?.can_manage_members` のときだけ出る。解約の欄は、元に戻せない操作として、いちばん下の「退会」の欄のすぐ上に置く（欄の中で `can_manage_members` を見て出し分ける・計画変更記録 2026-12-15 close の後）
13. 画面のテストの形: `WithdrawalCard.test.tsx`（`useAuth` の差し替え・`MemoryRouter`・`queryClient.clear` の見張り）・`AuthContext.withdraw.test.tsx`・`Settings.test.tsx`（欄の部品を差し替えて置き場所だけを見る）

## 2. 受け入れ条件
- [ ] AC1: 組織の管理者が設定の画面の［組織を解約する］→ 確認のダイアログ「本当に組織を解約しますか？」の［解約する］→ 本人確認 を通すと、ログインの画面に移って「組織を解約しました」と出る。その組織の人（解約した本人もほかのメンバーも）は、同じ ID とパスワード・前の access・前の refresh のどれでも入れない
- [ ] AC2: 解約した組織の、組織・メンバー全員のアカウントとパスキー・科目・問題・選択肢・画像と画像の中身・問題と画像の紐づけ・クイズの回と回答・間隔反復・学ぶ科目の割り当て・登録用リンクは DB に残らない。ほかの組織（「公式」の組織を含む）の物は 1 つも減らない
- [ ] AC3: 「公式」の組織・共有の personal 組織の管理者と、組織の一般のメンバーは解約できない（画面に解約の欄が出ず、API は 403）。何も消えない
- [ ] AC4: 運営のアカウントが属する組織は解約できない（API は 400 で断り、何も消えない）
- [ ] AC5: 本人確認の無い・古い呼び出しと、未ログインの呼び出しは断られ（403・401）、何も消えない
- [ ] AC6: 2 人の管理者が同時に解約しても、後の方は 404 で、エラーで壊れたデータは残らない。受け付けの後に管理者でなくなった人の解約も 404 で、何も消えない
- [ ] AC7: ほかに管理者がいない管理者の退会の欄の理由の文が、解約ができる組織では「ほかに管理者がいないため退会できません。ほかの人を管理者にするか、組織を解約してください。」、公式の組織・共有の personal 組織では「ほかに管理者がいないため退会できません。」になる（画面と API の 400 の文が同じ）

## 3. 影響範囲
- Backend: `accounts`（`views.py` の `OrganizationSettingsView`・`account_deletion.py`・`registration_links.py`〔refresh の失効をまとめて行う関数〕）・`backend/openapi.yaml`（作り直し）・`core/tests/test_I446_cross_api_tenant_isolation.py`（経路の表）
- Frontend: 設定の画面（`pages/Settings.tsx`・新しい `components/settings/OrganizationDeletionCard.tsx`・`components/settings/WithdrawalCard.tsx`）・新しい `hooks/useSessionEndingAction.ts`・`contexts/AuthContext.tsx`（解約の後のログアウト）・`services/organization.service.ts`（解約の API）・`types/api/schema.d.ts`（作り直し）
- DB: なし（マイグレーションなし。行を消すのは管理者の操作のときだけ）
- Config/Infra: なし（依存の追加なし）

## 4. 変更点一覧（具体）

### 修正アプローチ
- API は今の `/api/organization/` に `DELETE` を足す（組織の情報の資源をそのまま消す REST の形。組織は `request.user` から決め、番号を受け取らないので、ほかの組織を指せない）。権限は組織の情報の編集と同じ `IsOrgSettingsManager` に、退会と同じ `HasRecentReauth` を足す
- 消す処理はサービス `account_deletion.delete_organization` に置く。組織の行 → 組織の全員の行（主キーの順）の順にロックし、確かめ直してから、全員の refresh を失効の表に入れ、組織の行を消す（CASCADE で中身が消える）。運営のアカウントがいれば 400
- 画面は退会の欄と同じ流れ。共通の流れをフック `useSessionEndingAction` に切り出し、退会の欄と解約の欄の両方が使う
- 退会の理由の文は、本人が解約できる組織の管理者か（`can_manage_members`）で 2 つに分ける。退会のロックは 1 回で取る形にして F1 をなくす

### B1. 消す処理（`backend/accounts/account_deletion.py`）
達成すること: (1) 組織とその中のすべてを 1 つのトランザクションで消す (2) 同時の解約・退会・外す操作と行き詰まらない (3) 受け付けの後に変わった状態（管理者でなくなった・組織が消えた）で消さない。
```python
ORG_HAS_OPERATOR = '運営のアカウントが所属しているため、この組織は解約できません'


def delete_organization(*, actor: User) -> None:
    """組織の管理者（actor）が自分の組織を解約する（I760）。組織とその中のすべてを消す

    組織の行 → 組織の全員の行（主キーの順）の順にロックしてから確かめ直す。退会・外す・役割の変更は
    利用者の行だけを主キーの順にロックするので、順番がそろい、行き詰まらない。2 人の管理者が同時に解約すると、
    後の方はロックを待った後に組織が無いので 404。受け付けの後に管理者でなくなった actor も 404
    """
    with transaction.atomic():
        organization = (Organization.objects.select_for_update()
                        .filter(pk=actor.organization_id).first())
        if organization is None:
            raise Http404
        members = list(User.objects.select_for_update()
                       .filter(organization=organization).order_by('pk'))
        actor_now = next((u for u in members if u.pk == actor.pk), None)
        if actor_now is None or not actor_now.is_active or not actor_now.can_manage_members:
            raise Http404
        if any(u.is_operator for u in members):
            raise ValidationError(ORG_HAS_OPERATOR)
        revoke_sessions_of(users=members)
        organization.delete()
    logger.info('organization deleted organization_id=%s deleted_by=%s members=%s',
                organization.pk, actor.pk, len(members))
```
- `actor.organization_id` が `None` の人は権限（B4）で先に 403 になる。`filter(pk=None)` は何も当たらないので、ここに来ても 404
- `organization.pk` は `delete()` の後に `None` になるので、ログは消す前の値を変数に取っておいて書く（実装の細部）
- ログは番号と人数だけ（規約 §11。組織名・メールアドレスを出さない）
- `ValidationError`・`PermissionDenied` は `rest_framework.exceptions` のもの（`core.exceptions.custom_exception_handler` が `{"error": {...}}` の形にする）

### B2. refresh の失効をまとめて行う（`backend/accounts/registration_links.py`）
```python
def revoke_sessions_of(*, users) -> int:
    """その利用者たちの期限内の refresh トークンをすべて失効の表に入れる（1 回の問い合わせで集める・I760）"""
    tokens = (OutstandingToken.objects
              .filter(user__in=users, expires_at__gt=timezone.now(), blacklistedtoken__isnull=True))
    created = BlacklistedToken.objects.bulk_create(
        [BlacklistedToken(token=token) for token in tokens], ignore_conflicts=True)
    return len(created)


def revoke_sessions(*, user: User) -> int:
    """その利用者の期限内の refresh トークンをすべて失効の表に入れる（simplejwt の公式の表）"""
    return revoke_sessions_of(users=[user])
```
- 今の呼び出し（`revoke_sessions(user=…)`）は変えない。人数ぶんの問い合わせにしない（規約 §8）

### B3. 退会の理由の文とロック（`backend/accounts/account_deletion.py`）
```python
# 本人が解約できる組織の管理者（can_manage_members）のとき。できない組織（公式・共有の personal）では案内を出さない（I760）
LAST_ADMIN = 'ほかに管理者がいないため退会できません。ほかの人を管理者にするか、組織を解約してください'
LAST_ADMIN_NO_DELETION = 'ほかに管理者がいないため退会できません'


def _lock_withdrawal_rows(*, user: User) -> list[User]:
    """本人の行と、本人が組織に属していれば同じ組織のほかの管理者の行を、主キーの順に 1 回でロックして読み直す

    受け付けの時点の役割で範囲を変えない（受け付けの後に管理者になった人を、2 回目のロックなしで数え直せる・I759 F1）
    """
    condition = models.Q(pk=user.pk)
    if user.organization_id is not None:
        condition |= user.other_org_admins_q()
    return list(User.objects.select_for_update().filter(condition).order_by('pk'))
```
- `withdraw` から 2 回目のロック（`if me.is_org_admin and not user.is_org_admin: locked = _lock_withdrawal_rows(user=me)`）を消す。最後の管理者の断りは `raise ValidationError(LAST_ADMIN if me.can_manage_members else LAST_ADMIN_NO_DELETION)`
- ロックが広がるのは、組織の一般のメンバー・ひとりの利用者の退会で、同じ組織の管理者の行（数人）も一緒にロックするところだけ（I759 の計画レビュー W4 では広げなかった）。広げる代わりに、1 回のロックで主キーの順がいつもそろい、F1 の行き詰まりが無くなる（R3）
- モジュールの docstring に「組織の解約（I760）」を足す

### B4. API（`backend/accounts/views.py` の `OrganizationSettingsView`）
```python
def get_permissions(self):
    """解約（DELETE）だけ、直前の本人確認を求める（I760）。参照・編集は今のまま"""
    if self.request.method == 'DELETE':
        return [permissions.IsAuthenticated(), IsOrgSettingsManager(), HasRecentReauth()]
    return [permissions.IsAuthenticated(), IsOrgSettingsManager()]

@extend_schema(request=None, responses={204: None})
def delete(self, request):
    """組織の解約（I760）。指すのはログイン中の人の組織だけ。処理は account_deletion.delete_organization"""
    account_deletion.delete_organization(actor=request.user)
    return Response(status=status.HTTP_204_NO_CONTENT)
```
- `permission_classes` の行は `get_permissions` に置き換える（規約 §6。メソッドごとの権限を `get_permissions` の中に全部書く）。docstring に「解約（DELETE・I760）」を足す

| 経路 | メソッド | 権限（`get_permissions` の結果） | 応答 |
|---|---|---|---|
| `/api/organization/` | DELETE | `IsAuthenticated`・`IsOrgSettingsManager`・`HasRecentReauth` | 204（本文なし） |
| `/api/organization/` | GET・PUT | `IsAuthenticated`・`IsOrgSettingsManager`（今のまま） | 200（`OrganizationSettingsSerializer`・今のまま） |

エラーの応答（形は `{"error": {"main_message", "sub_message", "details"}}`）:
| 場合 | 状態 | `sub_message` |
|---|---|---|
| 未ログイン | 401 | （simplejwt の既定の文） |
| 一般のメンバー・公式の組織と共有の personal 組織の管理者・組織の無い人 | 403 | `この操作を実行する権限がありません` |
| 本人確認の印が無い・古い・ほかの人の印 | 403 | `この操作を実行する権限がありません` |
| 組織に運営のアカウントが属している | 400 | `運営のアカウントが所属しているため、この組織は解約できません` |
| ロックの後に組織が無い・actor がいない・無効・管理者でない | 404 | （DRF の既定の文） |

### B5. 退会の理由の文の変更に合わせた既存のテスト（`backend/accounts/tests/test_I759_withdraw.py`）
- `LAST_ADMIN` を新しい文にし、`LAST_ADMIN_NO_DELETION` を足す。TC-04 の `op_admin`（公式の組織）は `LAST_ADMIN_NO_DELETION`、`admin_b`・TC-04c の `admin_a` は `LAST_ADMIN` を期待する（テストの意図は変えない）
- TC-08b の差し替え（`_lock_withdrawal_rows`）はそのまま使える

### B6. 横断のテストの表（`backend/core/tests/test_I446_cross_api_tenant_isolation.py`）
- `OUT_OF_SCOPE` に `"DELETE api/organization/": "呼んだ人の組織だけを解約する。番号を受け取らない（境界は accounts/tests/test_I760_delete_organization.py）"` を足す

### B7. スキーマの作り直し
- `docs/runbooks/common-commands.md` の手順で `backend/openapi.yaml`・`frontend/src/types/api/schema.d.ts` を作り直す（手で直さない。`--fail-on-warn` で警告が出たら、直す前に計画を直す）

### F1. API を呼ぶ関数（`frontend/src/services/organization.service.ts`）
- `async delete(reauthToken: string): Promise<void>`: `await apiClient.delete(URL, reauthHeaders(reauthToken))`（`reauthHeaders` は `passkey.service.ts` のもの）。コメント「組織の解約（I760）。成功しても手元の保存は呼ぶ側（AuthContext）が消す」

### F2. 解約の後のログアウト（`frontend/src/contexts/AuthContext.tsx`）
- `deleteOrganization: (reauthToken: string) => Promise<void>` を `AuthContextType` と値に足す: `await organizationService.delete(reauthToken)` → 退会と同じ後始末
- 後始末（時計を止める → `authService.clearLocalSession()` → `setUser(null)`）を小さな関数 `endDeletedSession` に切り出し、`withdraw` と `deleteOrganization` の両方で使う（ログアウトの API は呼ばない。refresh はもう失効している）

### F3. 終わる操作の流れのフック（`frontend/src/hooks/useSessionEndingAction.ts`・新しい）
達成すること: 退会と解約の「確認 → 本人確認 → 呼び出し → キャッシュを捨てる → ログインの画面 → 知らせ」を 1 か所に書く。
```ts
type Options = { run: (reauthToken: string) => Promise<void>; successMessage: string; failedMessage: string };

export function useSessionEndingAction({ run, successMessage, failedMessage }: Options) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const reauth = usePasskeyReauth();
  const [confirming, setConfirming] = useState(false);
  const [running, setRunning] = useState(false);

  const confirm = async () => {
    setConfirming(false);  // 本人確認のダイアログと重ねない
    setRunning(true);
    try {
      await reauth.withReauth(run);
      queryClient.clear();  // 前の利用者の値を残さない（React 規約 §5）
      navigate(LOGIN_PATH, { replace: true });
      toast.success(successMessage);
    } catch (error) {
      if (!(error instanceof ReauthCancelledError)) toast.error(apiErrorText(error, failedMessage));
      setRunning(false);
    }
  };
  return { confirming, running, reauth, open: () => setConfirming(true), cancel: () => setConfirming(false), confirm };
}
```
- `WithdrawalCard` の今の処理（`handleWithdraw` と状態）をこのフックに置き換える（振る舞いは変えない。`WithdrawalCard.test.tsx` の TC はそのまま通る）

### F4. 解約の欄（`frontend/src/components/settings/OrganizationDeletionCard.tsx`・新しい）
- `useAuth()` の `user` が `null` か、`user.can_manage_members` が偽なら何も描かない（`null`。設定の画面の条件と二重にして、ほかの場所に置いても出ないようにする）
- `Card` の中:
  - 見出し（`Typography variant="h6" component="h2"`）「組織の解約」
  - 説明（`Typography variant="body2" color="text.secondary"`）「解約すると、組織と、メンバー全員のアカウント・科目・問題・画像・学習の記録が消え、元に戻せません。」
  - ボタン: `Button color="error" variant="outlined" sx={{ minHeight: 44 }}`「組織を解約する」。処理中は `disabled`
- 確認のダイアログ: `ConfirmActionDialog` に `title="本当に組織を解約しますか？"`・`body="組織と、メンバー全員のアカウント・パスキー・科目・問題・画像・学習の記録が消え、元に戻せません。"`・`confirmLabel="解約する"`・`color="error"`
- 処理: `useSessionEndingAction({ run: deleteOrganization, successMessage: '組織を解約しました', failedMessage: '解約できませんでした。もう一度お試しください' })`
- `PasskeyReauthDialog` を部品の中に置く（`hasPasskeys` は `usePasskeys(user.id)`。退会の欄と同じ）
- 冒頭のコメントに I760 と流れを書く

### F5. 退会の欄の理由の文（`frontend/src/components/settings/WithdrawalCard.tsx`）
- `LAST_ADMIN_REASON` を 2 つにする: `user.can_manage_members` が真なら「ほかに管理者がいないため退会できません。ほかの人を管理者にするか、組織を解約してください。」、偽なら「ほかに管理者がいないため退会できません。」
- 処理は F3 のフックに置き換える

### F6. 設定の画面（`frontend/src/pages/Settings.tsx`）
- 「退会」の `Grid item` の直前に `{user?.can_manage_members && <Grid item xs={12}><OrganizationDeletionCard /></Grid>}` を足す（組織を管理できない人には空の行を作らない）。コメント「組織の解約（I760）。元に戻せない操作として、いちばん下の退会のすぐ上」。欄（`OrganizationDeletionCard`）と退会の欄（`WithdrawalCard`）の `Card` は枠を赤（`variant="outlined"`・`borderColor: 'error.main'`。共通の値 `components/settings/dangerCard.ts` の `dangerCardProps`）にする（計画変更記録 2026-12-15 close の後・2 回目）

## 5. 実装手順（ステップ）
1. 消す処理・失効・API（B1・B2・B4）と、テスト（`test_I760_delete_organization.py`）→ TC-01〜TC-08（垂直スライスの裏側。ステップ 3 より先）
2. 退会の理由の文とロック（B3・B5）→ TC-09・TC-10（ステップ 1 と並行してよい）
3. 横断の表・スキーマの作り直し（B6・B7）→ TC-11・TC-12（ステップ 1 の後）
4. 画面（F1〜F6）とテスト → TC-13〜TC-18（ステップ 2・3 の後。作り直した型と新しい文を使う）
5. 画面の確かめ（手動 No.1〜No.7・Playwright MCP。ステップ 4 の後）

- 実装後にサービスの再起動は要らない（ファイルの削除・サービスの停止・マイグレーションは無い）

## 6. テスト計画
### 自動
- テストのレベル: 消す処理・権限・同時の解約・退会の理由の文＝pytest（API の結合のテスト・`backend/accounts/tests/test_I760_delete_organization.py`・`test_I759_withdraw.py` の直し）。画面の流れ（確認 → 本人確認 → 呼び出し → ログインの画面）と理由の文の出し分け＝Vitest＋Testing Library。E2E は足さない（解約すると E2E の共通の組織が消える。画面を通す流れは手動の画面の確かめで、ログインできないことは pytest で確かめる）
- 規約 §13 の必ず書くテスト: 未ログイン（401）・権限の足りない人（一般のメンバー・公式・共有の組織の管理者 403）・本人確認なし（403）・業務の断り（運営のいる組織 400）・正常（204 と消えた物・残った物の具体の数）。ほかの組織: API は番号を受け取らないので、ほかの組織の物が 1 つも減らないことを正常の TC で数える（AC2）
- 詳細は `docs/tests/open/I760_auto_test.md`
### 手動
- 画面の確かめ（Claude・Playwright MCP）: 確かめ用に作った組織（管理者・メンバー・科目・問題）で解約の流れ、`e2e_user_a`（組織 A の最後の管理者）で退会の欄の文、幅 375px。`docs/tests/open/I760_manual_test.md`

## 7. ロールバック
- PR を戻す（revert）。マイグレーションは無い。解約で消えた組織は戻らない（意図した動き。開発の DB はイシューの初めの控え `backup_I760_before_20261215_123813.sql` から戻せる）

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: ほかの組織の物まで消える | 組織は `request.user` から決め、番号を受け取らない（B4）。消すのは組織の行の CASCADE だけ。TC-01 でほかの組織・公式の組織の物の数が減らないことを数える | 回避 |
| R2: 2 人の管理者の同時の解約・解約と退会・外す操作が重なって行き詰まる | 組織の行 → 利用者の行（主キーの順）の順にロックする。退会・外す・役割の変更は利用者の行だけを主キーの順に取る（B1・B3）。後の解約は 404（TC-06） | 回避 |
| R3: 退会のロックを 1 回にして、一般のメンバーの退会が同じ組織の管理者の行も待つ | ロックするのは同じ組織の管理者の行（数人）だけで、待つのは同時の操作があるときだけ。代わりに F1 の行き詰まりが無くなる（B3） | 受け入れ（R3: 待ちが少し長くなるだけで、データは壊れず、ほかの環境に及ばない） |
| R4: 途中の失敗で、refresh の失効だけが残る・組織の一部だけが消える | 失効と削除を 1 つの `transaction.atomic` で行う（B1）。TC-07 | 回避 |
| R5: 解約と同時にメンバーの追加・問題の作成が走る | 外部キーは確定の時に確かめられ、後の方がトランザクションごと失敗する（調査結果 10）。半端なデータは残らない | 受け入れ（R5: 片方が 500 で失敗するだけで、データは壊れない。やり直せば分かる） |
| R6: 運営のアカウントが組織と一緒に消える | 運営のいる組織は 400 で断る（B1・TC-05） | 回避 |
| R7: 運営のいる組織の管理者には［組織を解約する］が出て、押すと 400 で断られる。その組織の最後の管理者の退会の欄も「組織を解約してください」と案内するが、案内どおりには解約できない（計画レビュー W1） | 断りの文で理由が分かる。運営が組織に属するのは開発と E2E の組織だけ（調査結果 4） | 受け入れ（R7: 画面の表示だけで、データは壊れない） |
| R8: 本人確認の印は 5 分の間なら何度でも使える。パスキーの操作の直後に同じ印で解約できる | 印は画面のメモリにだけ置く今の作りのまま（I759 の設計セキュリティレビューの Low と同じ） | 受け入れ（R8: 印は本人の ID と期限で縛られ、access だけを盗んでも解約できない） |
| R9: `DELETE` の `extend_schema` でスキーマの作り直しに警告が出る | ステップ 3 で `--fail-on-warn` を通す。出たら計画を直してから直す | 回避 |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- 確かめ方: 確認のダイアログ（題「本当に組織を解約しますか？」・消えるものを並べる）→ パスキーでの本人確認（`HasRecentReauth`）→ 解約。組織名の打ち込みはしない
- 解約できるのは、その組織の管理者なら誰でも（ほかの管理者の同意は待たない）。権限は `IsOrgSettingsManager`（公式の組織・共有の personal 組織は入らない）
- 置き場所と文言: 設定の画面のいちばん下、「退会」の欄のすぐ上に別の欄「組織の解約」（`OrganizationDeletionCard.tsx`・欄の枠を赤〔error〕にして危ない操作と分かるようにする）。説明「解約すると、組織と、メンバー全員のアカウント・科目・問題・画像・学習の記録が消え、元に戻せません。」・赤の枠の［組織を解約する］・解約の後はキャッシュを捨ててログインの画面へ（戻り先を残さない）、知らせ「組織を解約しました」
- 退会の理由の文: 解約できる組織「ほかに管理者がいないため退会できません。ほかの人を管理者にするか、組織を解約してください。」・公式の組織と共有の personal 組織「ほかに管理者がいないため退会できません。」
- 運営のアカウントが属する組織は断る・I759 の F1 のロックの順番を見直す
- 消すもの: 組織・全員のアカウントとパスキー・科目・問題・画像・学習の記録・登録用リンク（C2）

Claude が決めた（技術的な選択と理由。UI はユーザーの委任〔2026-12-15「UI/UX 的に最適なものにして」〕の範囲で決めた）:
- 確認のダイアログの本文は「組織と、メンバー全員のアカウント・パスキー・科目・問題・画像・学習の記録が消え、元に戻せません。」、確定のボタンは「解約する」（赤の塗り）、左に共通の部品の［やめる］ — 欄の説明と同じ並びにパスキーを足して、消えるものを全部並べる（メモの「消えるものを並べる」）。部品は退会と同じ `ConfirmActionDialog`（アプリの中の確認の形をそろえる）
- 失敗の知らせは「解約できませんでした。もう一度お試しください」（サーバーの文があればそれ）— 退会の欄の `WITHDRAW_FAILED` と同じ形
- API は `DELETE /api/organization/`（新しい経路を作らない）— 組織の情報の資源をそのまま消す REST の形。番号を受け取らないので、ほかの組織を指せない
- 消す処理は `account_deletion.py` に置く（利用者を消す処理と同じ場所。`revoke_sessions` を使い回す。イシューの「services.py など」の「など」の範囲）
- ロックの順番は「組織の行 → 利用者の行（主キーの順）」。退会・外す・役割の変更は組織の行を取らないので、順番の食い違いが起きない
- 運営のいる組織は 400（業務の断り）。権限クラスにしない — 組織の全員の行をロックした後でしか正しく確かめられないため
- 退会のロックは本人の組織の管理者の行も 1 回で取る形にする（B3・R3）— 2 回目のロックをやめるのがいちばん単純に F1 を無くせる。比べた案: 2 回目のロックの前にやり直しを求める 400 を返す（利用者に意味の分からない失敗が出る）・組織の行をロックの順番に入れる（ひとりの利用者全員の退会が公式の組織の行で一列になる）
- 退会の理由の文の出し分けは、今ある `can_manage_members`（API）と `/api/auth/me/` の `can_manage_members`（画面）で決める（新しい印を足さない）
- 共通の流れは新しいフック `useSessionEndingAction` に切り出す（同じ 20 行を 2 つの部品に書かない。React 規約 §4 の「処理はフックへ」）
- refresh の失効は人数ぶんの問い合わせにせず、`revoke_sessions_of` で 1 回で集める（規約 §8）
- キャッシュ（科目の一覧の組織のキー）は消さない — 組織の id は使い回されず、読む人もいない（調査結果 11）
- 一覧 docs/reviews/backlog/I224.md F9・I223.md B1〜B4（`FILE=-`）: 残す — ハーネスの話で、このイシューの変更と関係しない。実装対象のファイルに当たる行は無い
- セキュリティ: 入力は受け取らない（本文なし）。認可は組織の管理者だけ（`IsOrgSettingsManager`・最小の権限）・本人確認つき（盗まれた access だけでは解約できない）・番号を受け取らないので IDOR が起きない。ログに組織名・個人の情報を出さない（番号と人数だけ）。CSRF: 認証は JWT のヘッダーで、Cookie の認証に頼らない今の作りのまま。XSS: 文は固定の文字で、利用者の入力を埋め込まない。依存の追加なし（pip-audit・npm audit の対象の変更なし）。bandit は MEDIUM 以上を直す・npm audit は high/critical を直す（今の基準のまま）
- 要件の範囲: 受け入れ条件の外の仕様は足さない（猶予・取り消し・知らせ・削除の前の件数の表示は後に回す）
- P3/P5/P8: DB の変更なし（10 は「トランザクション境界・同時更新」だけを書く）・外部 API・非同期なし・新しいインフラなし
- P6: 13 に書く
- P9: 15 に書く
- push の上流: `git push -u` の上流の設定は `.git/config` のロック（`config.lock` が残っている）で書けなかった。push はブランチ名を書いて行う（ユーザーに返事を待っている `.git/config.lock` には触らない）

Danger Ops（有無。有りのときは 影響範囲・代替案・ロールバック・実行コマンド を書く。DB・Redis のデータの操作だけなら「無」でよい〔承認なし・I725〕。条件と手順は docs/runbooks/danger-ops.md）:
- 無（手動テストで確かめ用の組織を開発の DB に作って解約で消すだけ。DB の操作は承認なし・控えはイシューの初めに取った）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| 解約の猶予・取り消し・削除予定の画面・メンバーへの知らせ | #673 | 幹を先に（I708）。イシューの「含まない」 |
| 解約の前に消えるものの件数（メンバー数・科目数）をダイアログに出す | #673 | 幹を先に（I708）。細かい使い勝手 |
| 運営のいる組織で［組織を解約する］を出さない（今は押すと 400）・その組織の最後の管理者の退会の欄で解約を案内しない | #673 | 幹を先に（I708）。開発・E2E の組織だけの表示の細部（R7） |
| 解約の API の回数の制限（スロットル） | #673 | 幹を先に（I708）。本人確認が前にあり、自分の組織だけを消す操作 |
| 解約の失敗の文を丁寧に分ける（通信の失敗・404 など） | #673 | 幹を先に（I708）。細かい使い勝手 |

## 10. データ整合性設計
- DB の制約の変更なし。トランザクション境界: `delete_organization` の atomic の中で、組織の行のロック → 全員の行のロック → 確かめ直し → 全員の refresh の失効 → 組織の削除（CASCADE）
- 同時更新: 組織の行 → 利用者の行（主キーの順）の順にロックする（B1）。2 回目の解約（同じ組織）は、ロックの後に組織が無いので 404（冪等に近い・何も消えない）。同時の作成は外部キーで後の方が失敗する（R5）

## 13. 性能・UX 設計
- 問い合わせ: 解約の問い合わせは、ロック 2 回・失効 2 回（集めて入れる）・CASCADE の削除（表ごと）。組織の大きさに比べて人数ぶんの問い合わせを作らない。画面の表示に問い合わせは増えない（`can_manage_members` は既にある）
- 表示: 解約の欄は `useAuth()` の利用者から描くので読み込み中・空の状態は無い。処理中はボタンを押せない。失敗は知らせ（トースト）でサーバーの文
- 破壊的な操作の確認: 確認のダイアログ（赤の塗りの［解約する］・左に［やめる］・最初のフォーカスはダイアログそのもの〔Enter で誤って解約しない〕）→ 本人確認 の 2 段
- アクセシビリティ: 見出しは `h2`（ほかの欄と同じ）。ダイアログは `aria-labelledby`（共通の部品）。押す的は 44px。色だけで伝えない（文言で「組織を解約する」と書く）

## 15. プライバシー・コンプライアンス設計
- 削除権: 組織（データの持ち主＝組織の管理者）の求めで、組織とその中の個人の情報・学習の記録をすぐ消す（C2）。猶予なし（猶予は #673）
- テナント分離: 指すのはログイン中の人の組織だけ。ほかの組織の物に触れない（AC2・TC-01 で数える）
- 未成年データの越境・目的外利用は無い。消した組織の人の情報をログに残さない（番号と人数だけ・TC-08）

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 3 | 読んで可 | 解約でほかの組織・公式の組織の物が 1 つも減らず、解約した組織の物（AC2 の一覧）が全部消え、その組織の人はどの経路でもログインできない: TC-01 が表ごとの数と 3 つの経路を確かめている |
| V2 | 1 | 読んで可 | 権限の足りない人・本人確認なし・未ログイン・運営のいる組織で何も消えない: TC-02〜TC-05 が DB を読み直して組織と全員が残ることを確かめている |
| V3 | 1 | 読んで可 | 同時の解約・受け付けの後に管理者でなくなった人で消さない: TC-06 が古い物での呼び出しで 404 と残りを確かめている。TC-06 (2) は、確かめ直しが読み直した行でなく呼ぶ前の物を見る形だと組織 B が消えて落ちる |
| V4 | 2 | 読んで可 | 失効と削除の atomic（TC-07）・退会の理由の文の出し分け（TC-09・TC-17）が、直す前のコードで落ちる（見かけだけでない） |

## 計画変更記録

- 2026-12-15 close の後・2 回目（ユーザーの依頼）: 計画書の記載: [赤い枠は解約の欄だけ] → 採った方法: 退会の欄（WithdrawalCard）の枠も赤にし、2 つの欄の枠の書き方を共通の値（`components/settings/dangerCard.ts` の `dangerCardProps`）にまとめる — 理由: 「退会も元に戻せない操作なので見た目をそろえるのが一般的」と報告し、ユーザーが「UI/UX的に揃えたほうがいいなら揃えて」「はい、1周延長して退会の欄も赤くして」と決めた。敵対的レビューは通算 2 周を使い切っているので、ユーザーの承認で 1 周だけ延長する（--round-limit 3）。受け入れ条件・方式・範囲は変えないので計画レビューはやり直さない

- 2026-12-15 close の後（ユーザーの依頼）: 計画書の記載: [解約の欄は「組織の情報」のすぐ下] → 採った方法: 解約の欄を設定の画面のいちばん下（「退会」の欄のすぐ上）に移し、欄の枠を赤にする — 理由: マージ前の BP の確認で「元に戻せない操作は画面の下にまとめて置くのが一般的・退会の欄の『組織を解約してください』の案内と解約の欄が離れている」と報告し、ユーザーが「いちばん下に移して枠も赤くして」と決めた（UI の判断はユーザー）。受け入れ条件・方式・範囲は変えないので計画レビューはやり直さない。TC-18 の置き場所の期待（「組織の情報」の下 → 「通知設定」より下・「退会」のすぐ前）と手動 No.1・No.5 の期待を直す
<!-- 形は docs/runbooks/plan-writing-rules.md「計画変更記録の形」 -->
- 2026-12-15 plan-review: 計画書の記載: [R7 は解約のボタンの表示だけ・TC-01 のログインの期待は「200 でない」] → 採った方法: R7 と後に回す項目の行に、運営のいる組織の最後の管理者の退会の案内の文を足した。TC-01 のログインの期待を 400 と本文の文にし、解約の前に同じ呼び出しが 200 であることを確かめる — 理由: 計画レビューの Warning 2 件への対応（方式・範囲・受け入れ条件は変えない）。計画レビューのやり直し: 不要（findings への対応の追記だけ）

## レビュー結果
- [20261215_1246 判定: ✅ 完了](../../reviews/closed/I760_plan_review_20261215_1246.md)

## セキュリティレビュー結果

**実施日**: 2026-12-15

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Low | 認証・認可 | 本人確認の印（`issue_reauth_token`）は 5 分の間なら何度でも使える（I619 の今の作り）。パスキーの操作・退会の確認の直後に、同じ印で解約もできる | 印は画面のメモリにだけ置く今の作りのまま（localStorage に置かない）。印の使い切りは範囲の外（R8） |
| Low | 認証・認可 | 運営（`is_staff`）で `role="admin"` の人が招待できる組織に属すると `IsOrgSettingsManager` を通る | サービスが組織の全員の行をロックした後に運営がいれば 400 で断る（B1・TC-05）。権限クラスの判定に頼らない |
| Low | OWASP Top 10（XSS → 乗っ取り） | access トークンが localStorage にある（#553 の既知の差）。XSS で access を盗まれても、解約には本人確認（パスワードかパスキー）が要る | `HasRecentReauth` を DELETE に必ず付ける（B4・TC-03）。`get_permissions` で DELETE の権限を 3 つとも書く（規約 §6） |
| Low | マルチテナント | CASCADE がほかの組織の行に及ぶ（ほかの組織の人の、この組織の科目のクイズの回・学ぶ科目の割り当て、ほかの組織の問題からこの組織の画像への紐づけ）。今の作りでは組織の境界の確かめでそうした行は作られず、開発の DB でも 0 件（調査結果 3）。ほかの組織の問題からの画像の紐づけがあれば `RESTRICT` で 500 になり、トランザクションごと戻る | 組織は `request.user` から決め、番号を受け取らない。TC-01 でほかの組織・公式の組織の表ごとの数が減らないことを数える。`RestrictedError` を握りつぶさない（500 で全部戻る＝消えすぎない側に倒れる） |
| Low | 機密情報 | 消える前の組織名・利用者の情報がログに残る | ログは番号と人数だけ（`organization deleted organization_id=<pk> deleted_by=<pk> members=<数>`・TC-08）。応答は 204 で本文なし |
| なし | 入力検証 | 本文・クエリを受け取らない | — |
| なし | ファイル操作 | なし（画像は DB の中・I587。消すのは行の CASCADE だけ） | — |
| なし | 外部通信 | なし | — |
| なし | 依存ライブラリ | 追加なし | — |

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | `DELETE /api/organization/` | 未認証 | 組織を消そうとする | 401・何も消えない | Yes: TC-03 (a) | No | なし | Low |
| 2 | `DELETE /api/organization/` | 一般（組織の一般のメンバー） | 自分の組織を消す（権限の昇格） | 403・何も消えない | Yes: TC-02 (a) | Yes: 手動 No.6（欄が出ない。公式の組織のメンバーで確かめる） | なし | Medium |
| 3 | `DELETE /api/organization/` | 管理者（公式の組織・共有の personal 組織） | ひとりの利用者全員の入る組織・共有の組織を消す | 403・何も消えない（`can_manage_members` が偽） | Yes: TC-02 (b)(c) | No | なし | High |
| 4 | `DELETE /api/organization/` | 一般（access だけを盗んだ人） | 本人確認なし・古い印・ほかの人の印で解約させる | 403・何も消えない（印は本人の ID と 5 分の期限で縛る） | Yes: TC-03 (b)(c)(d) | No | 5 分の間の印の使い回し（設計 Low 1） | Medium |
| 5 | `DELETE /api/organization/` | 管理者 | ほかの組織を消す（IDOR） | 番号を受け取らない。消えるのは呼んだ人の組織の CASCADE だけ | Yes: TC-01（ほかの組織・公式の組織の数）・TC-11（経路の表） | No | なし | Low |
| 6 | `DELETE /api/organization/` | 管理者（運営が属する組織） | 運営のアカウントを組織と一緒に消す | 400・何も消えない | Yes: TC-05 | No | ボタンは出る（R7） | Low |
| 7 | `DELETE /api/organization/` を 2 人の管理者が同時に・受け付けの後に管理者でなくなった人 | 管理者 | 二重の削除で壊れたデータを残す・権限を外された後に消す | 組織の行のロックの後に確かめ直して 404 | Yes: TC-06 | No | 実際の並行の実測はしない（逐次の再現で確かめる） | Medium |
| 8 | 解約の後の古いトークン | 解約した組織の人 | 前の access・refresh・ID とパスワードでまだ使う | access は 401（利用者が無い）・refresh は失効の表で 401・ログインは 400 | Yes: TC-01 | Yes: 手動 No.4 | なし | Low |
| 9 | 解約の途中の失敗 | 管理者 | 失効だけ・一部だけが消えた半端な状態を作る | 1 つの atomic で戻る | Yes: TC-07 | No | なし | Low |

### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 0件 | 1件 |
| Medium  | 0件 | 3件 |
| Low     | 5件 | 5件 |

（シナリオの High・Medium は、守るべき条件が設計と TC で保証されているシナリオの影響の大きさの評価で、未対処のリスクではない）

### 残余リスク処遇
（retro・2026-12-15）Blocker・High・Medium は 0 件。Low 5 件は計画の 8 の表のとおり受け入れ（R7 の画面の表示・RESTRICT の 500 で全部戻る形などで、データが壊れたり消えすぎたりはしない）。残りの細部は #673 に同梱した。レビューの F1（登録の完了と解約の行き詰まり）は fix-loop で直した
