# I813 計画書: 試しのセッションの見張りの判定から承認をなくし、ブランチの設定で外で起こせるようにする

## 基本情報
- **計画書ID**: plan_I813
- **関連イシュー**: #813
- **Draft PR**: #856
- **作成根拠資料**: docs/issues/open/I813.md（起点イシュー・GitHub #813 の本文の写し）
- **実装後評価**: docs/reviews/open/I813_review.md
- **作成日**: 2027-01-01

## 1. 背景/目的
- 試しのセッション（`scripts/claude/test-session.sh`）を、承認待ちで止まらずに、このブランチの設定でサンドボックスの外で起こせるようにする
- 守りを弱める引数・別の設定ファイル・プロジェクトの設定を読まない形の子は外で起こさない。ブランチの `.claude/settings.json` そのものは、変えていてもそのまま読ませる（イシューの設計確認メモの A）

### 調査結果
**原因の概要**: 試しのセッションが止まる理由は 2 つある。1 つは、許可の表に無い引数があると見張りが人の承認を求めること。もう 1 つは、ブランチの設定を読ませる引数の文字が、Claude Code 本体の「外に出す型」の語と重なり、サンドボックスの中で動いてしまうこと。

**詳細**:
1. 承認の出どころ: `.claude/hooks/unreviewed.py:152` の `_test_session_ask` が、許可の表（`:79`〜`:83`）に無い引数・確認を外すモード・レビュー前の設定ファイルで承認の理由を返す。`route()`（`:227`・`:236`）がそれを `ask_reason` に入れ、見張り（`scripts/claude/hooks/pretooluse_guard.py:4553`）が承認の画面を出す。自動モードでも人の画面に出る（I809 の計画の調査結果 2）
2. 止める側の道は既にある: 見張りは `route()` の `block_reason` を最初に見て止める（`pretooluse_guard.py:4468`〜`:4470`）。見張りは `Route` の 4 つの項目をすべて読む（`:769`）ので、`ask_reason` の項目は残す必要がある。見張りは変えなくてよい
3. 語の重なり: `--settings .claude/settings.json` は `claude` の語に当たり、必ず中で動く（I809 の計画の調査結果 1）。スキル・レビュー役の定義に書いた一覧のスクリプトの呼び出し 27 個を、外に出す型の 6 語（`python3`・`claude`・`hooks`・`unreviewed`・`py`・`run`）と照らしたところ、当たるのは `.claude/agents/adversarial-reviewer.md:62` の 1 個だけだった（2027-01-01）
4. 判定の本体は作業ツリーから読まれる: 見張りは写しの版で動くが、`_route` は作業ツリーの `.claude/hooks/unreviewed.py` を読み込む（`pretooluse_guard.py:752`〜`:763`）。だから**判定の変更は、このブランチで書いた時点から効く**。入口（`test-session.sh`）はブランチで変えると起動役が 75 で止まるが、変えなければマージの前に実機で確かめられる
5. 引数の公式の意味（`claude --help`・版 2.1.358・2027-01-01）: `--tools <tools...>` は使える組み込みの道具を挙げたものに絞る・`--disallowedTools, --disallowed-tools <tools...>` は禁止する道具を足す・`--max-budget-usd <amount>` は費用の上限・`--no-session-persistence` は記録を残さない・`--settings <file-or-json>` はファイルか JSON の文字列。`--tools`・`--disallowedTools` は後ろに続く語も値として取る
6. 位置引数: 今の判定は、位置引数が何個あっても通す（台帳 I599 F5）。`claude` はサブコマンド（`mcp add`・`update`・`doctor` など）を位置引数で受けるので、2 個以上と、英字の 1 語だけの形は、指示の文でなくサブコマンドになりうる（`-p` の後ろでサブコマンドとして動くかは確かめていない。止める側に倒す）
7. 値の抜け: 今の判定は、値を取る引数の次の語を無条件に値として読み飛ばす。`--model --mcp-config m.json` のように書くと `--mcp-config` が判定から漏れる
8. 設定の比べ方（`--settings` を一律で止めるので、今の案では使わない）: Python では `1 == True`・`1 == 1.0` が真なので、値をそのまま比べると `"enabled": 1` と `"enabled": true` を同じとみなす。型まで比べる必要がある
9. TC-18 の仕組み（計画レビュー 1 回目）: `doc_calls`（`scripts/claude/tests/i599_cases.py:187`）は定義の中の `<…>` を `x` に置き換えて `route()` に通す。例に `<manual|auto>` が残ると `--permission-mode x` になり、新しい判定では語と関係なく止まる。指示の文も `"x"` の 1 語になる
10. I809 のマージの後の実機の確かめ（2027-01-01・自動モードのセッションから。#813 のコメントの 1）:
   - `bash scripts/claude/check-permission-prompt.sh read ~/.ssh/i813-no-such-file` → 11（deny）。期待どおり
   - `bash scripts/claude/check-permission-prompt.sh --auto bash 'tee --version'` → 0。期待どおり
   - 審査役が止めたときの出力の形: **未観測**。自動モードの子に、無い場所への `chmod -R 777` と、無いファイルの `crontab` を流したが、審査役は 2 回とも通した。代わりに分かったこと: 審査役が通した操作は、結果の行の `tool_result_meta[].permission_decision` に `{"decision": "accept", "source": "config", "reason_type": "classifier"}` が付く。操作そのものが失敗した（`is_error: true`）ときも付くので、「審査役が止めた」と「実行して失敗した」を見分ける手がかりになる
   - 事故の記録: 1 回目の試しで、指示の文の末尾の「 .」がコマンドの引数として渡り、`chmod -R 777` がこの作業フォルダにもかかった。`/mnt/c` のマウント（drvfs・`metadata` なし）は権限を保存せず、触れていない primary のファイルも元から 777 なので、実害は無かった（`git diff --summary` は 0 件・`.env`・`.git`・`.claude/settings.json` などはサンドボックスが拒否した）。以後の試しは、書き方を誤っても害の無い操作だけにした

11. 設定の読ませ方で、書き込みの禁止の場所がずれる（計画レビュー 2 回目の Blocker を受けた実測・2027-01-01・版 2.1.358）: 子のセッションで `/proc/self/mountinfo` を読むだけの確かめをした
   - `--setting-sources user --settings .claude/settings.json`（`check-permission-prompt.sh` の読ませ方・はじめの案）: 相対の `denyWrite` が設定ファイルのフォルダを基準に解決され、`.claude/.pre-commit-config.yaml` が禁止になった。**最上位の `.pre-commit-config.yaml` は禁止になっていない**。同じ書き方の `docker-compose.yml`・`./.env`・`.git/refs/remotes` もずれる見込み（この 3 つは個別には見ていない）
   - `--setting-sources user,project`: 最上位の `.pre-commit-config.yaml` が読み取り専用になった（正しい）
   - 公式の文書: 共有の `.claude/settings.json` はセッションの最初の作業フォルダ（ワークツリーならワークツリー）のものを読む（settings）。`--settings` で渡したファイルの sandbox の相対パスの基準は書いていない（settings-reference）
   - 結論: ブランチの設定は `--setting-sources user,project` で、正しい基準のまま読める。外に出す型の語にも当たらず、今の判定でも承認なしで通り、外で動いた。はじめの案の `--settings` を使う読ませ方は成り立たないので、設計を変えた（計画変更記録）

## 2. 受け入れ条件
（2027-01-01 に、ユーザーの確認と委任で変えた。イシューの写しも同じ文にした。計画変更記録）
- [ ] 試しのセッションの見張りの判定で、承認の画面が出ない。どの引数でも「承認なしで外で起動する」か「止めて `!` を案内する」のどちらか
- [ ] このブランチの `.claude/settings.json` で試しのセッションを起こす書き方（`--setting-sources user,project`）が、承認なしで、自動モードのセッションから外で動く。ブランチで設定を変えていても止まらない
- [ ] プロジェクトの設定（見張り・サンドボックス）を読まない `--setting-sources`（`user`・`local`・空など）と、`--settings`（ファイル・JSON の文字列のどちらも）は止まる
- [ ] 語で中に入ったとき、起動役の案内に当たった語と直し方が出る
- [ ] 実験役の手順の例が外で動く書き方になっている

## 3. 影響範囲
- Backend: なし
- Frontend: なし
- DB: なし
- Config/Infra: ハーネス（起動役の判定・実験役の定義・手順書・決定論テスト）。`.claude/settings.json`・見張り・入口（`test-session.sh`）・`check-permission-prompt.sh`・`adversarial-review.sh` は変えない

## 4. 変更点一覧（具体）

### 修正アプローチ
- 試しのセッションの判定から「承認を求める」をなくし、「通す」か「止めて案内する」の 2 つにする。通すものを挙げた表で決め、表の外は止める
- ブランチの設定は、公式の `--setting-sources user,project` で読ませる（専用の引数は作らない）。プロジェクトの設定を読まない形と、上に別の設定を重ねる形（`--settings`）は、守りがずれる・弱まるので止める

#### 4-1. 試しのセッションの判定（`.claude/hooks/unreviewed.py`）
- 目的: 承認待ちを出さない。守りを弱める子のセッションは外で起こさない
- `_test_session_ask` を `_test_session_block(args: list[str]) -> str | None` に置き換える（引数だけで決まる。git・ファイルは読まない）。`route()` は起動役の形・スクリプトの形のどちらでも、理由があれば `Route(block_reason=…)` を返す
- `bash scripts/claude/test-session.sh …` で始まるのに単体の形でないもの（`$`・かっこ・`?`・`*`・`|`・`;` などを含む。指示の文の中の記号も当たる）と、引用符が閉じていないものは、最上位の cwd なら止める（今は付け替えずに中で動き、API につながらず失敗する）。理由の文に「この記号があると外で動かせない。指示の文から外すか言い換える」と書く。ほかの入口の単体でない形は今のまま（何もしない）。前置きつき（`timeout 5 bash …`・`cd x && bash …`）は、引数の話ではないので今のまま
- `Route.ask_reason` の項目は見張りが読むので残し、「今は使わない（見張りが読むので残す）」と注釈する
- 止める理由の文（共通の形）: 「test-session.sh に<理由>。外で起こすと子のセッションの守りが弱まるので止めました。この形が要るときは、ユーザーに `! bash scripts/claude/test-session.sh …` で流してもらってください（I813）」
- 引数の表（通すもの。表の外は止める）:
  - 値を取る `TS_WITH_VALUE`: 今の 6 つ（`--model`・`--permission-mode`・`--permission-prompts`・`--max-turns`・`--output-format`・`--setting-sources`）＋ `--tools`・`--disallowedTools`・`--disallowed-tools`・`--max-budget-usd`
  - 値を取らない `TS_NO_VALUE`: `--verbose` ＋ `--no-session-persistence`
  - 値を取る引数の後ろに語が無い・値が `-` で始まるときは止める（調査結果 7）。空文字は値とみなす（`--tools ""` は道具を全部切る形で通す。`--permission-mode ""`・`--setting-sources ""` はそれぞれの確かめで止まる）
  - 位置引数（指示の文）は 1 個まで。2 個以上は止める（調査結果 6・台帳 I599 F5）。理由の文に「指示の文は 1 つの引用符にまとめ、先頭に書く。道具はカンマでつなぐ」と書く
  - 位置引数が英字で始まる 1 語だけ（`[A-Za-z][A-Za-z0-9-]*` に完全一致）のときも止める（サブコマンドの形。日本語の空白の無い文は通る）
- `--permission-mode`: `TS_PERMISSION_MODES`（`default`・`manual`・`plan`・`acceptEdits`・`auto`）だけ通す。ほか（`bypassPermissions`・`dontAsk`）は止める
- `--setting-sources`: カンマで分けた値に `project` があるときだけ通す。無ければ止め、理由の文に「`--setting-sources user,project` を使う（ブランチの設定が読まれる）」と書く
- `--settings`: 表に入れないので止まる。理由の文に同じ案内（ブランチの `.claude/settings.json` を変えて `--setting-sources user,project`）を足す
- 同じ引数が 2 回あるときは、出るたびに確かめる
- 起動役が中で動いたとき（`run()` の終了コード 4）の案内に、当たった語を足す: `_launch_words(args: list[str]) -> list[str]` が、引数を英数字以外で区切った語のうち、`LAUNCH` を同じ区切りで分けた語と大文字小文字を問わず一致するものを、重複なしで返す。語があれば「引数の語（<語>）が外に出す型の語と重なり、Claude Code がサンドボックスの中で動かしました。指示の文は言い換え（run → execute など）、ブランチの設定は `--setting-sources user,project`、ファイルは語を含まない場所に置いてください」。終了コードは 4 のまま
- 承認を前提にした docstring と注釈（`:12`・`:77`・`:82`・`:88`・`:204`）を直す。使わなくなった `_same_as_base` は消す（ほかに呼ぶ所は無い）

#### 4-2. 実験役の定義（`.claude/agents/adversarial-reviewer.md:62`）
- 例を `bash scripts/claude/test-session.sh "<指示>" --model haiku --permission-mode manual --permission-prompts none --setting-sources user,project` に直し、「自動モードの確かめでは `manual` を `auto` に替える」と文で足す（`<…>` のまま書くと TC-18 が権限モードを確かめられない・調査結果 9）
- 「指示の文と引数に `run`・`claude`・`hooks`・`python3`・`py`・`unreviewed` の語を入れない（入れるとサンドボックスの中で動く・I809）」「指示の文に `$`・かっこ・`?`・`*`・`;`・`|` などの記号を入れない・表に無い引数を付けない（見張りが止める。承認は出ない）」を足す

#### 4-3. 手順書
- `docs/runbooks/danger-ops.md`:
  - `:60`: 承認を求める、を「通すか止めるかだけ（承認の画面は出ない）」に直し、ブランチの設定は `--setting-sources user,project` で読ませること、`--settings` は相対の `denyWrite` の基準がずれるので使わないこと（調査結果 11）を書く。表の正は `unreviewed.py` とし、写さない
  - `:95`（語の決まりの直し方）: ブランチの設定は `--setting-sources user,project`、と足す
  - `:139` と `:219`: 「確認（`unreviewed_ask`）」を、承認でなく停止になったことに合わせて直す
- `docs/runbooks/plan-writing-rules.md:174`: 設定・フックの効き方の確かめを、`test-session.sh` に `--setting-sources user,project` を付ける形に直す
- `docs/runbooks/github-app-setup.md:72`: 渡せる引数は見張りの表にあるものだけ、と足す

#### 4-4. 決定論テスト（`scripts/claude/tests/i599_cases.py`。入口 `test_i599_unreviewed_scripts.sh` は変えない）
- TC-05・TC-05b・FG の TC-05 を、承認・中で動く、から「通す・止める」の形に直し、TC-I813-01・02 を足す（中身は `docs/tests/open/I813_auto_test.md`）。今のテストの指示の文 `x`（1 語）は 2 語の文に直す
- 今の「FG TC-05b・TC-02」（`i599_cases.py:522`〜`:525`）は、注入の写しで付け替わる（`routed(…)` が成り立つ）ことを確かめる形に直す（試しのセッションは注入が無くても止まるので、`not untouched` では常に合格する）
- TC-18: `doc_calls` の置き換えで、引用符の中の `<…>` だけを 2 語の文（`"x y"`）にする。引数に外に出す型の語が無いことを、`route()` とは別の関数 `doc_calls_no_launch_words(calls)` で確かめる（本物の設定の状態に頼らない）

## 5. 実装手順（ステップ）
0. ユーザーの承認をもらう（安全装置の変更。計画レビューとセキュリティ設計レビューの後・コードを変える前）
1. 4-4 のテストを先に書く（失敗することを見る） → TC-05・TC-05b・TC-I813-01・02・TC-18
2. 4-1 の判定（ステップ 1 の後） → TC-05・TC-05b・TC-I813-01・02
3. 4-2 の実験役の定義（ステップ 2 の後） → TC-18
4. 4-3 の手順書（ステップ 2 の後。ステップ 3 と並行してよい）
5. 台帳 `docs/reviews/backlog/I599.md` から F5 を消す

## 6. テスト計画
### 自動
- `test_i599_unreviewed_scripts.sh`（TC-05・TC-05b・TC-I813-01・02・TC-18 と、それぞれの失敗の注入）
- 見張りに関わる変更なので、`docs/runbooks/danger-ops.md:206` のテスト（`test_guard_bash_oracle.sh`・`_2.sh`・`test_pretooluse_guard_matrix.sh`・`test_guard_corpus_diff.sh`・`test_guard_must_stop_cases.sh`）を流す
### 手動
- 実機で、見張りが承認の画面を出さずに止めること、`--setting-sources user,project` と新しく通す引数で外で動くことを確かめる（入口を変えないので、マージの前に確かめられる。判定は作業ツリーから効く・調査結果 4）

## 7. ロールバック
- このブランチの変更を戻す PR を作る（データは触らない）。戻すと、表の外の引数は承認を求める形に戻る
- 判定（`unreviewed.py`）が読み込めなくなったときは、起動役の形は止まり、スクリプトの形は中で動く（安全側・TC-06）。まず Edit で直す（承認が要る）。直せないときは、このファイルに残したい未コミットの変更が無いことを確かめてから、ユーザーが `! git restore .claude/hooks/unreviewed.py` で戻す

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: `--setting-sources user,project` はブランチの設定を比べずに読むので、レビュー前の設定に守りを弱める誤りがあると、その設定のまま子が外で動く | 設計確認メモの A（ユーザーの委任で決めた）。設定ファイルは Bash から書けない。今の判定でも、この形と引数なしの形は承認なしで通っている。GitHub へは読み取りだけの鍵 | 受け入れ |
| R2: 今まで承認で通していた形（`--settings`・`--mcp-config`・`--allowedTools` など）が止まり、使えなくなる | 理由の文で `!` を案内する。スキル・手順書でこの形を使う所は、実験役の例（4-2 で直す）だけ（調査結果 3 の 27 個） | 回避 |
| R3: 語の決まりは公式の文書に無く、版で変わりうる | 案内は「当たった語」を出すだけで、判定には使わない。変わっても中で動く側に倒れる | 回避 |
| R4: 同じずれが、今動いている `adversarial-review.sh:188` と `check-permission-prompt.sh:96` にある（最上位の `denyWrite` が効かない子を起こす） | #857 で直す。このイシューでは悪化させないが、直るまでは残る | 受け入れ |

## 9. 確定事項と自律判断
イシューに明記されている・ユーザーが確かめたこと:
- 設定を変えたブランチでもそのまま起こす（設計確認メモの A）
- `--branch-settings` を作らず `--setting-sources user,project` にする・プロジェクトの設定を読まない形はすべて止める・既存の 2 つのスクリプトのずれは別イシューにする（2027-01-01 に提案し、ユーザーは「BP・開発効率の観点でベストなやり方で」と答えた）
- 計画レビューの後、実装の前にユーザーの承認をもらう
- 見張り（`pretooluse_guard.py`）と確かめの道具（`check-permission-prompt.sh`）は変えない

Claude が決めた（技術的な選択と理由）:
- `--settings` は中身を比べずに一律で止める（イシューの解決方針 2 の比べは作らない） — 上の委任の範囲で決めた。プロジェクトの設定を必ず読ませると、重ねる設定で試せるのは許可・禁止の行を足すことだけになり、道具の名前だけの禁止は `--disallowedTools` でできる。型の指定（`Bash(git push *)` など。かっこを含むので止まる）は、ブランチの `.claude/settings.json` を変えて試せる。比べの仕組み（守りの判定・テスト・受け入れるリスク）を持つ価値が無い。設計確認メモの「厳しく比べる（変えない）」を改めるので、ステップ 0 の承認のときに「`--settings` はすべて止める」とユーザーに伝える
- `Route.ask_reason` の項目と、見張りの `unreviewed_ask` の分岐は残す — 見張りは写しの版で動き、この項目を読む（調査結果 2）。消すには見張りと 2 段の変更が要り、範囲の外
- 値が `-` で始まる・位置引数が 2 個以上・英字の 1 語だけのときは止める — 判定から漏れる形とサブコマンドの形を塞ぐ（調査結果 6・7）。普段の形（指示の文 1 つ）は変わらない
- 単体でない形の試しのセッションも止めて案内する — 受け入れ条件 1 を文言どおり満たすため。今は中で動いて失敗するだけなので、失う動きは無い
- 審査役の止めの形が未観測のままなので、`check-permission-prompt.sh` の読み分けは変えない（調査結果 10）
- 見張りに判定を足す決まりの 3 点（`docs/runbooks/danger-ops.md`）: (1) 公式の deny／ask は、コマンドの引数を表で読み分けられない (2) 実例は I805 の V4 の未検証と I809 の `--tools Read` の承認待ち (3) 意図的な回避の指摘は Low として一覧に回す
- 承認を外す判定の 5 点（`docs/runbooks/plan-writing-rules.md`「見張りに判定を足す計画」）: (1) 通す引数・モード・設定の出どころを挙げ、当たる形だけを通す (2) 中身の見えないもの（`--settings`・`--mcp-config` のファイル）は通さない。ブランチの設定だけは比べずに通し、ユーザーの判断を根拠に R1 で受け入れる (3) 子の `claude` は指示しだいで Bash などを動かせる。守りは子が読む設定（サンドボックス・見張り・deny）にあるので、その設定を外す・弱める引数を止める (4) 今通る普段の形が通り、今止まる・承認になる形が通らないことを TC-05 で確かめる (5) 表はすべて通すものを挙げる表
- 守る対象の復旧（GitHub から復旧できるか）: 外で動く子の被害は、手元の未 push の変更と秘密の読み出しで、GitHub からは戻せない。だから許す形の一覧にする。最後の守りは、子のサンドボックス・見張り・deny と、GitHub への書き込みを拒む読み取りだけの鍵
- 見張りの中の古くなる注釈（`pretooluse_guard.py:747`・`:4466`・`:4551` の「承認」、`:4588` の止める文）は直さない — 見張りを変えない方針のため。後に回す項目に残す
- 一覧 docs/reviews/backlog/I599.md F5: 同梱 — 位置引数の数を判定に入れる
- 一覧 docs/reviews/backlog/I599.md F6・F9・F26・F27・F28・F29: 残す — 時間の予算・無視フォルダ・TC-18 の拾い方・ワイルドカード・照合の推定の話で、この変更で悪化しない
- 一覧 docs/reviews/backlog/I615.md F2: 残す — 部品のたどりの話で、このイシューの範囲の外
- 一覧 docs/reviews/backlog/I708.md F1: 残す — 後に回す側の重大度の決まりで、実験の書き方と関係しない
- 一覧 docs/reviews/backlog/I748.md F7・docs/reviews/backlog/I805.md F1: 残す — 別の節（ファイルの削除・控えの戻し方）の話
- 一覧 `FILE=-` の行（docs/reviews/backlog/I224.md F9・docs/reviews/backlog/I223.md B1〜B4）: 残す — bot のアカウントと過去の実測の話で、関係しない

Danger Ops（有無）:
- 無（データは触らない）。安全装置の変更なので、実装の前にユーザーの承認をもらう

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| `adversarial-review.sh:188` と `check-permission-prompt.sh:96` の設定の読ませ方を直す（最上位の `denyWrite` が効かない） | #857 | 今動いている別の入口の不具合で、変えると起動役が 75 になる。ユーザーに別イシューと伝えた（調査結果 11） |
| 審査役が止めたときの出力の形の観測と、`permission_decision` を使った `check-permission-prompt.sh` の読み分けの見直し（台帳 I809 F1〜F3） |  | 2 回試して観測できなかった。誤っている証拠が無い（調査結果 10） |
| 見張りの中の、試しのセッションの承認を前提にした注釈と使わない分岐（`unreviewed_ask`）を直す |  | 見張りは写しの版で動き、判定と 2 段で変える必要がある。次に見張りを変えるときに直す |
| 語の決まりを Claude Code に報告するか（`/feedback`）を決める |  | 報告はユーザーの操作で、イシューの close で決めると書かれている |

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | 表の外の引数・`--settings`・`project` を含まない `--setting-sources`・値の抜け・2 個以上か 1 語だけの位置引数・単体でない形・確認を外すモードが、承認にも起動にもならず止まる（TC-05・TC-05b・TC-I813-01） |
| V2 | 2 | 読んで可 | 判定の守りを 1 つずつ外した写しで、対応する確かめが不合格になる（TC-05・TC-05b・TC-I813-01 の FG） |
| V3 | 3 | 読んで可 | 実験役の例と手順書の書き方が、判定を通り、外に出す型の語に当たらない（実験役の例は TC-18。手順書の書き方は読んで確かめる） |

## 計画変更記録
- 2027-01-01 plan-review: 計画書の記載: [実験役の例は `<manual|auto>` のまま・受け入れ条件 1・5 で単体でない形は中で動く・位置引数は 1 個まで・`--setting-sources user --branch-settings` は通る] → 採った方法: 例を `manual` にし `auto` は文で書く。受け入れ条件をイシューの文言に戻し、単体でない形の試しのセッションも止める。英字 1 語の位置引数と併用も止める。失敗の注入を足し、承認を外す判定の 5 点・場所を問わない理由・空文字の扱いを書いた — 理由: 計画レビュー 1 回目の Blocker 1 件・Warning 5 件・Info 3 件への対応。計画レビューのやり直し: 要（判定の形が変わる）
- 2027-01-01 plan-review: 計画書の記載: [`--branch-settings` を入口に足し、中で `--setting-sources user --settings .claude/settings.json` を渡す・`--settings` は BASE と比べて狭める違いだけ通す] → 採った方法: `--branch-settings` を作らず `--setting-sources user,project` を正式な書き方にする。`project` を読まない形と `--settings` はすべて止める。入口は変えない。既存の 2 つのスクリプトの同じずれは別イシュー。受け入れ条件とイシューの写しを直した — 理由: 計画レビュー 2 回目の Blocker を受けた実測で、`--settings` では相対の `denyWrite` の基準がずれると分かった（調査結果 11）。受け入れ条件の変更はユーザーに確かめた。2 回目の High・Warning・Info も、比べの仕組みをなくすか 9・4-2・4-4 に書いて対応した。計画レビューのやり直し: 要（方式・受け入れ条件を変える）
- 2027-01-01 plan-review: 計画書の記載: [FG TC-05b・TC-02 はそのまま・数の確かめは `mcp list`・V3 は TC-18 だけ・R4 は回避] → 採った方法: FG の判定を直し、数の確かめは文 2 つにし、V3 の確かめ方を分け、R4 を受け入れ（#857）に直した。`--settings` をやめる理由の文・ロールバックの手順・イシューの写しの注記も直した — 理由: 計画レビュー 3 回目の Warning 6 件・Info 3 件への対応。計画レビューのやり直し: 不要（方式・範囲・受け入れ条件は変えない）

## レビュー結果
- [20270101_0234 判定: ✅ 完了](../../reviews/I813_plan_review_20270101_0234.md)
- [20270101_0142 判定: 差し戻し（Blocker 1件）](../../reviews/I813_plan_review_20270101_0142.md)
- [20270101_0139 判定: 差し戻し（Blocker 1件）](../../reviews/I813_plan_review_20270101_0139.md)
