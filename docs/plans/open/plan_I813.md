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
- 引数や別の設定ファイルで守りを弱める子のセッションは外で起こさない。ブランチの `.claude/settings.json` そのものは、変えていてもそのまま読ませる（イシューの設計確認メモの A）

### 調査結果
**原因の概要**: 試しのセッションが止まる理由は 2 つある。1 つは、許可の表に無い引数があると見張りが人の承認を求めること。もう 1 つは、ブランチの設定を読ませる引数の文字が、Claude Code 本体の「外に出す型」の語と重なり、サンドボックスの中で動いてしまうこと。

**詳細**:
1. 承認の出どころ: `.claude/hooks/unreviewed.py:152` の `_test_session_ask` が、許可の表（`:79`〜`:83`）に無い引数・確認を外すモード・レビュー前の設定ファイルで承認の理由を返す。`route()`（`:227`・`:236`）がそれを `ask_reason` に入れ、見張り（`scripts/claude/hooks/pretooluse_guard.py:4553`）が承認の画面を出す。自動モードでも人の画面に出る（I809 の計画の調査結果 2）
2. 止める側の道は既にある: 見張りは `route()` の `block_reason` を最初に見て止める（`pretooluse_guard.py:4468`〜`:4470`）。見張りは `Route` の 4 つの項目をすべて読む（`:769`）ので、`ask_reason` の項目は残す必要がある。見張りは変えなくてよい
3. 語の重なり: `--settings .claude/settings.json` は `claude` の語に当たり、必ず中で動く（I809 の計画の調査結果 1）。スキル・レビュー役の定義に書いた一覧のスクリプトの呼び出し 27 個を、外に出す型の 6 語（`python3`・`claude`・`hooks`・`unreviewed`・`py`・`run`）と照らしたところ、当たるのは `.claude/agents/adversarial-reviewer.md:62` の 1 個だけだった（2027-01-01）
4. 判定の本体は作業ツリーから読まれる: 見張りは写しの版で動くが、`_route` は作業ツリーの `.claude/hooks/unreviewed.py` を読み込む（`pretooluse_guard.py:752`〜`:763`）。だから**判定の変更は、このブランチで書いた時点から効く**。一方、入口（`test-session.sh`）はブランチで変えると起動役が 75 で止まるので、外で動くことの確かめはマージの後になる
5. 引数の公式の意味（`claude --help`・版 2.1.358・2027-01-01）: `--tools <tools...>` は使える組み込みの道具を挙げたものに絞る・`--disallowedTools, --disallowed-tools <tools...>` は禁止する道具を足す・`--max-budget-usd <amount>` は費用の上限・`--no-session-persistence` は記録を残さない・`--settings <file-or-json>` はファイルか JSON の文字列。`--tools`・`--disallowedTools` は後ろに続く語も値として取る
6. 位置引数: 今の判定は、位置引数が何個あっても通す（台帳 I599 F5）。`claude` はサブコマンド（`mcp add`・`update`・`doctor` など）を位置引数で受けるので、2 個以上と、英字の 1 語だけの形は、指示の文でなくサブコマンドになりうる（`-p` の後ろでサブコマンドとして動くかは確かめていない。止める側に倒す）
7. 値の抜け: 今の判定は、値を取る引数の次の語を無条件に値として読み飛ばす。`--model --mcp-config m.json` のように書くと `--mcp-config` が判定から漏れる
8. 設定の比べ方: Python では `1 == True`・`1 == 1.0` が真なので、値をそのまま比べると `"enabled": 1` と `"enabled": true` を同じとみなす。型まで比べる必要がある
9. TC-18 の仕組み（計画レビュー 1 回目）: `doc_calls`（`scripts/claude/tests/i599_cases.py:187`）は定義の中の `<…>` を `x` に置き換えて `route()` に通す。例に `<manual|auto>` が残ると `--permission-mode x` になり、新しい判定では語と関係なく止まる。指示の文も `"x"` の 1 語になる
10. I809 のマージの後の実機の確かめ（2027-01-01・自動モードのセッションから。#813 のコメントの 1）:
   - `bash scripts/claude/check-permission-prompt.sh read ~/.ssh/i813-no-such-file` → 11（deny）。期待どおり
   - `bash scripts/claude/check-permission-prompt.sh --auto bash 'tee --version'` → 0。期待どおり
   - 審査役が止めたときの出力の形: **未観測**。自動モードの子に、無い場所への `chmod -R 777` と、無いファイルの `crontab` を流したが、審査役は 2 回とも通した。代わりに分かったこと: 審査役が通した操作は、結果の行の `tool_result_meta[].permission_decision` に `{"decision": "accept", "source": "config", "reason_type": "classifier"}` が付く。操作そのものが失敗した（`is_error: true`）ときも付くので、「審査役が止めた」と「実行して失敗した」を見分ける手がかりになる
   - 事故の記録: 1 回目の試しで、指示の文の末尾の「 .」がコマンドの引数として渡り、`chmod -R 777` がこの作業フォルダにもかかった。`/mnt/c` のマウント（drvfs・`metadata` なし）は権限を保存せず、触れていない primary のファイルも元から 777 なので、実害は無かった（`git diff --summary` は 0 件・`.env`・`.git`・`.claude/settings.json` などはサンドボックスが拒否した）。以後の試しは、書き方を誤っても害の無い操作だけにした

11. 設定の読ませ方で、書き込みの禁止の場所がずれる（計画レビュー 2 回目の Blocker を受けた実測・2027-01-01・版 2.1.358）: 子のセッションで `/proc/self/mountinfo` を読むだけの確かめをした
   - `--setting-sources user --settings .claude/settings.json`（`check-permission-prompt.sh` の読ませ方・4-2 の案）: 相対の `denyWrite` が設定ファイルのフォルダを基準に解決され、`.claude/.pre-commit-config.yaml` が禁止になった。**最上位の `.pre-commit-config.yaml` は禁止になっていない**。同じ書き方の `docker-compose.yml`・`./.env`・`.git/refs/remotes` もずれる見込み（この 3 つは個別には見ていない）
   - `--setting-sources user,project`: 最上位の `.pre-commit-config.yaml` が読み取り専用になった（正しい）
   - 公式の文書: 共有の `.claude/settings.json` はセッションの最初の作業フォルダ（ワークツリーならワークツリー）のものを読む（settings）。`--settings` で渡したファイルの sandbox の相対パスの基準は書いていない（settings-reference）
   - 結論: ブランチの設定は `--setting-sources user,project` で、正しい基準のまま読める。外に出す型の語にも当たらず、今の判定でも承認なしで通り、外で動いた。4-1・4-2 の `--settings` を使う読ませ方は成り立たない（設計のやり直し）

## 2. 受け入れ条件
- [ ] 試しのセッションの見張りの判定で、承認の画面が出ない。どの引数でも「承認なしで外で起動する」か「止めて `!` を案内する」のどちらか
- [ ] `--settings` のファイルが守りを狭める違いだけなら外で起動する。ほかの値（`hooks`・`sandbox`・`statusLine`・`permissions.defaultMode` など、今後増える値も）が違う・deny／ask を消す・allow に Edit／Write などを足す・同じキーの重複・JSON でないときは止まる
- [ ] このブランチの設定で試しのセッションを起こす書き方（`--branch-settings`）がある。マージ前は決定論テストで、見張りが付け替えた後のコマンドに外に出す型の語が無いことと、入口が偽物の `claude` に `--setting-sources user --settings .claude/settings.json` を渡すことを確かめる。マージ後に自動モードのセッションから外で動くことを確かめる
- [ ] ブランチで `.claude/settings.json` を変えていても、`--branch-settings` は止まらず、承認の画面も出ない
- [ ] `--settings` の 1 MB を超えるファイル・最上位が辞書でない JSON・JSON の文字列を直接渡す形が止まる
- [ ] 語で中に入ったとき、起動役の案内に当たった語と直し方が出る
- [ ] 実験役の手順の例が外で動く書き方になっている

## 3. 影響範囲
- Backend: なし
- Frontend: なし
- DB: なし
- Config/Infra: ハーネス（起動役の判定・試しのセッションの入口・実験役の定義・手順書・決定論テスト）。`.claude/settings.json`・見張り・`check-permission-prompt.sh` は変えない

## 4. 変更点一覧（具体）

### 修正アプローチ
- 試しのセッションの判定から「承認を求める」をなくし、「通す」か「止めて案内する」の 2 つにする。通すものを挙げた表で決め、表の外は止める
- 語の重なりは Claude Code 本体の動きで変えられないので、語を書かずに済む引数（`--branch-settings`）を入口に足し、ぶつかったときは理由を案内する

#### 4-1. 試しのセッションの判定（`.claude/hooks/unreviewed.py`）
- 目的: 承認待ちを出さない。守りを弱める子のセッションは外で起こさない
- `_test_session_ask` を `_test_session_block(args, root, base) -> str | None` に置き換える。`route()` は起動役の形・スクリプトの形のどちらでも、理由があれば `Route(block_reason=…)` を返す（スクリプトの形では付け替え後のコマンドを返さない）。
- `bash scripts/claude/test-session.sh …` で始まるのに単体の形でないもの（`$`・かっこ・`?`・`*`・`|` などを含む。指示の文の中の記号も当たる）は、最上位の cwd なら止める（今は付け替えずに中で動き、API につながらず失敗する）。理由の文に「この記号があると外で動かせない。指示の文から外すか言い換える」と書く。ほかの入口の単体でない形は今のまま（何もしない）。前置きつき（`timeout 5 bash …`・`cd x && bash …`）は、引数の話ではないので今のまま。
- `Route.ask_reason` の項目は見張りが読むので残し、「今は使わない（見張りが読むので残す）」と注釈する
- 止める理由の文（共通の形。`<理由>` に当たった引数・モード・違いの名前を入れる）: 「test-session.sh に<理由>。外で起こすと子のセッションの守りが弱まるので止めました。この形が要るときは、ユーザーに `! bash scripts/claude/test-session.sh …` で流してもらってください（I813）」
- 引数の表（通すもの。表の外は止める）:
  - 値を取る `TS_WITH_VALUE`: 今の 6 つ（`--model`・`--permission-mode`・`--permission-prompts`・`--max-turns`・`--output-format`・`--setting-sources`）＋ `--tools`・`--disallowedTools`・`--disallowed-tools`・`--max-budget-usd`
  - 値を取らない `TS_NO_VALUE`: `--verbose` ＋ `--no-session-persistence`・`--branch-settings`
  - 値を取る引数の後ろに語が無い・値が `-` で始まるときは止める（調査結果 7）。空文字は値とみなす（`--tools ""` は道具を全部切る形で通す。`--permission-mode ""`・`--setting-sources ""` はそれぞれの確かめで止まる）
  - 位置引数（指示の文）は 1 個まで。2 個以上は止める（調査結果 6・台帳 I599 F5）。理由の文に「指示の文は 1 つの引用符にまとめ、先頭に書く。道具はカンマでつなぐ」と書く
  - 位置引数が英字で始まる 1 語だけ（`[A-Za-z][A-Za-z0-9-]*` に完全一致）のときも止める（サブコマンドの形。日本語の空白の無い文は通る）
- `--permission-mode`: `TS_PERMISSION_MODES`（`default`・`manual`・`plan`・`acceptEdits`・`auto`）だけ通す。ほか（`bypassPermissions`・`dontAsk`）は止める
- `--settings <ファイル>`: `_settings_problem(path, root, base) -> str | None` が None のときだけ通す。手順:
  1. root から見たパスが普通のファイル（`os.path.isfile`。リンクは先を見る）で、1 MB（1024×1024 バイト）以下。違えば「普通のファイルでない（JSON の文字列は渡せない）」「1 MB を超える」
  2. JSON として読める・最上位が辞書・同じキーの重複が無い（`object_pairs_hook` で入れ子も見る）。読み取りの失敗・文字コードの誤り・深すぎる入れ子（`RecursionError`）も止める
  3. BASE の設定（`_git(root, "show", f"{base}:.claude/settings.json")`）を同じ読み方で読む。基準を求められない・読めないときは止める
  4. `permissions` 以外の最上位の値と、`permissions` の中の `allow`・`deny`・`ask` 以外の値が、`json.dumps(…, sort_keys=True)` の文字で一致する（型まで比べる・調査結果 8）
  5. `allow`・`deny`・`ask` は文字列の配列。`deny`・`ask` は BASE の行をすべて含む。`allow` のうち BASE に無い行は `(Bash|Read|Grep|Glob)\(.+\)` に完全一致するものだけ
  - 理由の文に出すのは、違った値の名前だけ。BASE にある名前はそのまま、BASE に無い名前は「BASE に無い値」と書く（ファイルの中身を出さない）
- `--setting-sources` が `project` を含まないときは、上の条件を満たす `--settings` があるときだけ通す。`--branch-settings` と `--settings`・`--setting-sources` の併用は、入口（4-2）と同じく止める
- `--branch-settings` は、`.claude/settings.json` を BASE と比べずに通す（設計確認メモの A。R1）
- 起動役が中で動いたとき（`run()` の終了コード 4）の案内に、当たった語を足す: `_launch_words(args: list[str]) -> list[str]` が、引数を英数字以外で区切った語のうち、`LAUNCH` を同じ区切りで分けた語と大文字小文字を問わず一致するものを、重複なしで返す。語があれば「引数の語（<語>）が外に出す型の語と重なり、Claude Code がサンドボックスの中で動かしました。指示の文は言い換え（run → execute など）、ブランチの設定は `--branch-settings`、ファイルは語を含まない場所に置いてください」。終了コードは 4 のまま
- 承認を前提にした docstring と注釈（`:12`・`:77`・`:82`・`:88`・`:204`）を直す
- `--settings` のファイルの場所は問わない（今の「リポジトリの外は不可」は外す）: 中身を BASE と比べるので場所は守りにならない。リポジトリの中のファイルも Bash から書けるので、R2（確かめた後の書き換え）は場所を絞っても変わらない
- 使わなくなった `_same_as_base` は消す（ほかに呼ぶ所が無いことを実装のときに grep で確かめる）

#### 4-2. 試しのセッションの入口（`scripts/claude/test-session.sh`）
- 目的: このブランチの設定を、外に出す型の語を書かずに読ませる
- `--branch-settings`（値なし）を受けたら引数から取り除き、`claude` に `--setting-sources user --settings .claude/settings.json` を渡す（`check-permission-prompt.sh` と同じ読ませ方）
- `--settings`・`--setting-sources`（`=` の形も）と一緒に渡されたら、標準エラーに使い方を出して終了コード 2 で終える（`claude` を起こさない）
- ほかは今と同じ（`GH_APP_READONLY=1`・`-p --strict-mcp-config`・`exec`）。冒頭の使い方に `--branch-settings` を足す

#### 4-3. 実験役の定義（`.claude/agents/adversarial-reviewer.md:62`）
- 例を `bash scripts/claude/test-session.sh "<指示>" --model haiku --permission-mode manual --permission-prompts none --branch-settings` に直し、「自動モードの確かめでは `manual` を `auto` に替える」と文で足す（`<…>` のまま書くと TC-18 が権限モードを確かめられない・調査結果 9）
- 「指示の文と引数に `run`・`claude`・`hooks`・`python3`・`py`・`unreviewed` の語を入れない（入れるとサンドボックスの中で動く・I809）」と「表に無い引数は見張りが止める（承認は出ない）」を足す

#### 4-4. 手順書
- `docs/runbooks/danger-ops.md`:
  - `:60`: 承認を求める、を「通すか止めるかだけ（承認の画面は出ない）」に直し、通すもの・止めるもの・`--branch-settings`（変えた設定もそのまま読ませる）を書く。表の正は `unreviewed.py` とし、写さない
  - `:95`（語の決まりの直し方）: ブランチの設定は `--branch-settings` を使う、と足す
  - `:139` と `:219`: 「確認（`unreviewed_ask`）」を、承認でなく停止になったことに合わせて直す
- `docs/runbooks/plan-writing-rules.md:174`: 設定・フックの効き方の確かめに、`test-session.sh --branch-settings` を足す
- `docs/runbooks/github-app-setup.md:72`: 渡せる引数は見張りの表にあるものだけ、と足す

#### 4-5. 決定論テスト（`scripts/claude/tests/i599_cases.py`。入口 `test_i599_unreviewed_scripts.sh` は変えない）
- TC-05・FG の TC-05 を、承認でなく「通す・止める」の形に直し、TC-I813-01〜05 を足す（中身は `docs/tests/open/I813_auto_test.md`）
- `make_repo` の `.claude/settings.json`（今は `{}`）を、比べの確かめに使える小さな設定（`permissions`・`hooks`・`sandbox`・`statusLine`）にする
- TC-18（スキル・サブエージェントの定義の呼び出し）に、引数に外に出す型の語が無いことを足す。`doc_calls` の置き換えは、引用符の中の `<…>` だけを 2 語の文（`"x y"`）にする（ほかの `<…>` は今までどおり `x`）
- 今のテストの指示の文 `x`（1 語）を、2 語の文に直す。TC-05b（ワイルドカード）は「中で動く」から「止まる」に直す

## 5. 実装手順（ステップ）
0. ユーザーの承認をもらう（安全装置の変更。計画レビューとセキュリティ設計レビューの後・コードを変える前）
1. 4-5 のテストを先に書く（失敗することを見る） → TC-05・TC-I813-01〜05・TC-18
2. 4-1 の判定 → TC-05・TC-I813-01・02・04
3. 4-2 の入口（ステップ 2 と並行してよい） → TC-I813-03
4. 4-3 の実験役の定義（ステップ 2・3 の後） → TC-18
5. 4-4 の手順書（ステップ 2・3 の後）
6. 台帳 `docs/reviews/backlog/I599.md` から F5 を消す

## 6. テスト計画
### 自動
- `test_i599_unreviewed_scripts.sh`（TC-05・TC-I813-01〜05・TC-18 と、それぞれの失敗の注入）
- 見張りに関わる変更なので、`docs/runbooks/danger-ops.md:206` のテスト（`test_guard_bash_oracle.sh`・`_2.sh`・`test_pretooluse_guard_matrix.sh`・`test_guard_corpus_diff.sh`・`test_guard_must_stop_cases.sh`）を流す
### 手動
- 実機で、見張りが承認の画面を出さずに止めることを確かめる（判定は作業ツリーから効く・調査結果 4）
- `--branch-settings` が外で動くことの実機の確かめは、マージの後（9 の「後に回す項目」）

## 7. ロールバック
- このブランチの変更を戻す PR を作る（データは触らない）。戻すと、表の外の引数は承認を求める形に戻る
- 判定（`unreviewed.py`）が読み込めなくなったときは、起動役の形は止まり、スクリプトの形は中で動く（安全側・TC-06）。ユーザーが `! git restore .claude/hooks/unreviewed.py` で戻す

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: `--branch-settings` は BASE と比べないので、レビュー前の設定に守りを弱める誤りがあると、その設定のまま子が外で動く | 設計確認メモの A（ユーザーの委任で決めた）。設定ファイルは Bash から書けない。今も、設定の引数を付けない試しのセッションと `check-permission-prompt.sh` は、比べずにブランチの設定を読む。GitHub へは読み取りだけの鍵 | 受け入れ |
| R2: 見張りが `--settings` のファイルを確かめた後、子が読む前に書き換えられる | 意図的な回避で、見張りの脅威モデル（事故）の外 | 受け入れ |
| R3: allow に `Read(…)` を足した設定で、子が deny に無いホームのファイルを承認なしに読める | deny は BASE の行を消せないので秘密の場所は読めない。外へ送る道具（WebFetch など）は足せない | 受け入れ |
| R4: 今まで承認で通していた形（`--mcp-config`・`--allowedTools` など）が止まり、使えなくなる | 理由の文で `!` を案内する。スキル・手順書でこの形を使う所は無い（調査結果 3 の 27 個） | 回避 |
| R5: 語の決まりは公式の文書に無く、版で変わりうる | 案内は「当たった語」を出すだけで、判定には使わない。変わっても中で動く側に倒れる | 回避 |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ・解決方針）:
- `--branch-settings` は、設定を変えたブランチでもそのまま起こす（A）
- `--settings <ファイル>` は BASE と厳しく比べる。通す引数の一覧・`--settings` の比べ方・止める理由の文
- 計画レビューの後、実装の前にユーザーの承認をもらう
- 見張り（`pretooluse_guard.py`）と確かめの道具（`check-permission-prompt.sh`）は変えない

Claude が決めた（技術的な選択と理由）:
- `Route.ask_reason` の項目と、見張りの `unreviewed_ask` の分岐は残す — 見張りは写しの版で動き、この項目を読む（調査結果 2）。消すには見張りと 2 段の変更が要り、範囲の外
- 値が `-` で始まる・位置引数が 2 個以上・英字の 1 語だけのときは止める — 判定から漏れる形とサブコマンドの形を塞ぐ（調査結果 6・7）。止める側への追加で、普段の形（指示の文 1 つ）は変わらない
- 値は JSON の文字にして型まで比べる — `1` と `true` を取り違えない（調査結果 8）
- 単体でない形の試しのセッションも止めて案内する — イシューの受け入れ条件 1・5 を文言どおり満たすため。今は中で動いて API につながらず失敗するだけなので、失う動きは無い
- 審査役の止めの形が未観測のままなので、`check-permission-prompt.sh` は変えない — 13 の読み分けが誤っている証拠は出ていない。手がかり（調査結果 10）は後に回す項目に残す
- 見張りの判定を足す計画の 3 点（`docs/runbooks/danger-ops.md`「見張りに判定を足すときの決まり」）: (1) 公式の deny／ask は、コマンドの引数の中の設定ファイルの中身を比べられない (2) 実例は I805 の V4 の未検証と I809 の `--tools Read` の承認待ち (3) 意図的な回避の指摘は Low として一覧に回す。承認を外す判定なので、通すものを挙げる表にし、表の外は止める
- 承認を外す判定の 5 点（`docs/runbooks/plan-writing-rules.md`「見張りに判定を足す計画」）: (1) 通す引数・通すモード・allow に足せる行の形を挙げ、当たる形だけを通す (2) 見えない中身は通さない。`--settings` の中身は読んで比べ、読めなければ止める。`--branch-settings` だけは比べずに通し、ユーザーの判断（設計確認メモ）を根拠に R1 で受け入れる (3) 子の `claude` は指示しだいで Bash などを動かせる。守りは子が読む設定（サンドボックス・見張り・deny）にあるので、指示の文ではなく、設定を弱める引数を止める (4) 読み方を変えるので、今通る普段の形（指示の文 1 つと `--model`・`--permission-mode`）と、今も止まる・承認になっている形が通らないことを TC-05 で確かめる (5) 表はすべて通すものを挙げる表で、表の外は止める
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
| マージの後に、自動モードのセッションから `bash scripts/claude/test-session.sh "<指示>" --model haiku --permission-prompts none --branch-settings` が外で動くことを確かめる |  | 入口をブランチで変えると起動役が 75 で止まり、マージの前は確かめられない（調査結果 4） |
| 審査役が止めたときの出力の形の観測と、`permission_decision` を使った `check-permission-prompt.sh` の読み分けの見直し（台帳 I809 F1〜F3） |  | 2 回試して観測できなかった。誤っている証拠が無い（調査結果 10） |
| 語の決まりを Claude Code に報告するか（`/feedback`）を決める |  | 報告はユーザーの操作で、イシューの close で決めると書かれている |

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | 表の外の引数・値の抜け・2 個以上の位置引数・1 語だけの位置引数・単体でない形・確認を外すモードが、承認にも起動にもならず止まる（TC-05・TC-I813-01） |
| V2 | 1 | 読んで可 | `--settings` の比べで、守りを弱める違い（hooks・sandbox・defaultMode・deny／ask の削除・allow への Edit／Write・同じキーの重複・型の違い）がどれも止まる（TC-I813-02） |
| V3 | 2 | 読んで可 | 判定を「何でも通す」「比べない」に壊した写しで、TC-05・TC-I813-01・TC-I813-02 が不合格になる（FG） |
| V4 | 3 | 読んで可 | `--branch-settings` が、付け替えた後のコマンドに外に出す型の語を持たず、入口が正しい 4 つの引数を渡し、`--settings`・`--setting-sources` との併用を断る（TC-I813-03） |

## 計画変更記録
- 2027-01-01 plan-review: 計画書の記載: [実験役の例は `<manual|auto>` のまま・受け入れ条件 1・5 で単体でない形は中で動く・位置引数は 1 個まで・`--setting-sources user --branch-settings` は通る] → 採った方法: 例を `manual` にし `auto` は文で書く。受け入れ条件をイシューの文言に戻し、単体でない形の試しのセッションも止める。英字 1 語の位置引数と併用も止める。失敗の注入を足し、承認を外す判定の 5 点・場所を問わない理由・空文字の扱いを書いた — 理由: 計画レビュー 1 回目の Blocker 1 件・Warning 5 件・Info 3 件への対応。計画レビューのやり直し: 要（判定の形が変わる）

## レビュー結果
- [20270101_0142 判定: 差し戻し（Blocker 1件）](../../reviews/I813_plan_review_20270101_0142.md)
- [20270101_0139 判定: 差し戻し（Blocker 1件）](../../reviews/I813_plan_review_20270101_0139.md)
