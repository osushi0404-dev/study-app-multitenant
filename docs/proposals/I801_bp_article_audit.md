# I801 記事「Rethinking Claude Code best practices」とハーネスの照合

- 出典: 「Rethinking Claude Code best practices」（claude.dev Blog・2026-12-16 公開）https://claude.dev/blog/rethinking-claude-code-best-practices/
- 読んだ日: 2026-12-18（web-fetch のサブエージェントで全文を読んだ要約による。記事の本文は写さない）
- 照らし合わせた先: `docs/runbooks/harness-audit.md` の表の場所と、利用者の設定（`~/.claude/settings.json`）。設定は読むだけで変えていない
- 起点: I801（#801）

## 記事の要約（10 の領域）

記事の中心は「Claude Code の良い使い方は、指示の書き方から環境の作り方に移った。人が見ていない間の安全と確認を、モデル・設定やフック・実行環境のどれかに任せる」こと。

1. **CLAUDE.md**: コードを読めば分かること・手順・昔の失敗の直し・強い言い方（IMPORTANT・think hard）を消し、コードから分からないことだけを理由と一緒に残す。必ず守らせたいことは禁止ルール・フック・CI にする。新しいモデルのたびに `/doctor prompt-audit` で見直す
2. **自動モードの承認**: 自動モードを使い、広い許可（具体的な許可は審査を通らない）を消す。`autoMode` の設定では `$defaults` を残す。任意で `classifyAllShell`。本番の変更は自分で見る
3. **取り消せない操作の禁止ルール**: 「一度まちがえたら戻せるか」で決める。`git reset --hard`・`git checkout --`・`git clean` など、`gh pr merge`、`.env`、無視されたファイルの秘密、ホームの鍵（利用者の設定に置く）
4. **サンドボックス**: 有効にし、外に逃がさない・使えないときは失敗させる・サンドボックスの中のコマンドを自動で許可しない・環境変数の鍵を禁止する。テストを動かすものを除外の一覧に入れない
5. **クラウドのセッション**: 手元の秘密が無い新しい写しで動く。手元の設定は効かない
6. **確認**: 受け入れテストを外側から先に書き、実装の間は変えられないようにする。verify の手順。プロンプトでなくフック（Stop フック・終了コード 2）で確かめる。フックと確かめのスクリプトを編集禁止で守る
7. **CI・CODEOWNERS・ブランチ保護**: CI を条件で飛ばさない。合否を決めるファイルを全部 CODEOWNERS に。PR 必須・CI のジョブを名前で必須・code owner の承認・会話の解決・最新のブランチ・管理者にも適用・古い承認の取り消し・bypass の一覧から自分を外す
8. **レビュー**: 書いた本人でない新しいレビュー役。REVIEW.md（ファイルと行の根拠・細かい指摘は 5 件まで）。「1 回で十分」。リスクで人のレビューの数を変える。見つける・直す・決めるを分ける。繰り返す指摘を数週間ごとにテスト・lint・基準に変える
9. **複数のセッションの分担**: 親が仕事を分け、同時に 3 つまで・ファイルを重ねない。分けた先には禁止ルール・フックが効かない。終わりの意味・やってはいけないこと・止めて報告を指示に書く
10. **その他**: 料金の上限を先に決める。CI は攻撃面として扱う。大きな仕事を任せ、まだ止まる所を探して次に任せる

## 照合の表

判定: 合っている／違う／当てはまらない／手で確かめる。根拠の `ファイル:行` は 2026-12-18 の版（`~/` は利用者の設定）。

| No | 領域 | 記事の勧め（要約） | このリポジトリ | 判定 | 根拠 | 扱いの案 |
|---|---|---|---|---|---|---|
| 1-1 | 1 | コードの説明・フォルダの木を書かない | 概要は 1 行で、残りは手順書への参照だけ。「短く保つ」と書いてある | 合っている | `CLAUDE.md:4`・`CLAUDE.md:9` | — |
| 1-2 | 1 | IMPORTANT・think hard のような強い言い方をしない | CLAUDE.md に IMPORTANT・MUST・NEVER・think hard は無い（`grep -nE "IMPORTANT\|MUST\|NEVER\|think hard" CLAUDE.md` が 0 件） | 合っている | `CLAUDE.md:41` | 見出しの「破ったら中断」の言い方は 1-4 で扱う |
| 1-3 | 1 | 手順はスキルに置き、CLAUDE.md に書かない | 段階の順番を 1 行で書き、手順はスキルと `workflow.md` にある | 合っている | `CLAUDE.md:7`・`docs/runbooks/workflow.md:19` | — |
| 1-4 | 1 | 残す決まりに理由を添え、どこで当てはまらないかを分かるようにする | 絶対ルール 1・3・5 に理由が無い。見出しは「破ったら中断」の強い言い方 | 違う | `CLAUDE.md:42`・`CLAUDE.md:44`・`CLAUDE.md:46` | #641 に同梱（スキルと一緒に指示の言い方を見直す）。変える案: 各ルールに 1 行の理由を足し、見出しを普通の言い方にする。絶対ルールを変えるかどうかは #641 でユーザーに聞く |
| 1-5 | 1 | 新しいモデルのたびに `/doctor prompt-audit` で指示を見直す | モデルを変えたときは部品の見直しを起票する決まりはあるが、`/doctor prompt-audit` は使っていない | 違う | `docs/runbooks/harness-audit.md:5` | #641 に同梱（見直しの最初に `/doctor prompt-audit` を流し、提案を材料にする） |
| 1-6 | 1 | 必ず守らせたいことは禁止ルール・フック・CI にする | 絶対ルール 3（直 push 禁止）は deny とブランチ保護、絶対ルール 4（危険操作）は見張りのフックで止める | 合っている | `.claude/settings.json:117`・`docs/runbooks/danger-ops.md:23`・`docs/runbooks/branch-protection-setup.md:19` | — |
| 1-7 | 1 | 大きな仕事を任せて走らせ、止まる所を減らす（記事の 10 と同じ考え） | 絶対ルール 1 と段階の流れ（イシュー → 計画 → 計画レビュー → 実装 → レビュー → テスト → 振り返り → クローズ）を、変更の大きさによらずすべてのイシューに当てる | 違う | `CLAUDE.md:7`・`CLAUDE.md:42` | #798 に同梱。変える案: 文書だけ・記録だけの小さな変更では計画レビューと段階の一部を省ける形にする（I773 の効き目の測定の後）。絶対ルールを変えるかどうかは #798 でユーザーに聞く |
| 1-8 | 1 | 止めて報告する場面を決め、それ以外は任せる | 絶対ルール 2 で、ユーザーに聞く場面を 3 つの条件に絞っている | 合っている | `CLAUDE.md:43`・`docs/runbooks/workflow.md:39` | — |
| 1-9 | 1 | （記事に対応する勧めなし） | 絶対ルール 5（記録を残す） | 当てはまらない | `CLAUDE.md:46` | 記事は記録の残し方を扱っていない。I773 で記録の重さは見直し済み |
| 2-1 | 2 | 自動モードを使う | 利用者の設定に `autoMode` の設定があり、作業は自動モードで動いている | 合っている | `~/.claude/settings.json:9` | — |
| 2-2 | 2 | 広い許可（`Bash(git push *)` など）を消す。具体的な許可は自動モードの審査を通らない | `Bash(rm *)`・`Bash(git push *)`・`Bash(gh issue *)`・`Bash(psql *)` などの広い許可がある。危ない形は見張りと deny が補う | 違う | `.claude/settings.json:14`・`.claude/settings.json:43`・`.claude/settings.json:53`・`.claude/settings.json:75` | #805（起票）で直すかを決める |
| 2-3 | 2 | `autoMode` の一覧で `$defaults` を残す | `soft_deny` に `$defaults` が残っている | 合っている | `~/.claude/settings.json:37` | — |
| 2-4 | 2 | （任意）`autoMode.classifyAllShell` ですべてのシェルを審査に回す | 設定が無い | 違う | `~/.claude/settings.json:9` | #805（起票）で決める |
| 2-5 | 2 | 本番の基盤の変更は自分で見る | 本番の環境がまだ無い | 当てはまらない | `docs/runbooks/plan-writing-rules.md:58` | 本番の環境を作るイシュー（未起票）で扱う |
| 3-1 | 3 | 取り消せない git の操作（`reset --hard`・`checkout --`・`clean`・`restore`）を止める | 見張りのフックが危険操作として止め、承認制にしている（deny の文字列の一致より読み方が細かい）。`stash drop` は 3-7 | 合っている | `docs/runbooks/danger-ops.md:23`・`docs/runbooks/danger-ops.md:71` | — |
| 3-2 | 3 | `gh pr merge` を止める | deny には無いが、許可の一覧に無く、ブランチ保護で bot はマージできない。形は違う（deny でなく GitHub の層）が、マージを止める目的は満たす | 合っている | `docs/runbooks/branch-protection-setup.md:18` | — |
| 3-3 | 3 | `.env` を最上位だけでなくどの階層でも禁止する | `Read(**/.env)` などで、どの階層でも禁止している | 合っている | `.claude/settings.json:125` | — |
| 3-4 | 3 | 無視されたファイルの秘密を `git ls-files --others --ignored --exclude-standard --directory` で探して禁止する | 最上位の DB の控え（`backup_*.sql`）・`e2e/.auth/`（ログインの状態）・`backend/logs/` に読み取りの禁止が無い | 違う | `.claude/settings.json:125` | #805（起票）で直す |
| 3-5 | 3 | ホームの鍵（`~/.ssh`・`~/.aws`）の Read の禁止を利用者の設定に置く | 利用者の設定に Read の禁止が無い。サンドボックスの資格情報の隠しは Bash にしか効かない | 違う | `~/.claude/settings.json:9` | #805（起票）で直す |
| 3-6 | 3 | プロジェクトの設定が読まれるよう、リポジトリの最上位で起動する | ワークツリーごとに最上位で起動し、各ワークツリーに `.claude/settings.json` がある | 合っている | `docs/runbooks/worktree.md:3`・`.claude/settings.json:1` | — |
| 3-7 | 3 | `git stash drop` を止める | 危険操作の一覧に `stash drop` が無い（`git stash` の取り消せない形を挙げていない） | 違う | `docs/runbooks/danger-ops.md:23` | #805 に同梱（retro でコメント） |
| 4-1 | 4 | サンドボックスを有効にし、外に逃がさず、使えないときは失敗させる | `enabled`・`allowUnsandboxedCommands: false`・`failIfUnavailable: true` | 合っている | `.claude/settings.json:201`・`.claude/settings.json:203`・`.claude/settings.json:204` | — |
| 4-2 | 4 | サンドボックスの中のコマンドを自動で許可しない（`autoAllowBashIfSandboxed: false`） | `true` にしている（承認の画面を減らすための I430 の設計） | 違う | `.claude/settings.json:202` | #805（起票）で決める |
| 4-3 | 4 | 環境変数の鍵を `credentials.envVars` で禁止する | 設定が無い | 違う | `.claude/settings.json:201` | #805（起票）で決める |
| 4-4 | 4 | テストを動かすものを除外の一覧（`excludedCommands`）に入れない | `docker *` を除外していて、テスト（`docker compose exec backend pytest`）はサンドボックスの外で動く。docker の形は見張りの許す形の一覧で絞っている | 違う | `.claude/settings.json:205`・`docs/runbooks/danger-ops.md:71` | #787 に同梱（docker のつなぎ目の穴と同じ所） |
| 4-5 | 4 | 通信先は要る所だけ許す | 許す先の一覧は空で、厳しい一覧（`strictAllowlist`） | 合っている | `.claude/settings.json:220` | — |
| 4-6 | 4 | 他人のリポジトリを起動する前に、その設定を見る | 自分のリポジトリだけを使う | 当てはまらない | `docs/runbooks/workflow.md:156` | 外の PR の扱いは別に決まっている |
| 5-1 | 5 | クラウドのセッションで、手元の秘密の無い写しで動かす | 手元の WSL2 とワークツリーで動かす（手元の DB・docker を使うため） | 当てはまらない | `docs/runbooks/worktree.md:3` | 使うと決めたら、手元の禁止ルール・フックが効かないことを先に扱う |
| 5-2 | 5 | クラウドでは手元の設定が効かないので、大事な守りは CI に置く | クラウドを使っていない。ハーネスのテストは CI で必ず動く | 当てはまらない | `.github/workflows/ci.yml:262` | クラウドのセッションを使っていないため（使うと決めたら 5-1 と一緒に扱う） |
| 6-1 | 6 | 受け入れテストを外側から先に書き、実装の間はテストを変えられないようにする | 新しい振る舞いでは TDD だが、同じセッションがテストも実装も書き、テストの編集は禁止していない。テストを弱める差分はレビューで数えて止める | 違う | `.claude/skills/implement/SKILL.md:25`・`docs/runbooks/review-rules.md:48` | #798 に同梱（明確な完了条件での最後の確認の形として検討する） |
| 6-2 | 6 | verify の手順（起動・確かめ用のデータ・変えた所を動かして見せる） | 画面の確かめの手順書と test-gate がある | 合っている | `docs/runbooks/frontend-verify.md:5`・`docs/runbooks/frontend-verify.md:99` | — |
| 6-3 | 6 | 確かめはプロンプトでなく仕組み（Stop フック・終了コード 2）で強制する | Stop フックは無い。CI の完了と成功を待つのは review-gate のスクリプトだが、そのスクリプトを流すこと自体はスキルの指示（プロンプト）に頼る。最後はブランチ保護が CI の成功を必須にして止める | 違う | `scripts/claude/code-review.sh:237`・`docs/runbooks/branch-protection-setup.md:35`・`.claude/settings.json:1` | #798 に同梱（Stop フックで決定論の確かめを流すかを、段階の流れの見直しと一緒に決める） |
| 6-4 | 6 | フックと確かめのスクリプトを編集の禁止で守る | 編集の禁止（deny）は無く、`scripts/claude/` と `.github/workflows/` の編集は許可されている。審査の入口・レビュー役・決まりはブランチが分かれた時点の写しの版で動くので、ブランチの書き換えは審査に効かない（補い） | 違う | `.claude/settings.json:13`・`.claude/settings.json:76`・`docs/runbooks/review-rules.md:88` | #805 に同梱（retro でコメント。deny を足すか、写しで足りるとするかを決める） |
| 7-1 | 7 | CI を条件で飛ばさない。デプロイの秘密を渡さない | develop・main への PR と push で必ず動き、権限は読み取りだけ。まとめのジョブは `if: always()` | 合っている | `.github/workflows/ci.yml:3`・`.github/workflows/ci.yml:10`・`.github/workflows/ci.yml:262` | — |
| 7-2 | 7 | 合否を決めるファイル（`.github/`・`.claude/`・確かめのスクリプトなど）を全部 CODEOWNERS に入れる | `*` で全ファイルを管理者に | 合っている | `.github/CODEOWNERS:5` | — |
| 7-3 | 7 | ブランチ保護: PR 必須・CI のジョブを名前で必須・code owner の承認・最新のブランチ・古い承認の取り消し・管理者にも適用 | develop・main とも全部 ON で、必須のジョブは手順書の一覧の 9 つと同じ（2026-12-18 にユーザーが画面で確かめた） | 合っている | `docs/runbooks/branch-protection-setup.md:31`・`docs/runbooks/branch-protection-setup.md:78` | — |
| 7-4 | 7 | 会話の解決（Require conversation resolution）を必須にする | develop・main とも OFF（2026-12-18 にユーザーが画面で確かめた）。手順書にも項目が無い | 違う | `docs/runbooks/branch-protection-setup.md:31` | #805 に同梱（retro でコメント。レビューの指摘を PR のコメントの会話で出していないので、ON にする意味があるかも含めて決める） |
| 7-5 | 7 | bypass の一覧から自分を外す | develop・main とも「Do not allow bypassing」が ON（2026-12-18 にユーザーが画面で確かめた） | 合っている | `docs/runbooks/branch-protection-setup.md:38` | — |
| 7-6 | 7 | デプロイの鍵は既定のブランチだけが使える環境に置く | デプロイが無い | 当てはまらない | `.github/workflows/ci.yml:10` | デプロイの仕組みが無いため（本番の環境を作るときに扱う） |
| 7-7 | 7 | Auto-fix をコメントでデプロイが動く所で使わない | Auto-fix を使っていない | 当てはまらない | `docs/runbooks/workflow.md:62` | GitHub への書き込みは決まった時点だけで、PR のコメントで動く仕組みは無い |
| 7-8 | 7 | 失敗するテストの PR がマージできないことを試す | ブランチ保護の効き目の確かめ方が手順書にある | 合っている | `docs/runbooks/branch-protection-setup.md:170` | — |
| 8-1 | 8 | 書いた本人でない新しいレビュー役で見る | レビュー役は別プロセスの `claude -p` で、読むだけ | 合っている | `docs/runbooks/review-rules.md:34`・`docs/runbooks/review-rules.md:38` | — |
| 8-2 | 8 | REVIEW.md: 振る舞いの指摘にファイルと行の根拠、細かい指摘は 5 件まで | REVIEW.md は無く、基準はレビュー役の定義と手順書にある。指摘はファイル・行・再現の欄が必須。軽い指摘（Low）は止めずに一覧へ回すが、件数の上限は無い | 違う | `.claude/agents/code-reviewer.md:206`・`docs/runbooks/review-rules.md:53` | #798 に同梱（件数の上限を入れるか） |
| 8-3 | 8 | 「1 回で十分」。レビューと直しを何周も回さない | 計画レビュー・基本レビュー（組み込みと自作の 2 つ）・高リスク時の敵対的レビュー（2 周まで）・直しの前の診断レビューがある | 違う | `docs/runbooks/review-rules.md:34`・`docs/runbooks/review-rules.md:35`・`docs/runbooks/review-rules.md:86` | #798 に同梱（もともとの範囲。記事の勧めを材料に足す） |
| 8-4 | 8 | リスクで人のレビューの数を変える（文書だけなら人は見ない） | すべての PR をユーザーが承認する（Code Owners 必須） | 違う | `docs/runbooks/branch-protection-setup.md:18` | 見送り: 公開の個人のリポジトリで、ユーザーの承認がマージの唯一の守り。記事の仕組み（Approvals）は Team・Enterprise 向け |
| 8-5 | 8 | 見つける・直す・決めるを分ける | レビュー役は読むだけ、直すのは実装の会話、マージを決めるのは GitHub とユーザー | 合っている | `docs/runbooks/review-rules.md:34`・`docs/runbooks/branch-protection-setup.md:18` | — |
| 8-6 | 8 | 繰り返す指摘を数週間ごとに集め、テスト・lint・基準に変える | 振り返りはイシューごとで、数週間ごとの集計は無い | 違う | `.claude/skills/retro/SKILL.md:63` | #594 に同梱（繰り返す指摘を問題集の材料にする） |
| 9-1 | 9 | 同時に動かすのは 3 つまで・ファイルを重ねない | 1 つのワークツリーで 1 イシュー・GitHub への書き込みを同時に行わない、の決まりはあるが、同時に動かすセッションの数の上限は無い | 違う | `docs/runbooks/worktree.md:252`・`docs/runbooks/workflow.md:72` | 見送り: 同時に動かすワークツリーはユーザーが手で起こし、数もユーザーが決めるため（記事の上限は親のセッションが自分で分ける形のためのもの） |
| 9-2 | 9 | 分けた先には禁止ルール・フックが効かないので、CI と指示で補う | Projects・クラウドの分担を使っていない | 当てはまらない | `docs/runbooks/worktree.md:3` | Projects・クラウドの分担を使っていないため |
| 9-3 | 9 | 終わりの意味・やってはいけないこと・止めて報告を指示に書く | 止めて聞く条件と段階の終わり（STAGE_DONE）が決まっている | 合っている | `docs/runbooks/workflow.md:39`・`docs/runbooks/workflow.md:53` | — |
| 10-1 | 10 | 自動のレビューを使う前に料金の上限を決める | レビューのたびに別プロセスの `claude -p` を複数動かしている。上限の設定は手順書に無い。ユーザーからの返信が無く未確認 | 手で確かめる | `docs/runbooks/review-rules.md:34` | 未確認で残す → #798 で確かめる（レビューの量の見直しと一緒に） |
| 10-2 | 10 | CI は秘密を持つ攻撃面として扱う | ワークフローの変更は secrets・権限・`pull_request_target` を見る決まりがある | 合っている | `docs/runbooks/review-rules.md:95` | — |
| 10-3 | 10 | 大きな仕事を任せ、まだ止まる所を探して次に任せる | I773 で要らない支えを減らし、効き目を測ってから #798 で続ける | 合っている | `docs/plans/closed/plan_I773.md:1` | — |

## 違う点のまとめ（行き先ごと）

| 行き先 | 項目 |
|---|---|
| #805（I801 で起票・守りの差） | 2-2・2-4・3-4・3-5・3-7・4-2・4-3・6-4・7-4 |
| #798（レビューの流れ） | 1-7・6-1・6-3・8-2・8-3（と 10-1 の確かめ） |
| #641（スキルと指示の見直し） | 1-4・1-5 |
| #787（docker のつなぎ目） | 4-4 |
| #594（レビュー役の問題集） | 8-6 |
| 見送り | 8-4・9-1 |

## 手で確かめた項目と結果

2026-12-18 にユーザーが develop と main のブランチ保護の画面の写しを返信した（手動テスト No.4。main は後から返信）。10-1 は返信が無かったので未確認で残す。

| No | 確かめること | 結果 |
|---|---|---|
| 7-3 | develop・main の保護: Require a pull request・Required approvals 1・Dismiss stale approvals・Require review from Code Owners・Require status checks（必須のジョブ名）・Require branches to be up to date・管理者にも適用 | develop: すべて ON・承認 1・必須のジョブは Backend Lint & Security・Backend Tests・Frontend Lint & Security・Frontend Tests・Frontend Type Check・Harness Tests・Frontend Production Build・API Types Up To Date・E2E Tests (Playwright) の 9 つ（手順書の一覧と同じ）。Require approval of the most recent reviewable push は OFF。Restrict who can push は ON（1 人）。main: develop と同じ（承認 1・必須のジョブも同じ 9 つ）。ほかに Allow force pushes OFF・Allow deletions OFF |
| 7-4 | Require conversation resolution before merging | develop・main: OFF |
| 7-5 | Do not allow bypassing the above settings（bypass の一覧が空か） | develop・main: ON |
| 10-1 | 使っている Claude のプランと、利用の上限（使いすぎの上限）の設定 | 未確認で残す（#798） |
