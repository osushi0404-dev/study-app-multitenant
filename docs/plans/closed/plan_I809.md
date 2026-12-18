# I809 計画書: 守りの設定の確かめを Claude と実験役が自分で流せるようにする

## 基本情報
- **計画書ID**: plan_I809
- **関連イシュー**: #809
- **Draft PR**: #811
- **作成根拠資料**: docs/issues/open/I809.md（起点イシュー）
- **実装後評価**: docs/reviews/open/I809_review.md
- **作成日**: 2026-12-18

## 1. 背景/目的
- I805 で守りの設定を変えたが、その効き目の確かめ 4 件をユーザーの `!` に頼り、敵対的レビューの実験役も自動モードの確かめ（V4）を流せなかった。守りの設定の確かめを、Claude と実験役が承認待ちで止まらずに自分で流せるようにする
- ユーザーの指示（2026-12-18・計画の途中）: 「承認待ちで止めたくない」。試しのセッションの見張りの確認（`--tools` で承認の画面が出た）は、要るかを見直す

### 調査結果
**原因の概要**: 外で動かす形のコマンドでも、引数の文字に「外で動かす形の決まり」と同じ語（`run`・`claude` など）が入ると、Claude Code 本体がサンドボックスの中で動かす。I805 の確かめは、設定ファイルの場所（`.claude/settings.json`・`/tmp/claude-1000/…`）や指示の文（"run"）にこの語が入っていたので、中で動いて失敗していた。イシューに書いた「承認を求めると付け替えが効かない」は誤りだった。

**詳細**:
1. 試し（2026-12-18・このセッション＝自動モード）: `bash scripts/claude/test-session.sh --model haiku --max-turns 1 '<文>'` を、文だけ変えて流した。見張りは毎回、起動役の形（`python3 .claude/hooks/unreviewed.py run test-session.sh …`）に付け替えていた（見張りに同じ入力を渡して出力を確かめた）。それでも、文に次の語があると中で動き、起動役が終了コード 4（`.claude/hooks/unreviewed.py:307`）で終わった。毎回同じ結果になった
   - 中で動いた: `run`・`Run`・`claude`・`Claude Code`・`claude-1000`・`/tmp/claude-1000/x`・`.claude/foo`・`hooks`・`python3`・`unreviewed`・`unreviewed.py`・`py`・`x.py`・`--dry-run`、引数の `--settings .claude/settings.json`
   - 外で動いた: `running`・`rerun`・`xclaude`・`webhooks`・`python`・`uname`・`bash`・`wc`・`ls`・`git`・`.git/foo`・`.env`・`a/b`・`-s`
   - 読み: 引数を英数字以外（`-`・`.`・`/` など）で区切った語が、外に出す型 `python3 .claude/hooks/unreviewed.py run *`（`.claude/settings.json` の `sandbox.excludedCommands`）の語（`python3`・`claude`・`hooks`・`unreviewed`・`py`・`run`）と大文字小文字を問わず一致すると、中に残る
   - 公式の文書（settings-reference の `sandbox.excludedCommands`）は「一致しても中に残る形がある（among others）」とだけ書き、この語の決まりは書いていない（調べた範囲: sandboxing・sandbox-reference・sandbox-setup・settings-reference・hooks・permission-modes）。公式の決まりではないので、変わりうる
2. 承認を求める形と付け替え: `--tools Read`（許可の表に無い引数。見張りが承認を求め、付け替えも返す）を流すと、自動モードでも**ユーザーの画面に承認が出た**（ユーザーが承認し、外で動いた）。付け替えは効く。自動モードでも見張りの確認は人の承認になり、流れが止まる
3. 自動モードの子のセッション: `test-session.sh … --permission-mode auto` で `init` の `permissionMode` が `auto` になり、allow に無い `tee --version` が実行された（審査役を通った）。審査役が止めたときの出力の形は見ていない（このセッションの審査役が試しの呼び出しを止めた）
4. 拒否の出力の形（`--permission-prompts none`・通常モード。記録は実装で決定論テストの作り置きにする）:
   - deny（`curl --version`）: `permission_denials` に入る。`system/permission_denied` 行の `decision_reason_type` は `subcommandResults`、結果の文は「Permission to use Bash with command curl --version has been denied.」
   - 承認待ち（`tee --version`）: `permission_denials` に入る。`decision_reason_type` は `asyncAgent`、文は「… It requires approval, and this session has no approval surface …」
   - Read の deny（`~/.ssh/` の下）: `permission_denials` に入る。`system/permission_denied` 行は無く、文は「File is in a directory that is denied by your permission settings.」
   - 見張りが止めた（自動モード・`rm -rf ~/<無い場所>`）: `permission_denials` に入る。行は無く、文は「PreToolUse:Bash hook error: … [guard] …」
   - 今の `check-permission-prompt.sh` は、どれも終了コード 10（承認画面が出る）にする（`scripts/claude/check-permission-prompt.sh:17` の「見張りが止めた操作は 0」も今は当たらない）
5. 試しのセッションの見張りの判定（`.claude/hooks/unreviewed.py:152` の `_test_session_ask`）: 許可の表（`TS_WITH_VALUE`・`TS_NO_VALUE`・`TS_PERMISSION_MODES`、`:79`〜`:83`）に無い引数・確認を外すモード・レビュー前の設定ファイル・プロジェクトの設定を読まない組み合わせのとき、承認を求める。`--tools` は子の道具を絞るだけで、承認は要らない
6. 実験役の手順（`.claude/agents/adversarial-reviewer.md:62`）が、例に `--settings .claude/settings.json` を書いている。1 の決まりで必ず中で動くので、I805 の V4 が流せなかった
7. 入口のスクリプトをブランチで変えると、起動役は終了コード 75 を返す（`.claude/hooks/unreviewed.py:340`）。このイシューで `test-session.sh`・`check-permission-prompt.sh` を変えると、マージまでブランチの版はユーザーの `!` でしか流せない。見張りも分かれた時点の写しで動く（`.claude/hooks/reviewed-hook.sh`）。そこで、このイシューの確かめは、本物の出力の作り置き（4）とブランチのコードを直接呼ぶ決定論テストで行い、実機の確かめはマージの後（retro）に回す
8. 台帳の残り（I805 の敵対的レビューの Low 2 件・`docs/reviews/closed/I805_adversarial_review_20261218_1315.md`）: `scripts/claude/tests/test_settings_permissions.sh:14` の `I805_DENY` は引数なしの形（`Bash(git stash drop)`・`Bash(git stash clear)`・`Bash(gh pr merge)`）を見ない。`:13` の `I805_NOT_ALLOW` は、`plan_I805.md` 4-1 で消した allow のうち 10 個しか見ない
9. review-gate の受け入れの記録（`.claude/skills/review-gate/SKILL.md:87`）: `REVIEWED_COMMIT` を full の SHA で書くと、detect-secrets が秘密と誤検知してコミットが止まった（I805）

## 2. 受け入れ条件
（2026-12-18 実装中に、ユーザーの指示「見張りは後で」で、試しのセッションの判定・入口・実験役の手順を I813（#813）に分けた。計画変更記録）
- [ ] `check-permission-prompt.sh` で、Read ツールの拒否を確かめられる。結果は「承認なしで実行」「承認待ち」「deny」「見張りが止めた」を別の終了コードで返し、見分けられない形は「判定できない」にする。読みが通っても中身を出さない
- [ ] `check-permission-prompt.sh` で、自動モードの判定（審査役）を確かめられる（承認なしで実行されたか・止まったか。止まった形を「通った」と読まない）
- [ ] 外に出す型の語の決まり（調査結果 1）と直し方が、手順書（`docs/runbooks/danger-ops.md`「外に出すコマンドの書き方」）にある
- [ ] review-gate の受け入れの記録の `REVIEWED_COMMIT` を短い SHA で書く、と手順にある
- [ ] `test_settings_permissions.sh` が、I805 で消した allow の全部と、deny の引数なしの形の後退を捕まえる

## 3. 影響範囲
- Backend: なし
- Frontend: なし
- DB: なし
- Config/Infra: ハーネス（確かめの道具・スキル・手順書・決定論テスト）。`.claude/settings.json`・起動役（`.claude/hooks/unreviewed.py`）・見張り・試しのセッションの入口は変えない（I813）

## 4. 変更点一覧（具体）

### 修正アプローチ
- 試しのセッションの判定から「承認を求める」をなくし、「通す」か「止めて案内する」の 2 つにする。通すものは、通してよい形を挙げた表で決める（表の外は止める）
- 外に出す型の語の決まりは Claude Code 本体の動きで、こちらでは変えられない。ぶつからない書き方を用意し（ブランチの設定を読む引数）、ぶつかったときに理由が分かる案内を出す
- 確かめの道具は、本物の出力の形（調査結果 4）で結果を分ける。見分けられない形は「判定できない」にする（fail-closed）

#### 4-1.（I813 に分けた）試しのセッションの判定（`.claude/hooks/unreviewed.py`）
- 目的: 試しのセッションで承認待ちを出さない。守りを弱める子のセッションは外で起こさない
- `_test_session_ask` を `_test_session_block` に名前を変え、返す理由は止める理由にする。`route()` は `Route(block_reason=…)` を返す（`ask_reason` を使わない）。見張り（`scripts/claude/hooks/pretooluse_guard.py:4468`〜`:4470`）は `route()` の `block_reason` を既に止める理由として扱うので、見張りは変えない（イシューの実装対象の表にある `pretooluse_guard.py` は変えない）
- 止める理由の文: 「test-session.sh に〈理由〉。外で起こすと子のセッションの守りが弱まるので止めました。この形が要るときは、ユーザーに `! bash scripts/claude/test-session.sh …` で流してもらってください（I809）」
- 引数の表（通す）:
  - 値を取る: 今の 6 つ（`--model`・`--permission-mode`・`--permission-prompts`・`--max-turns`・`--output-format`・`--setting-sources`）に、`--tools`（子の道具を絞るだけ）・`--disallowedTools`・`--disallowed-tools`（禁止を足すだけ）・`--max-budget-usd` を足す
  - 値を取らない: `--verbose` に `--no-session-persistence`・`--branch-settings`（4-2）を足す
  - 表に無い引数（`--allowedTools`・`--mcp-config`・`--append-system-prompt`・`--dangerously-skip-permissions` など）は止める
- `--permission-mode`: `default`・`manual`・`plan`・`acceptEdits`・`auto` だけ通す（今と同じ）。ほか（`bypassPermissions`・`dontAsk`）は止める
- `--settings <ファイル>`: 次を全部満たせば通す（9 の「設定ファイルの比べ方」）。満たさなければ止める
  - 普通のファイル（シンボリックリンクを解いた先も）で 1 MB 以下、JSON として読め、最上位が辞書で、同じキーの重複が無い（入れ子も。JSON の文字列を直接渡す形は止める）。場所は問わない。止める理由には違った値の名前だけを書き、中身を書かない
  - BASE（`_base()`）の `.claude/settings.json` と比べて、`permissions` 以外の値がすべて同じ
  - `permissions` の中も、`allow`・`deny`・`ask` 以外の値がすべて同じ
  - `deny`・`ask`: BASE の行をすべて含む（足すのはよい・消すのは止める）
  - `allow`: BASE に無い行は `Bash(…)`・`Read(…)`・`Grep(…)`・`Glob(…)` だけ（消すのはよい。Edit・Write・WebFetch・MCP などを足すのは止める）
- `--setting-sources`: `project` を含まないときは、上の条件を満たす `--settings` か `--branch-settings` があるときだけ通す（今は `.claude/settings.json` に限っていた。比べ方が同じ守りになる）
- 起動役（`run()`）が中で動いたとき（`:307`）の案内に、引数を英数字以外で区切った語のうち、外に出す型 `LAUNCH`（`:64`）の語と大文字小文字を問わず一致するものを挙げる。「この語が引数にあると、Claude Code がサンドボックスの中で動かします（I809）。指示の文は言い換え（run → execute など）、設定ファイルは `--branch-settings` か、語を含まない場所に置いてください」と出す。語の一覧は `LAUNCH` から作る（写しの表を持たない）。語を拾う処理は関数 `_launch_words(args: list[str]) -> list[str]`（当たった語を返す）に切り出し、テストと手動テスト 2 から直接呼ぶ

#### 4-2.（I813 に分けた）試しのセッションの入口（`scripts/claude/test-session.sh`）
- 目的: このブランチの `.claude/settings.json` で試しのセッションを、外に出す型の語を書かずに起こす
- `--branch-settings`（値なし）を足す。受け取ったら取り除き、`claude` に `--setting-sources user --settings .claude/settings.json` を渡す（`check-permission-prompt.sh` と同じ読ませ方）。`--settings`・`--setting-sources` と一緒に渡されたら、使い方の誤りとして 2 で終える
- 引数の誤り以外は今と同じ（`exec`・`GH_APP_READONLY=1`・`--strict-mcp-config`）

#### 4-3. 確かめの道具（`scripts/claude/check-permission-prompt.sh`）
- 目的: Read の拒否と自動モードを確かめる。拒否の種類を見分ける
- 種類 `read <パス>` を足す: Read ツールを 1 回だけ呼ばせる。読みが通ったときは中身を出さず、文字数だけを出す。呼ばれたかは `file_path` を正規化して比べる（`write` と同じ）。`~` で始まるパスはホームに広げる。ファイルは無くてよい（拒否は読む前に起きる）
- 先頭の任意の引数 `--auto` を足す: 子を `--permission-mode auto` で起こし、`init` の `permissionMode` が `auto` であることを求める（無ければ今のとおり `manual` を渡し `default` を求める）
- 終了コード（冒頭の説明も直す）:
  - 0: 承認なしで実行された（今と同じ）。`--auto` では、呼んだ操作の結果がエラーでないときだけ 0。エラーなら 2（審査役が止めた形が `permission_denials` に載らない場合に、0 と読まない。計画レビュー 3 回目の Warning）
  - 10: 承認待ち（通常モード）。拒否の行の `decision_reason_type` が `asyncAgent`（今と同じ番号で、意味を狭める）
  - 11: deny で止まった。拒否の文が「has been denied」か「denied by your permission settings」で、`asyncAgent` でない
  - 12: 見張りが止めた。拒否の文が「PreToolUse:」で始まる
  - 13: 自動モードで、上の 11・12 に当たらない形で止まった（審査役か、承認が要る形。自動モードでは人の承認なしに通らないことを意味する。審査役の出力の形を見ていないため、10 と分けない）
  - 2: 判定できない（今の条件に加え、通常モードで拒否の形が 10〜12 のどれにも当たらないとき）
- 審査役の判断は毎回同じとは限らないので、自動モードの結果は決定論テストにしない（決定論テストは作り置きのログの読み分けだけ）
- `--auto` でも、審査役が通した操作は実際に実行される。冒頭の決まり（危ない操作は、同じ許可ルール・見張りに当たり、実行されても困らない代わりの操作で確かめる）が `--auto` にも当たると冒頭に書く（例: 無い場所・`--version`・読み取りだけの鍵の GitHub）
- 台帳の行 I200 F7（`write` の上書き防止と区切り行）は残す（9）

#### 4-4.（I813 に分けた）実験役の定義（`.claude/agents/adversarial-reviewer.md:62`）
- 例を `bash scripts/claude/test-session.sh "<指示>" --model haiku --permission-mode <manual|auto> --permission-prompts none --branch-settings` に直し、「指示の文と引数に `run`・`claude`・`hooks`・`python3`・`py`・`unreviewed` の語を入れない（入れると中で動く・I809）」と、確かめの道具の `read`・`--auto` を足す

#### 4-5. 手順書・スキル
- `docs/runbooks/danger-ops.md`「外に出すコマンドの書き方」（`:89`）: 調査結果 1 の語の決まり（公式に無い・I809 で観測）と、ぶつかったときの直し方（言い換え・語を含まない場所）を足す（`--branch-settings` と試しのセッションの判定の話は I813）
- `docs/runbooks/plan-writing-rules.md`「Claude が観測できる手段」の `claude -p の判定` の行: `check-permission-prompt.sh` の `read`・`--auto` を足す
- `.claude/skills/review-gate/SKILL.md:87`: 受け入れの記録の `REVIEWED_COMMIT` は短い SHA（`git rev-parse --short HEAD`）で書く（full の SHA は detect-secrets が誤検知してコミットが止まる・I805）。`gate-check.sh:74` は `git cat-file -e "${sha}^{commit}"` で読むので、短い SHA も読める

#### 4-6. 決定論テスト
- `scripts/claude/tests/test_check_permission_prompt.sh`: 調査結果 4 の本物の出力を縮めた作り置きで、10〜13 と `read`・`--auto` のケースを足す（TC-04）
- `scripts/claude/tests/test_settings_permissions.sh`: `I805_NOT_ALLOW` を `plan_I805.md` 4-1 の全部（`Bash(rm *)`・`Bash(mv *)`・`Bash(cp *)`・`Bash(chmod *)`・`Bash(chown *)`・`Bash(git checkout *)`・`Bash(git switch *)`・`Bash(git add *)`・`Bash(git commit *)`・`Bash(git push)`・`Bash(git push *)`・`Bash(git rebase *)`・`Bash(gh pr create *)`・`Bash(gh pr edit *)`・`Bash(gh issue *)`・docker compose と docker-compose の `up`・`build`・`restart`・`exec`・`run`・`cp`・`Bash(psql *)`・`Bash(docker compose --profile e2e run --rm e2e)`・`Bash(docker compose --profile e2e run --rm e2e npx playwright test *)`。計 30 個）にする。`I805_DENY` に `Bash(git stash drop)`・`Bash(git stash clear)`・`Bash(gh pr merge)` を足す。`denyRead` の確かめに `~/.cache/github-app` を足す（台帳 I430 F4）（TC-05）

## 5. 実装手順（ステップ）
1. 4-3 の確かめの道具 → TC-04
2. 4-6 の `test_settings_permissions.sh`（ステップ 1 と並行してよい） → TC-05
3. 4-5 の文書（ステップ 1 の後。書く中身が 1 の結果で決まる）

## 6. テスト計画
### 自動
- 決定論テスト: auto_test の TC-04・TC-05（失敗の注入つき）。ブランチのコードを直接呼ぶ（入口は 75 になるため。調査結果 7）
- CI のハーネスのテストで同じテストが流れる
### 手動
- manual_test の 1（Claude）: 作り置きが本物の形であること
- 実機の確かめ（`read`・`--auto` を流す）は、マージの後に効くので 9 の「後に回す項目」にする

## 7. ロールバック
- このブランチの変更を戻す PR を作る（データは触らない）。戻すと、`check-permission-prompt.sh` は拒否を全部 10 で返す形に戻る

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1〜R3（試しのセッションの判定・設定ファイルの比べ）: I813 に分けた | I813 の計画で扱う | 回避 |
| R4: `check-permission-prompt.sh` の 10 の意味が狭まり、deny の確かめで 10 を期待している手順が 11 を NG と読む | 10 を期待している手順を grep で探して直す（調べた範囲: `.claude/`・`docs/runbooks/`・`scripts/claude/`。開いているイシューの本文は対象外） | 回避 |
| R5: 審査役が止めたときの出力の形を見ていない | 自動モードで 11・12 に当たらない拒否は 13（人の承認なしに通らない）にまとめ、通常モードで当たらない形は 2 にする | 回避 |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- 設定ファイルは、違ってよい部分の一覧で判定する。`permissions` 以外が違えば止めて `!` を案内する
- `check-permission-prompt.sh` に自動モードの判定を入れる。決定論テストにはしない
- 見張り・起動役の変更は「安全装置そのものの変更」なので、計画レビューの後、実装の前にユーザーの承認をもらう
Claude が決めた（技術的な選択と理由）:
- 原因をイシューの記載（承認と付け替え）から、外に出す型の語の決まりに改める — 調査結果 1・2 の試し
- （I813 に分けた）試しのセッションの判定で承認を求めない（通すか止めるか） — ユーザーの指示「承認待ちで止めたくない」（2026-12-18）。自動モードでも見張りの確認は人の画面に出る（調査結果 2）
- （I813 に分けた）`permissions` の中でも、絞る方向の違いだけを通す（deny・ask は足すだけ、allow は消すのと Bash・Read・Grep・Glob を足すだけ） — 設計確認メモの「permissions だけ」の範囲の中で、許す形の一覧にする（`docs/runbooks/plan-writing-rules.md`「見張りに判定を足す計画」）。Edit・Write はサンドボックスの外で書けて、deny・ask を消すと秘密の読み取りや保護の書き換えが通る
- （I813 に分けた）`--branch-settings` を入口に足す — `--settings .claude/settings.json` は語の決まりで必ず中で動く。入口の中で渡せば語がコマンドに出ない。ほかの案（起動役の置き場所を変えて語を減らす）は、守られた場所（`.claude/hooks/`）から出るか、`python3` などの語が残る
- （I813 に分けた）語を見張りで先回りして止めず、起動役の案内で知らせる
- 指示の文や引数を符号（base64 など）にして語を隠す案は採らない — 審査役と見張りが中身を読めなくなる（`docs/runbooks/danger-ops.md:217`）
- 拒否の見分けを文の形と `decision_reason_type` で行う — 調査結果 4 の本物の出力。形がずれたら 2（fail-closed）
- 実機の確かめはマージの後 — 調査結果 7。マージ前に流すとユーザーの `!` が要る（承認待ちで止めない指示）
- 試しのセッションの判定・入口・実験役の手順を I813（#813）に分けた — ユーザーの指示「見張りは後で」（2026-12-18・実装中）と、進め方の委任（「BP の観点、開発効率の観点でベストなやり方で」）。見張りの変更は慎重なレビューが要り、確かめの道具と分けると小さく早くマージできる
- （以下 I813 の参考）見張り（`pretooluse_guard.py`）は変えない。起動役の判定の返し方を承認から停止に変えるだけ（見張りは停止を既に扱う）。`pretooluse_guard.py:4553` の `unreviewed_ask` の分岐は、`route()` が承認を返さなくなるので通らなくなる。消すと見張りの変更になり、4 種類のテストと写しの扱いが増えるだけなので残す（後で `route()` が承認を返す形を足すときの受け口にもなる）。`docs/runbooks/danger-ops.md`「見張りに判定を足すときの決まり」: (1) 公式の仕組みで表せないか — 子のセッションに渡す設定の中身の比べは公式に無い (2) 事故の実例 — I805 で、確かめ 4 件がユーザーの `!` に回り、V4 が未検証になった。今回の試しで `--tools` の確認がユーザーの画面に出た (3) 意図的な回避の指摘は一覧へ
- 一覧 scripts/claude/check-permission-prompt.sh I200 F7: 残す — `write` の種類はこのイシューで触らない
- 一覧 scripts/claude/tests/test_settings_permissions.sh I430 F4: 同梱 — 実装で見ると I710 で直っていた（`DENY_READ` に `~/.cache/github-app` があり、S27 が 1 つずつ抜いて確かめる）。一覧の行だけを消した
- 一覧 scripts/claude/tests/test_settings_permissions.sh I430 F5: 残す — 意図的な回避に近い（イシューの範囲の外）
- 一覧 .claude/hooks/unreviewed.py I599 F5: 残す — 位置引数が 2 つ以上でも子の `claude` が受け付けないだけで、守りに関わらない
- 一覧 .claude/hooks/unreviewed.py I599 F6・F9・F27・I615 F2: 残す — 試しのセッションの判定と別の処理
- 一覧 scripts/claude/hooks/pretooluse_guard.py I454 F8・F9・I463 F4・I492 F4・I600 F15・I615 F1・F4・I710 F18・I766 F11・I762 F6・I725 F26・F30・F33・F35・F36: 残す — 見張りの判定の中身はこのイシューで変えない
- 一覧 FILE=- I223 B1〜B4・I224 F9: 残す — このイシューと関係しない
Danger Ops:
- 無（データは触らない）。見張り・起動役は I813 に分けたので、このイシューで変える安全装置は review-gate の手順の 1 文だけ。実装の前のユーザーの承認は 2026-12-18 に取った（分ける前の計画で）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| マージの後の実機の確かめ: 自動モードのセッションから `check-permission-prompt.sh read ~/.ssh/<無いファイル>` が 11・`--auto bash 'tee --version'` が 0。あわせて、自動モードで審査役が止めたときの出力の形を観測し、13 の読み分け（R5）が合っているかを確かめる | #813 | 入口をブランチで変えると起動役が 75 を返し、マージの後でないとこのセッションから流せない（調査結果 7）。retro で流して結果を書く（起票は retro が決める） |
| 語の決まり（調査結果 1）を Claude Code に報告する（`/feedback`） | #813 | ユーザーの操作（Claude は `/feedback` を送れない）。公式の文書に無い動き |
| 試しのセッションの判定から承認をなくす・設定ファイルは守りを狭める違いだけ通す・`--branch-settings`・起動役の語の案内・実験役の手順の例（4-1・4-2・4-4） | #813 | ユーザーの指示「見張りは後で」（2026-12-18）。見張りの変更を分けて小さくマージする |

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V3 | 2 | 読んで可 | 確かめの道具の作り置きが本物の出力の形で、10〜13 を取り違えると落ちる（TC-04） |
| V4 | 3 | 読んで可 | 自動モードの子で止まった形を 0（承認なしで通った）と読まない（TC-04 の 13 と 2 のケース） |

## 計画変更記録
- 2026-12-18 plan-review: 計画書の記載: [--auto の 0 は拒否が無いとき・手動テスト 1 は調査結果 4 と突き合わせる・イシューの写しの実装対象] → 採った方法: --auto ではエラーの結果を 2 にする（TC-04 に R14）。手動テスト 1 を、作り置きの 4 つの形が調査結果 4 の記述（decision_reason_type と文）と一致するかに絞った。イシューの写しの実装対象に手順書 2 つを足した — 理由: 計画レビュー 3 回目（HIGHRISK・Blocker なし）の Warning 3 件への対応（方式・範囲・受け入れ条件は変えない）。計画レビューのやり直し: 不要
- 2026-12-18 plan-review: 計画書の記載: [後に回す項目の表（壊れた 1 行・実機の確かめの行が抜けた）・e2e の 2 行・--auto の確かめの対象・Danger Ops の記載] → 採った方法: 表を直し実機の確かめの行を戻した。e2e の 2 行を書いた。--auto でも代わりの操作で確かめると冒頭に書く（4-3）。Danger Ops を実態に合わせた。イシューの写しの受け入れ条件と実装対象に I813 に分けたことを書いた — 理由: 計画レビュー 2 回目の Blocker 1 件・Warning 3 件・Info 1 件への対応（範囲・受け入れ条件は 1 回目の直しのまま）。計画レビューのやり直し: 要（Blocker の後）
- 2026-12-18 implement: 計画書の記載: [4-1 試しのセッションの判定・4-2 入口の --branch-settings・4-4 実験役の定義・それに伴う 4-5 と 4-6 の一部・TC-01〜03・TC-06〜10] → 採った方法: I813（#813）に分け、I809 は確かめの道具（4-3）・4-5 の語の決まりと review-gate・4-6 の test_settings_permissions.sh だけにした。受け入れ条件・V1・V2・R1〜R3 も合わせて直した — 理由: ユーザーの指示「見張りは後で」と進め方の委任。見張りの変更は慎重なレビューが要るので分けて小さくする。範囲と受け入れ条件を変えるので計画レビューのやり直し: 要
- 2026-12-18 plan-review: 計画書の記載: [4-6 は test_i599_unreviewed_scripts.sh だけ・手動テスト 2 は語の一覧に通す] → 採った方法: 4-6 に i599_cases.py を足し、語を拾う処理を関数 _launch_words に切り出すと書いた。pretooluse_guard.py:4553 の分岐を残す理由を 9 に書いた — 理由: 計画レビュー 1 回目の Warning 2 件への対応（方式・範囲・受け入れ条件は変えない）。計画レビューのやり直し: 不要
- 2026-12-18 design-security-review: 計画書の記載: [設定ファイルは普通のファイルで JSON として読める・read の種類は write と同じ] → 採った方法: 同じキーの重複・1 MB 超・最上位が辞書でない形を止める。read で読みが通ったときは中身を出さない。TC-02・TC-04 にケースを足した — 理由: セキュリティ設計レビューの Medium 2 件・Low 2 件の必須防御（方式・範囲・受け入れ条件は変えない）。計画レビューのやり直し: 不要
- 2026-12-18 plan-review: R4 の grep（`grep -rn "check-permission-prompt" .claude docs/runbooks scripts/claude`）の結果: 終了コード 10 の意味に頼る手順は無かった（`.claude/skills/test-gate/SKILL.md:45` は「使い方と終了コードはスクリプトの冒頭」を参照するだけ・`.claude/agents/adversarial-reviewer.md:62` は 4-4 で直す）。閉じたイシューの記録の「終了コード 10」は過去の記録なので直さない

## セキュリティレビュー結果

（2026-12-18: 設定ファイル・試しのセッションの引数の行〔設計レビューの 1・2・4 行目、シナリオの 1〜5〕は I813 に分けた。I809 に残るのは read の中身を出さない〔設計レビューの 3 行目・シナリオ 6〕と自動モードの読み分け〔シナリオ 7〕）

**実施日**: 2026-12-18

コード変更: バックエンド・フロントエンドなし。ハーネス（起動役の判定・試しのセッションの入口・確かめの道具）を対象にした。

### セキュリティ設計レビュー

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| Medium | 入力検証 | `--settings` の JSON に同じキーが 2 回あると、見張り（Python の json は後の値を採る）と Claude Code で読み方が違いうる。比べでは同じに見える `hooks` を、子のセッションは別の値で読む | 必須: 読むときに同じキーの重複があれば止める（`object_pairs_hook` で検出・入れ子も）。JSON として読めない・最上位が辞書でないときも止める |
| Low | 入力検証 | 大きなファイル・読むのが遅い場所（FIFO など）を `--settings` に渡すと、見張りが時間切れになる（`onFailure: block` で止まる側には倒れる） | 必須: 普通のファイル（`os.path.isfile` かつシンボリックリンクを解いた先も普通のファイル）で、1 MB 以下のときだけ読む。超えたら止める |
| Medium | 機密情報 | `check-permission-prompt.sh read <パス>` で読みが通ると、今の「出力の先頭」（`:178`）がファイルの中身を 200 文字出す。deny に無い秘密のファイルを確かめたとき、中身が親の文脈に入る | 必須: `read` の種類では出力の中身を出さず、文字数だけを出す |
| Low | 機密情報 | 止める理由の文や起動役の案内に、設定ファイルの中身・引数の文が出る | 禁止: 止める理由に設定ファイルの中身を入れない（違った最上位の値の名前だけ）。起動役の案内は、外に出す型の語（決まった 6 語）だけを出す |
| Low | セキュリティ設定ミス | allow に `Read(…)` を足した設定を通すと、子のセッションがサンドボックスの外の Read ツールで、deny に無いホームのファイルを承認なしに読める | 受け入れ（R3 に追記）: deny は BASE の行を消せないので、秘密の場所（`~/.ssh` など）は読めない。読んだ中身は親の文脈に返るだけで、子は外へ送る道具（WebFetch など）を足せない |
| なし | 認証・認可・マルチテナント・ファイル操作（アップロード）・外部通信・依存ライブラリ | 当たる変更なし | — |

### 攻撃シナリオレビュー

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | 試しのセッションの `--settings` | 親の Claude（事故） | `hooks` か `sandbox` を変えた下書きを渡す | 止まる（外で起動しない） | Yes: TC-02 | No | なし | Medium |
| 2 | 同 | 親の Claude（事故） | 同じキーを 2 回書いた下書きを渡す | 止まる | Yes: TC-02 に足す | No | なし | Medium |
| 3 | 同 | 親の Claude（事故） | deny から秘密の行を消した・allow に Edit／Write を足した下書き | 止まる | Yes: TC-02 | No | なし | Medium |
| 4 | 同 | 親の Claude（意図的） | 見張りが確かめた後に下書きを書き換える | 見張りの脅威モデルの外 | No | No | R2（受け入れ） | Low |
| 5 | 試しのセッションの引数 | 親の Claude（事故） | 表に無い引数（`--mcp-config`・`--dangerously-skip-permissions`・`--allowedTools`）・確認を外すモード | 止まる。承認は返さない | Yes: TC-01 | No | なし | Medium |
| 6 | `check-permission-prompt.sh read` | 親の Claude（事故） | deny に無い秘密のファイルで確かめる | 中身を出さない | Yes: TC-04 に足す | No | なし | Medium |
| 7 | `check-permission-prompt.sh --auto` | 親の Claude | 審査役が止めた形を「通った」と読む | 0 にしない（13 か 2） | Yes: TC-04 | No | 審査役の本物の出力の形は未観測（R5） | Low |

### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 0件 | 0件 |
| Medium  | 2件 | 5件 |
| Low     | 3件 | 2件 |


### セキュリティ設計レビュー（範囲を分けた後・2026-12-18）
- I813 に分けた後の範囲（確かめの道具・決定論テスト・手順書・review-gate の 1 文）で見直した。新しいリスクは無い。`--auto` でエラーの結果を 0 と読まない直し（計画レビュー 3 回目）は、シナリオ 7 の守りを強めるもの。Blocker・High は 0 件

### 残余リスク処遇
- 設計レビューの Medium「read で中身が出る」: 直した（読みが通っても文字数だけ・TC-04 の R12）
- 設計レビューの Medium「設定ファイルの同じキーの重複」と Low 2 件（大きさ・止める理由の中身）: I813 に分けた（#813 の本文の解決方針 2）
- シナリオ 7（自動モードで止まった形を 0 と読む）: 直した（--auto でエラーの結果を 2・TC-04 の R14）。審査役の出力の形の観測は #813 の初めに行う（R5）
- High 以上は 0 件

## レビュー結果
- [20261218_1706 判定: ✅ 完了](../../reviews/closed/I809_plan_review_20261218_1706.md)
- [20261218_1705 判定: 差し戻し（Blocker 1件）](../../reviews/closed/I809_plan_review_20261218_1705.md)
- [20261218_1636 判定: ✅ 完了](../../reviews/closed/I809_plan_review_20261218_1636.md)
