# I776 自動テスト: クイズで問題の画像を押すと画面ごと落ちる（ImageModal のアイコンの読み込み）

実行コマンド（例）: `docker compose exec -T backend python -m pytest accounts/tests/test_I776_seed_e2e_images.py` / `docker compose run --rm e2e npx playwright test tests/image-modal.spec.ts` / `docker compose exec -T frontend npm run lint`

結果（implement・2026-12-15）:
- backend: Red の時点で TC-01 が落ちた（`assert [] == ['explanation', 'problem']`・種に画像が無い）。Green の後、`test_I776_seed_e2e_images.py` 1 passed。`test_I737_official_org_followups.py`・`test_I665_official_org.py`・`test_I636_member_access.py`（seed_e2e を流すほかのテスト）と合わせて 30 passed。ruff 指摘なし
- E2E: Red の時点で TC-02〜TC-04 の 2 件とも落ちた（どちらも画面全体のエラーの画面「画面を表示できませんでした。再読み込みしてください。」）。直した後、`tests/image-modal.spec.ts` 2 passed（e2e コンテナ・`--retries=0`）
- frontend: `npm run typecheck` 成功・`npm run lint`（`--max-warnings 0`）成功。`vite build` 成功（本番のビルドの確かめで流した）

下準備: TC-02〜TC-05 は E2E の種（`seed_e2e --scenario tenant_isolation` → `--scenario quiz_session`）の後、利用者 A（`e2e_user_a`・組織 A の管理者）のログイン済みの状態（今の `e2e/global-setup.ts`）で流す。エラーは `page.on('pageerror', e => errors.push(e.message))` で集める。

## 種（`backend/accounts/tests/test_I776_seed_e2e_images.py`・新しい）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-01 | `settings.DEBUG = True` で `call_command("seed_e2e", "--scenario", "quiz_session", "--password", TEST_PASSWORD)` を 2 回流す | 組織 A の「E2E Quiz Subject」の問題「E2E テスト用の問題文です。」に、`is_deleted=False` の `ProblemMediaAsset` が `usage_kind="problem"` で 1 件・`"explanation"` で 1 件（どちらも `position=1`）。それぞれの `MediaAsset` の `organization` が組織 A・`subject` が E2E Quiz Subject・`mime_type="image/png"`、`content.data` が PNG の印（`b"\x89PNG\r\n\x1a\n"`）で始まる。1 回目の後と 2 回目の後で、組織 A の `MediaAsset`・`MediaAssetContent`・`ProblemMediaAsset` の件数が同じ。直す前（種に画像が無い）は件数 0 で落ちる |

## E2E（`e2e/tests/image-modal.spec.ts`・新しい）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-02 | `/dashboard` の［クイズを始める］（`start-quiz-button`）→ 選択肢が出る → 名前「問題画像 1枚目。クリックで拡大表示」のボタンを押す | `role="dialog"` が 1 つ出て、その中に名前「拡大画像」の画像が見える。ダイアログの中のボタンを押すとダイアログが 0 件になり、選択肢（`choice-option`）が見えたまま。続けて 1 つ目の選択肢を押すと `answer-result` が見える。`errors` が 0 件・「画面を表示できませんでした」が 0 件 |
| TC-03 | TC-02 の続き（答えた後）で、名前「解説画像 1枚目。クリックで拡大表示」のボタンを押す | ダイアログが開き「拡大画像」が見え、ダイアログの中のボタンで閉じる（ダイアログ 0 件・`answer-result` が見えたまま）。`errors` が 0 件 |
| TC-04 | `/quiz-management` を開き、「E2E テスト用の問題文です。」の行の［プレビュー］を押す | プレビューのダイアログに「正解」のチップがあり、その中に `[data-testid="CheckCircleIcon"]` が 1 つ。プレビューの名前「問題画像 1枚目。クリックで拡大表示」のボタンを押すと「拡大画像」が見え、拡大のダイアログの閉じるボタンで「拡大画像」が 0 件になる（プレビューのダイアログは残る）。`errors` が 0 件 |

## 失敗の注入（implement で 1 回確かめて記録する）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-05 | 直した後に、`ImageModal.tsx` の読み込みだけを `import CloseIcon from '@mui/icons-material/Close';` に戻して TC-02〜TC-04 を流す / `ProblemPreview.tsx` だけを `import CheckCircleIcon from '@mui/icons-material/CheckCircle';` に戻して TC-04 を流す | どちらも落ちる（`errors` に `Element type is invalid` を含む文が入る、またはダイアログ・アイコンが見つからない）。元に戻した直しで通る。結果を下の実行記録に書く |
| TC-06 | 直した後に `frontend/src/components/ImageModal.tsx` の写し（`frontend/src/components/__i776_lint_probe.tsx`。確かめた後に消す）に `import CloseIcon from '@mui/icons-material/Close';` を書き、`npx eslint` でその写しを見る。直した `ImageModal.tsx`・`ProblemPreview.tsx` も同じく見る | 写し: 終了コードが 0 でない・`no-restricted-imports` の指摘。直したファイル: 終了コード 0。`npm run lint` の全体も終了コード 0 |

## 手順 1 の確かめ（直す前・implement）
| TC | 内容 | 期待値 |
|---|---|---|
| TC-07 | 種を流した後、直す前のコードの開発のサーバーで手動 No.1 の操作、プレビューで手動 No.3 の操作をする。本番のビルドは手動 No.5 | どれも画面全体のエラーの画面になり、コンソールに `Element type is invalid` が出る（見立てどおり）。違ったときは計画の調査結果を直してから進む |

## 決定論ゲート（自動実走）
<!-- この計画の確かめは pytest・E2E（CI が PR ごとに流す）と、implement で 1 回確かめる失敗の注入（TC-05・TC-06）だけで、1 回流すゲートは置かない -->

## 実行記録（implement・2026-12-15）
- TC-05: `ImageModal.tsx` だけを元の書き方に戻すと TC-02〜TC-04 の 2 件とも落ちた（2 failed）。`ProblemPreview.tsx` だけを戻すと TC-04 が落ちた（1 failed・1 passed）。両方を直した形に戻して 2 passed
- TC-06: 写し `src/components/__i776_lint_probe.tsx` に元の書き方を書いて `npx eslint` → 終了コード 1・`'@mui/icons-material/Close' import is restricted from being used by a pattern.`（`no-restricted-imports`）。写しは消した（`ls` が終了コード 2）。直した 2 ファイルは終了コード 0、`npm run lint` 全体も終了コード 0
- TC-07: 直す前のコードで、開発のサーバーの問題の画像・問題管理のプレビュー、本番のビルド（`vite preview`）の問題の画像のどれも画面全体のエラーの画面になった。開発のサーバーのコンソールは `Element type is invalid: expected a string ... but got: object.`、本番のビルドは `Minified React error #130`（同じエラーの短い番号）。見立てどおり（計画書の調査結果の 4・7）
- 種の画像の大きさ: 最初の 1×1 の PNG では、拡大の画面が画像の実寸（1px）で開き、閉じるボタンが隠れて E2E が時間切れになった（画面で確かめた）。240×160 に変え、前に流した古い中身を置き換えるよう画像の行と中身を `update_or_create` にした（計画変更記録）

## 実行記録（test-gate）
- 2026-12-15 17:04 `bash scripts/claude/gate-check.sh I776` exit 0（GATE_CHECK: OK。手元のユーザーのメモ `docs/proposals/simple_pattern_check_20261212.md` を一時的にスクラッチパッドへ移して流し、すぐ戻した）。決定論ゲートの宣言なし・test-gate に回された重いテストなし。pytest・E2E（`image-modal.spec.ts` を含む）は CI（7d008ac0）が全部成功（review-gate で確認）
