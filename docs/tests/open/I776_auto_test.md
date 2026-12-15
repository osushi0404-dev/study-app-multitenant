# I776 自動テスト: クイズで問題の画像を押すと画面ごと落ちる（ImageModal のアイコンの読み込み）

実行コマンド（例）: `docker compose exec -T backend python -m pytest accounts/tests/test_I776_seed_e2e_images.py` / `docker compose run --rm e2e npx playwright test tests/image-modal.spec.ts` / `docker compose exec -T frontend npm run lint`

結果:
- backend: 実装前のため未実行
- frontend・E2E: 実装前のため未実行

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
