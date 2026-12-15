# I776 計画書: クイズで問題の画像を押すと画面ごと落ちる（ImageModal のアイコンの読み込み）

## 基本情報
- **計画書ID**: plan_I776
- **関連イシュー**: #776
- **Draft PR**: #777
- **作成根拠資料**: docs/issues/open/I776.md（起点イシュー・GitHub #776 の本文の写し）
- **実装後評価**: docs/reviews/open/I776_review.md
- **作成日**: 2026-12-15

## 1. 背景/目的
- クイズで問題の画像（と解説の画像）を押すと、拡大の画面が開く前に画面全体が「画面を表示できませんでした。再読み込みしてください。」に切り替わる。問題を解く流れ（幹）が止まるので、押すと拡大の画面が開き、×で閉じてクイズを続けられるようにする
- 目的: 問題・解説の画像の拡大の画面が開いて閉じられる。問題のプレビューの正解の印も落ちない。同じ書き方が戻らないよう自動で止める

### 調査結果
**原因の概要**: 画面の部品のフォルダ（`frontend/package.json` に `"type": "module"`）の設定のせいで、Vite 8 の開発のサーバーが、アイコンを 1 つずつのファイルから読む書き方（`import CloseIcon from '@mui/icons-material/Close'`）のとき、アイコンの部品そのものではなく「部品を包んだ入れ物」を渡している。React はその入れ物を描けずに落ちる。

**詳細**:
1. 起きる流れ: クイズの画面 `frontend/src/pages/QuizSession.tsx:509`（問題の画像）・`:566`（解説の画像）の `ProblemImageList` が押されると `setImageModalOpen` で `ImageModal`（`:626`）が開く。`frontend/src/components/ImageModal.tsx:48` の `<CloseIcon />` を描くときに React が「Element type is invalid: expected a string ... but got: object」を出し、画面の全体のエラーの画面になる。解説の画像も同じ `ImageModal` なので同じく落ちる
2. 読み込みの中身（2026-12-15 に開発のコンテナで確かめた）: `@mui/icons-material` 5.18.0 の `Close.js` は CommonJS で、`exports.__esModule = true`・`exports.default = <部品>`。Vite 8.4.1 の依存の事前変換（`node_modules/.vite/deps/@mui_icons-material_Close.js`）は最後が `export default require_Close();` で、既定の読み込みは `exports` の全体（`{ __esModule, default }`）になる。Vite 8 は事前変換も本番のビルドも Rolldown で動き、CommonJS の読み方を esbuild にそろえた（`node_modules/vite/dist/node/index.d.ts` の `legacy.inconsistentCjsInterop` の説明）。esbuild の読み方では、読み込む側が `"type": "module"` のパッケージのとき `__esModule` の印を見ず、既定の読み込みを `module.exports` にする。このため Vite 8 へ上げた後（I551）から落ちるようになったと見る
3. まとめて読み込む書き方（`import { Close } from '@mui/icons-material'`）は名前つきの読み込みで、`exports.Close` を取るので部品が渡る。frontend/src のほかの部品はこの書き方で、落ちていない
4. 同じ書き方は frontend/src に 2 か所だけ（`rg "@mui/icons-material/" frontend/src`）: `ImageModal.tsx:5`（`Close`）と `ProblemPreview.tsx:21`（`CheckCircle`）。`ProblemPreview` は問題管理（`frontend/src/pages/QuizManagement.tsx:940`）のプレビューで、正解の選択肢に `<Chip icon={<CheckCircleIcon />}>`（`ProblemPreview.tsx:123`）を描くので、正解のある問題のプレビューを開くと落ちる見立て。プレビューの画像も同じ `ImageModal`（`ProblemPreview.tsx:148`）を使う。`App.tsx:3` の `@mui/material/CssBaseline` は ESM のファイルに解決されるので当たらない（画面が出ているので落ちていない）
5. 単体テスト（Vitest・jsdom）では再現しない: Vitest は依存の既定の読み込みで `__esModule` の `default` を取り出す（`deps.interopDefault` の既定）。今の `frontend/src/components/__tests__/ProblemPreview.test.tsx` は正解の印を描いても通っている。元に戻すと落ちる自動テストは、開発のサーバーで動く E2E（`.github/workflows/e2e.yml` は `docker compose up` の開発のサーバーに対して流す）にする
6. E2E のデータ: `backend/accounts/management/commands/seed_e2e.py` の `_seed_quiz_session` が作る問題（E2E Quiz Subject の「E2E テスト用の問題文です。」）には画像が無く、今の E2E は画像を押していない（`e2e/tests/` に画像の言葉が無い）。このため不具合が E2E で見つからなかった
7. 本番のビルドで落ちるか: 上の 2 から同じく落ちる見立て（事前変換とビルドが同じ Rolldown の読み方）。手順 1 で直す前のコードのビルドで確かめて記録する → 2026-12-15 implement で確かめた: 直す前の本番のビルド（`vite preview`）でも問題の画像を押すと画面全体のエラーの画面になり、コンソールは `Minified React error #130`（`Element type is invalid` の短い番号）。開発のサーバーと同じ。問題管理のプレビューも直す前は開くだけで落ちた（4 の見立てどおり）
8. ESLint: `frontend/eslint.config.mjs` に `no-restricted-imports` は無い。ESLint は CI（`.github/workflows/ci.yml:122` の frontend-lint・`npm run lint`）と pre-commit で流れる

## 2. 受け入れ条件
- [ ] AC1: 画像つきの問題でクイズを始め、問題の画像を押すと拡大の画面（拡大画像の入ったダイアログ）が開き、×のボタンで閉じて、選択肢を押して答えられる。画面全体のエラーの画面にならず、ブラウザのエラー（`Element type is invalid`）が出ない
- [ ] AC2: 答えた後の解説の画像でも、同じに開いて×で閉じられる
- [ ] AC3: 問題管理のプレビューで、正解の選択肢に印のアイコンつきの「正解」が出て、プレビューの画像も開いて×で閉じられる。落ちない
- [ ] AC4: AC1〜AC3 の流れが E2E で固定され、アイコンの読み込みを元の書き方に戻すと E2E が落ちる。アイコンを 1 つずつのファイルから読む書き方を ESLint がエラーにする
- [ ] AC5: 本番のビルド（`npm run build` の成果物を `vite preview` で開いたもの）でも、AC1・AC2 の流れが通る

## 3. 影響範囲
- Backend: `backend/accounts/management/commands/seed_e2e.py`（E2E・開発のデータだけ。DEBUG が偽の環境では今のまま止まる）・新しい pytest `backend/accounts/tests/test_I776_seed_e2e_images.py`
- Frontend: `frontend/src/components/ImageModal.tsx`・`frontend/src/components/ProblemPreview.tsx`・`frontend/eslint.config.mjs`
- E2E: 新しい `e2e/tests/image-modal.spec.ts`
- DB: なし（表の変更・マイグレーションなし。E2E の種が開発・E2E の DB に画像 2 枚を足す）
- Config/Infra: なし（依存の追加・更新なし）

## 4. 変更点一覧（具体）

### 修正アプローチ
- アイコンの読み込みを、ほかの部品と同じ「まとめて名前で読む」書き方にそろえる（最小の直し）。Vite の設定（`legacy.inconsistentCjsInterop`）で前の読み方に戻す案は採らない（非推奨の互換の設定で、ほかの依存の読み方まで変わる）
- 同じ書き方が戻らないよう ESLint で止める
- E2E の問題に画像を足し、画像を押して開いて閉じる流れを E2E で固定する

1. **アイコンの読み込みを直す**（AC1〜AC3）
   - `frontend/src/components/ImageModal.tsx:5`: `import CloseIcon from '@mui/icons-material/Close';` → `import { Close as CloseIcon } from '@mui/icons-material';`
   - `frontend/src/components/ProblemPreview.tsx:21`: `import CheckCircleIcon from '@mui/icons-material/CheckCircle';` → `import { CheckCircle as CheckCircleIcon } from '@mui/icons-material';`
2. **同じ書き方を ESLint で止める**（AC4）
   - `frontend/eslint.config.mjs` の `CODE_RULES` に `"no-restricted-imports": ["error", { patterns: [{ group: ["@mui/icons-material/*"], message: "アイコンは import { Close } from '@mui/icons-material' の形で読む（1 つずつのファイルの既定の読み込みは Vite 8 の開発のサーバーで部品にならず画面が落ちる・I776）" }] }]` を足す。`@mui/material/*` は ESM に解決されるので止めない
3. **E2E の問題に画像を足す**（AC4 の前提）
   - `seed_e2e.py` の `_seed_quiz_session` で、E2E Quiz Subject の問題に、問題の画像 1 枚・解説の画像 1 枚を付ける。新しい関数 `_seed_problem_images(problem, organization, subject)` を足す
   - 中身は 240×160 の一色の PNG のバイト列（定数 `E2E_PNG`。依存にある Pillow で作る `_solid_png`・計画変更記録）。`MediaAsset` は `update_or_create(organization=org_a, storage_key='e2e/quiz-subject/problem.png' / 'e2e/quiz-subject/explanation.png', defaults={subject, usage_kind, mime_type: 'image/png', original_filename, file_size_bytes})`、`MediaAssetContent` は `update_or_create(asset=…, defaults={'data': E2E_PNG})`、`ProblemMediaAsset` は `get_or_create(problem=…, asset=…, defaults={organization, usage_kind, position: 1})`。何度流しても増えない
4. **E2E で固定する**（AC1〜AC4）: 新しい `e2e/tests/image-modal.spec.ts`（利用者 A のログイン済みの状態・今の spec と同じ）
   - クイズ: ダッシュボードの「クイズを始める」→ 問題の画像（名前「問題画像 1枚目。クリックで拡大表示」）を押す → ダイアログの中に画像「拡大画像」が見える → ダイアログのボタンを押す → ダイアログが無くなる → 選択肢を押す → 答えの結果 → 解説の画像（「解説画像 1枚目。クリックで拡大表示」）で同じ
   - プレビュー: `/quiz-management` で「E2E テスト用の問題文です。」の行の［プレビュー］→ 「正解」のチップの中に `CheckCircleIcon` → プレビューの問題の画像を押して開いて閉じる
   - どちらも `page.on('pageerror')` で集めたエラーが 0 件で、「画面を表示できませんでした」が出ない
5. **種のテスト**（AC4 の前提・何度流しても増えないこと）: 新しい `backend/accounts/tests/test_I776_seed_e2e_images.py`

## 5. 実装手順（ステップ）
1. 直す前の確かめ（未知リスク先行）: 種（ステップ 2）を先に足して開発の DB に流し、直す前のコードで、開発のサーバーと本番のビルドの両方で問題の画像を押して落ちること、プレビューで落ちることを確かめ、調査結果の 4・7 の見立てを記録する → TC-07・手動 No.5 の手順で
2. 種に画像を足し、種のテストを足す（Red → Green）→ TC-01
3. E2E `image-modal.spec.ts` を足し、直す前のコードで落ちることを確かめる（Red）→ TC-02〜TC-04
4. 2 か所のアイコンの読み込みを直し、E2E が通ることを確かめる（Green）。元の書き方に戻すと落ちることを確かめる → TC-02〜TC-05
5. ESLint の決まりを足し、元の書き方でエラーになることを確かめる → TC-06
- 依存: 2 → 3 → 4。5 は 4 の後（4 の前に足すと元の書き方のままで lint が落ちる）。1 は 2 の種を使うので 2 の種の追加だけ先に行う

## 6. テスト計画
### 自動
- pytest: TC-01（種の画像・何度流しても増えない）。CI の Backend Tests が流す
- E2E（Playwright・開発のサーバー）: TC-02〜TC-04。CI の E2E が流す。再発防止の要。単体テスト（Vitest）は調査結果の 5 のとおり再現しないので作らない
- 失敗の注入: TC-05（アイコンの読み込みを元に戻すと E2E が落ちる）・TC-06（ESLint）。実装の中で 1 回確かめて記録する
- テストのレベルの選び方: 落ちるのは開発のサーバーの依存の変換の中なので、本物の開発のサーバーで動く E2E だけが再現できる。種の何度流しても増えないことは DB だけで決まるので pytest
- 認可・テナントの境界: 変更なし（画像の配信の API・クイズの API はそのまま）。種の画像は組織 A のもので、組織 A の利用者が見る
### 手動
- 手動テスト文書 `docs/tests/open/I776_manual_test.md`（全部 Claude・Playwright MCP）: 開発のサーバーで問題・解説の画像・プレビュー（No.1〜No.3）、本番のビルド（No.4）、直す前の再現（No.5・手順 1）

## 7. ロールバック
- PR を revert する。データの変更は E2E の種が足す画像 2 枚だけで、そのままでも害は無い（消すときは `storage_key` が `e2e/quiz-subject/` で始まる `MediaAsset` を問題の紐づけごと消す）

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: 種に画像を足すと、同じ問題を使うほかの E2E（`quiz-session.spec.ts` など）の見え方が変わって落ちる | ほかの spec は選択肢・答えの結果・色だけを見ていて画像を押さない。CI の E2E 全体で確かめる | 回避 |
| R2: E2E は開発のサーバーで流すので、本番のビルドだけで起きる違いは E2E で見えない | 手動 No.4 で本番のビルドを確かめる。ESLint で同じ書き方そのものを止める | 回避 |
| R3: 開発の DB と E2E の DB が同じなので、種の画像が開発のデータに残る | 名前で分かる `storage_key`（`e2e/quiz-subject/…`）にし、何度流しても増えない（TC-01）。E2E の組織 A のデータだけで、ほかの組織に足さない | 回避 |

## 9. 確定事項と自律判断
イシューに明記されている（本文）:
- 2 か所のアイコンの読み込みを `import { X as XIcon } from '@mui/icons-material'` の形にそろえる・解説の画像が同じ ImageModal で開くことを確かめる・元に戻すと落ちる種類のテスト（E2E など）を計画で選ぶ・ESLint で止めるかは計画で決める・本番のビルドでも確かめる・#751 にコメントして 6 を外す・確かめ用のデータは開発の DB に作る
Claude が決めた（技術的な選択と理由）:
- 原因の特定（調査結果の 2）: 事前変換の成果物を読んで確かめた。Vite の互換の設定で戻す案は採らない（非推奨・影響が広い）— 仮定で決めた（技術）
- テストは E2E（調査結果の 5）。種は今の E2E Quiz Subject の問題に足す（新しい科目を足すと、利用者 A の「すべて」で科目を選ぶダイアログが出て `quiz-session.spec.ts` の `startQuizFromDashboard` の前提が崩れるため）— 仮定で決めた（技術）
- E2E は新しいファイル `image-modal.spec.ts`（クイズとプレビューの両方を 1 か所にまとめる）— 仮定で決めた（技術）
- ESLint で止める（`no-restricted-imports` の `patterns`・error）。理由: 普通の書き方（MUI の公式の例にもある書き方）で気づかずに戻しうるうえ、E2E は画面を通った箇所しか見ないため — 仮定で決めた（技術）
- 種のテスト（TC-01）を作る。理由: 開発と E2E の DB は同じで流すたびに種が流れるので、増え続けても気づきにくい — 仮定で決めた（技術）
- UI の配置・文言・操作の流れは変えない（拡大の画面の見た目・閉じるボタンはそのまま）。要件・UI の価値判断に当たる仮定は無い
- #751 へのコメント（6 を外す）は close の段階で行う（GitHub への書き込みの時点・`docs/runbooks/workflow.md`）
- 一覧 docs/reviews/backlog/I223.md B1〜B4・I224.md F9（`FILE=-`）: 残す — どれもハーネスの項目で、このイシューの変更点と関係しない
- 要件適合性: 受け入れ条件の範囲を超えた仕様の追加は無い（AC3 のプレビューの画像はイシューの AC の「ProblemPreview が落ちない」と同じ原因・同じ直しの範囲）。テナントの範囲・状態の遷移の変更は無い
- セキュリティ: 入力・認証・認可・機密データの扱いの変更なし。種は今のまま DEBUG が偽の環境では止まる（`seed_e2e.py` の `handle`）。画像の中身は固定の 240×160 の一色の PNG（計画変更記録）で、利用者の入力は入らない。依存の追加・更新なし（npm audit・pip-audit の対象の変化なし）。基準: bandit は MEDIUM 以上を直す・LOW は `# nosec`、npm audit は high/critical を直す。XSS: 画像は今の `MediaImage`（API の URL）で出し、HTML として埋め込まない
- P3/P5/P8 影響なし（DB の表の変更・外部 API・非同期処理・新しいインフラなし）
- P6: 画面の見た目・読み込み中・空・エラーの表示は変えない（落ちていたのを直すだけ）。性能の懸念なし
- P9 影響なし（個人情報・未成年のデータを扱わない。種の画像は組織 A の E2E のデータだけ）
- 設計品質: 2 行の読み込みの直しと種の関数の追加だけで、アンチパターンを足さない。定数（PNG のバイト列・`storage_key`）は種のファイルの先頭に名前を付けて置く
Danger Ops（有無）:
- 無（DB の操作は E2E の種で画像 2 枚を足すだけ・承認なし・I725）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| 拡大の画面の閉じるボタンに読み上げの名前（aria-label）が無い | #770 | 幹を先に（I708）。イシューの「含まない」（拡大の画面の見た目・操作の改善）に当たる |

## 計画変更記録
- 2026-12-15 implement: 計画書の記載: [中身は 1×1 の PNG のバイト列（base64 の固定の文字列）・画像の行と中身は get_or_create] → 採った方法: 240×160 の一色の PNG を依存にある Pillow（`backend/requirements.txt`・既存のテストの `png_bytes` と同じ書き方）で作る `_solid_png` にし、画像の行（MediaAsset）と中身（MediaAssetContent）は update_or_create にする（紐づけの ProblemMediaAsset は get_or_create のまま） — 理由: 1×1 では拡大の画面が画像の実寸（1px）で開き、右上の閉じるボタンが隠れて押せず E2E が時間切れになった（画面で確かめた）。実際の利用者の画像の大きさでは起きない。update_or_create は、開発と E2E の同じ DB に前に流した古い 1×1 の中身を置き換えるため（何度流しても増えないことは TC-01 が確かめる）。計画レビューのやり直し: 不要（種の画像の中身の細部だけで、方式・範囲・受け入れ条件は変わらない）

## レビュー結果
- [20261215_1619 判定: ✅ 完了](../../reviews/closed/I776_plan_review_20261215_1619.md)
