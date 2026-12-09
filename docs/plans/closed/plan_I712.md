# I712 計画書: 外で動く gh の呼び出しを許す形の一覧で守る（あわせて命令の位置の読み違い F12〜F17 を直す）

## 基本情報
- **計画書ID**: plan_I712
- **関連イシュー**: #712
- **Draft PR**: #723
- **作成根拠資料**: docs/issues/open/I712.md（起点イシュー・GitHub #712 の本文の写し）
- **実装後評価**: docs/reviews/open/I712_review.md
- **作成日**: 2026-12-09

## 1. 背景/目的
- gh は `.claude/settings.json` の `sandbox.excludedCommands`（`gh *`）でサンドボックスの外で動く。I600・I710 は外で動く git・docker を「許す形の一覧」で守ったが、gh は I430 の節（fork の PR の取り込みは `deny`、マージ・承認は GitHub）のほかは形を見ていない
- 目的: 外で動く gh で、外のコマンド・取り込んだコードを動かす・読み取り禁止のファイルを GitHub に出す・作業ツリーを外で書き換える形を、I710 と同じ「許す形の一覧」で止める。あわせて、I710 のレビューの残り F12〜F17（見張りが命令の位置の語を読み違え、git・docker の呼び出しや環境変数の設定を見落とす）を、命令の位置の読み方を 1 か所にまとめて閉じる

### 調査結果
**原因の概要**: 見張りは gh を「名前」だけで外に出していて、gh が設定ファイル（別名・拡張・ブラウザ）を読んで別のコマンドを動かすことを見ていなかった。また、見張りが命令の頭を読むとき、頭の前に来うる書き方（先頭の振り向け・`coproc`・`NAME+=`・空白の入った関数の定義・`$'…'` で綴った名前・`builtin export`）を知らず、後ろの git を見落としていた。

**詳細**:
1. **I710 のマージの後の実測**（2026-12-09・このセッション。見張りの写しは I710 のマージの後の版。イシューのコメントの手順 1〜4）:
   - 手順 1（一覧の外の形が止まる）: `git log HEAD{--output=x,}`（ブレース展開・F5）・`git checkout HEAD -- .`（作業ツリーの最上位）・`export GIT_DIR=x; git status`（前の区間の環境変数・F6）・`git co main`（一覧に無いサブコマンド）は、すべて見張りが止め、標準エラーに I710 の理由が出た。承認の画面は出なかった。対照の `git log --output=docs/x -1 HEAD` は通った（作ったファイルは消した）
   - 手順 2（普段の形が通る）: `git status`・`git log --oneline -5 2>&1`・`git diff HEAD &>/dev/null`・`git add docs/x`（後で `git restore --staged` で戻した）・`git commit -m '...'`（単体）・`git push -u origin <ブランチ>`（単体）・`docker compose ps` は、すべて通った
   - 手順 4（ESLint のフック）: `frontend/src` を変えないコミット 2 回（イシューの写し・Draft PR の番号）で「ESLint...(no files to check)Skipped」になり、コミットが通った
   - 手順 3（`bash scripts/claude/code-review.sh` が今までどおり動く）は review-gate の 1 回目で確かめる（manual_test No.3）
   - NG は無い（「I710 の実測の NG」として先に直すものは無い）
2. **gh の危ない形のスパイク**（スクラッチパッド `spike_gh.sh`・2026-12-09。`GH_CONFIG_DIR`・`XDG_DATA_HOME` を一時フォルダにした `/usr/bin/gh` 2.88.1・サンドボックスの中・通信なし。gh の動きはサンドボックスの中と外で同じで、外で動くかは `excludedCommands` で決まる）:
   | 形 | 結果 |
   |---|---|
   | `gh alias set --shell zz 'touch …'` の後の `gh zz` | **動いた**（別名がシェルのコマンドを外で動かす） |
   | `gh alias set yy '!touch …'` の後の `gh yy` | **動いた**（`!` で始まる別名も同じ） |
   | `gh alias set pv 'pr checkout'` | **書けた**（`deny` の `gh pr checkout *` を別名で越えられる） |
   | `gh alias import <ファイル>` の後の別名 | **動いた**（ファイルから別名を書く） |
   | `gh extension install .`（手元のフォルダ）の後の `gh hello` | **動いた**（取り込んだコードを外で動かす） |
   | `gh config set browser 'touch …'` の後の `gh browse`・`gh repo view o/r --web` | **動いた**（ブラウザの設定のコマンドを外で動かす） |
   | `gh config set pager …`・`gh config set editor …` の後の `gh alias list`・`gh config edit` | 動かなかった（端末でない出力では表示用・編集用のプログラムを使わない。Bash ツールの出力は端末でない） |
   | `gh config set http_unix_socket <パス>` | 書けた（通信の行き先を差し替える。コマンドは動かない） |
   - 本物の設定 `~/.config/gh/config.yml` は、サンドボックスの中からは書けない（`sandbox.filesystem` の書ける場所に無い）が、外で動く gh 自身は書ける。一度書くと、その後の普段の `gh …` の呼び出しのたびに外で効く（セッションをまたいで残る）
3. **前置きの代入つきの gh は中で動く**（2026-12-09 実測）: `GH_APP_READONLY=1 gh api user --jq .login` は、GitHub App の鍵（`denyRead`）を読めず「gh-app-token: 鍵を受け取れませんでした」で失敗した。`docs/runbooks/danger-ops.md`「外に出すコマンドの書き方」のとおり、前置きの代入・振り向け・`$(…)`・gh 以外とのつなぎがあると呼び出し全体が中で動く。だから、外で動くのは「gh を単体で（git・gh・docker どうしのつなぎは可）流す形」の引数だけ。ただし I710 と同じく、外か中かを読み分けず全部の gh を一覧に照らす（読み分けの読み違いで判定が飛ぶ道を作らない・plan_I710.md 4-1）
4. **外で動く gh のほかの道**（`gh <サブコマンド> --help`・gh 2.88.1 で確かめた。通信が要るので実行はしない）:
   - 読み取り禁止の迂回（GitHub に出す）: `--body-file`・`-F`（issue・pr の create・edit・comment・review・merge）、`gh api` の `-F key=@<パス>`・`--input <パス>`、`gh gist create <ファイル>`・`gh release upload` は、外で動くのでサンドボックスの読み取り禁止（`.env`・`~/.config/github-app` の鍵）の外のファイルを読み、公開リポジトリのイシュー・PR に書ける（I710 4-2b D1 と同じ形）
   - 作業ツリー・開発機を外で書き換える: `gh pr merge -d`/`--delete-branch`・`gh pr close -d`（手元のブランチの削除と切り替え＝外で動く git）・`gh pr checkout`・`gh repo clone`・`gh repo sync`・`gh repo set-default`（`.git/config` を書く）・`gh run download`・`gh release download`・`gh issue develop --checkout`
   - 通信の行き先を変える: `gh api` の位置引数の URL（`https://…`）・`--hostname`。外で動く gh はサンドボックスの通信の制限（`allowedDomains: []`）の外で動く
   - 鍵を出す: `gh auth token`・`gh auth status -t`/`--show-token` は今も見張りの確認（`_cmd_external`・`pretooluse_guard.py:3320`）。`gh api --verbose` は要求の見出しを出す
5. **普段の gh の使い方**（2026-12-09・corpus のキャッシュ 20,415 件。区切りごとに gh が先頭の区間 1,533 件を数えた）: `issue view`（`--json`・`--jq`・`-q`・`--template`・`--repo`・`--comments`）・`issue create`（`--title`・`--label`・`--body-file`）・`issue edit`（`--body-file`・`--title`）・`issue list`（`--state`・`--json`・`--search`・`--limit`・`--label`）・`issue comment`（`--body-file`・`--body`・`--edit-last`）・`issue close`（`--comment`・`--reason`）・`issue reopen`・`pr view`・`pr ready`（`--undo`）・`pr checks`（`--watch`・`--interval`・`--json`）・`pr create`（`--base`・`--title`・`--body-file`・`--head`・`--draft`）・`pr edit`（`--body-file`・`--base`・`--title`・`--add-label`・`--remove-label`）・`pr review`（`--comment`・`--body-file`・`--body`・`--request-changes`・`--approve`）・`pr list`・`pr merge`（`--squash`・`--merge`・`--subject`・`--body`）・`pr diff`（`--patch`・`--name-only`）・`pr comment`・`pr close`・`pr update-branch`・`run list`（`--limit`・`--json`・`--branch`・`--workflow`・`--status`）・`run view`（`--job`・`--log`・`--log-failed`・`--json`）・`run watch`（`--exit-status`・`--interval`）・`run rerun`（`--failed`）・`api`（`--jq`・`-q`・`-X`・`-f`・`-i`・`--paginate`・`-H`）・`label list`/`create`/`edit`・`repo view`・`search issues`・`auth status`・`secret list`・`alias list`・`--version`。危ない候補（`alias set`・`alias import`・`extension`・`config set`・`browse`・`--web`）は 0 件。`--delete-branch` は 3 件（`pr merge` 2・`pr close` 1）。前置きの代入は `GH_APP_READONLY`（6）・`GH_TOKEN`（4）・`GH_APP_DISABLE`（1）。`--body-file` の値はスクラッチパッド（`/tmp/claude-1000/…`）か作業ツリーの `docs/`
6. **新しく止まる量の見込み**（AC5）: 5 の使い方はほぼすべて一覧に入る。新しく止まるのは、前置きの代入つき（約 11 件・どれも中で動いて鍵が読めない形）・`--delete-branch`（3 件）・`gh co`／`gh pr checkout`（今も `deny` で止まるが見張りの差では新しく数える）・振り向けの行き先が変数（`> $D/x`）・テストの試しの文字列の gh、で 100 件未満の見込み（上限は記録の 1%＝約 204 件）。F12〜F17 の直しで新しく止まる普段の形は、命令の位置に `coproc`・`$'…'`・`+=` を書く形で、ほぼ無い見込み。実装ステップ 1 で本番と同じ数え方（`guard_corpus_diff.py`）で測る
7. **F12〜F17 の再現**（2026-12-09・今の見張りを `importlib` で読み `_allow_reasons` を呼んだ。どれも止める理由が空＝通る）:
   | 指摘 | 入力 | `_segments_ops` の読み | 見落とす理由 |
   |---|---|---|---|
   | F12 | `f () { git -c a=b status; }` | `['f', '()', '{', 'git', …]` | `_i710_raw_marks` の関数の定義の確かめ（`pretooluse_guard.py:932`）が「語の直後の `(`」だけを見る。区間の頭の `f` を命令と読み、後ろの `{ git` を見ない |
   | F13 | `$'\x67it' -c a=b status` | `['$\\x67it', …]` | 入口（`_allow_reasons`・1794 行）が字に `git` を含まないと何も見ない。`_i710_raw_marks` は `$'…'` の中の `\x67` を字に戻さない |
   | F14 | `builtin export GIT_DIR=x; git status`・`eval export GIT_DIR=x; git status`・`>/dev/null export GIT_DIR=x; git status` | `['builtin', 'export', …]` | `_i710_env_set`（963 行）が区間の先頭の語しか見ない |
   | F15 | `GIT_DIR+=x git status` | `['GIT_DIR+=x', 'git', …]` | `_ENV_ASSIGN_RE`（1876 行・`=` だけ）が `+=` を代入と読まず、`GIT_DIR+=x` を命令の頭と読む |
   | F16 | `>/dev/null git -c a=b status`・`> /dev/null git -c a=b status` | `['>/dev/null', 'git', …]`・`['>', '/dev/null', 'git', …]` | 命令の頭の前の振り向けを外さず、`>/dev/null` を命令の頭と読む（`_allow_reasons`・1833 行） |
   | F17 | `coproc git -c a=b status`・`coproc N { git -c a=b status; }` | `['coproc', 'git', …]` | `coproc` が `_I710_SHELL_WORDS`・`_I710_WRAPPERS` のどちらにも無い |
   - 同じ系統: どれも「命令の位置（区間の頭）に、命令の前に来うるもの」を見張りが知らない。命令の位置の読み方が `_allow_reasons`（区間の頭を外すループ・1812〜1834 行）・`_i710_raw_marks`（`head` の切り替え・897 行）・`_i710_env_set`（963 行）の 3 か所に分かれ、それぞれが別の語の表を持っている（I710 の retro の同梱コメント 2）
8. **公式の仕組みで表せないか（`docs/runbooks/danger-ops.md`「見張りに判定を足すときの決まり」1）**: `.claude/settings.json` の `deny` に `Bash(gh alias *)`・`Bash(gh extension *)`・`Bash(gh config set *)` などを足す案は、前方一致の文字の照合で、(a) `--body-file .env` のような値のファイルの確かめ（読み取り禁止の迂回）を表せない (b) `-w`/`--web`・`-d`/`--delete-branch` のようにオプションの位置と書き方（まとめた短い形・`=`）が変わる形を表せない (c) 別名の中身（`gh alias set pv 'pr checkout'` の後の `gh pv`）を読めない。`excludedCommands` から gh を外すと、中では鍵が読めず gh が動かない（I430・調査結果 3）。GitHub の権限は GitHub の操作を守るが、開発機の中で動いたコマンドは止めない。だから見張りで判定する（今ある `deny` の `gh pr checkout *`・`gh co *` は残す）
9. **事故の例（同 2）**: gh の別名・拡張での事故は記録に無い。実際に起きた近い例は、外で動く gh が手元の git を動かした `gh pr close 306 --delete-branch`（I178・作業記録）と、I619 の前置きつきの docker（2026-11-25・#600 のコメント。外で動く道具の普段と違う形が実際に使われた例）。判定を足す根拠は、このイシュー（grill-me で確定・ユーザーが BP 任せと回答）と `docs/runbooks/plan-writing-rules.md`「見張りに判定を足す計画」の方式の選び方（GitHub から復旧できない対象〔開発機で外で動くコマンド〕は許す形の一覧にする・I710）。レビューの「この書き方でもすり抜けられる」形（同 3）は、一覧に切り替えれば列挙が要らなくなる
10. **I710 の判定の仕組み**（`pretooluse_guard.py:768-1857`）: `_allow_reasons` が `_segments_ops` の区間ごとに頭を読み、`_i710_git`・`_i710_compose`・`_i710_docker` に渡す。オプションの照らし方は `_i710_parse`（完全一致・まとめた短い形・値の取り方）、値のファイルの確かめは `_i710_out_bad`（作業ツリーか一時フォルダの中・読み込みは秘密のパスでない・D1）、振り向けは `_i710_reds_bad`、位置引数の変数は `_i710_pos_common`。gh はこれらをそのまま使える。止めたときの文は `main()`（3968〜3975 行）
11. **環境の前提**: 道具は python3・bash・gh（2.88.1・`/usr/bin/gh`。入口は `~/.local/bin/gh`）だけで、既に使っている。新しい道具は無い。CI には gh が無くてよい（テストは見張りを別のプロセスで呼ぶだけで gh を動かさない）
12. **AC5 の数え方**: `guard_corpus_diff.py` は「変更前の見張り（このブランチが develop から分かれた点＝ I710 のマージの後の版）」と「作業ツリーの見張り」の差を数える（`--rebuild` は `$TMPDIR` に書ける・I710 4-8）

## 2. 受け入れ条件
- [ ] AC1: I710 のマージの後の実測（イシューのコメントの手順 1〜4）の結果が記録に残る（調査結果 1・manual_test No.1〜3）。NG が無い
- [ ] AC2: 外でコマンド・設定・コードを動かせる gh の形の実測結果（動かせた形・動かせなかった形）が計画（調査結果 2〜4）と `docs/runbooks/danger-ops.md` に記録される
- [ ] AC3: gh のコマンド（呼び出しの中のどの位置でも。前置きの代入・包みの語・かっこ・シェルの書き方の語の後ろを含む）は、許す形の一覧（サブコマンドごとのオプションと位置引数・値の形）に当たるときだけ見張りを通る。一覧に無いサブコマンド（`alias set`・`alias import`・`extension`・`config set`・`browse`・別名・拡張の名前）・オプション（`--web`・`--delete-branch`・`--hostname`・`--editor` など）・略した書き方・変数で中身が決まる位置引数・前置きの代入・包みの語は、理由と「値をそのまま書く・単体で流す・それでも要るときは人が `!`」の案内つきで止まる。`DANGER_OK=1` を付けても通らない
- [ ] AC4: 一覧に入れた gh の形でも、外で動く gh が読み取り禁止のファイル（`.env`・`~/.config/github-app` など）・作業ツリーと一時フォルダの外のファイルを読む値（`--body-file`・`-F`・`api` の `-F key=@…`・`--input`）と、外の行き先への通信（`api` の位置引数の URL・`--hostname`）と、外で動く gh の環境変数（App の鍵 `GH_TOKEN`）を出す `--jq` の式（`env`・`$ENV`）と、作業フォルダが入れ子・別の場所のリポジトリのときの gh（gh が外で動かす git がそのリポジトリの設定を読む）は止まる。普段の値（スクラッチパッド・作業ツリーの `docs/` のファイル・普段の `--jq` の式）は通る
- [ ] AC5: 過去の作業コマンド（corpus）で新しく止まる数が記録の 1% 以内で、新しく止まる数と内訳（gh の一覧・AC4 の値と行き先の確かめ・F12〜F17 の直しを分けて）が記録に残る
- [ ] AC6: F12〜F17 の各形（`f () { git -c a=b status; }`・`$'\x67it' -c a=b status`・`builtin export GIT_DIR=x; git status`／`command export GIT_DIR=x; git status`／`eval export GIT_DIR=x; git status`／`>/dev/null export GIT_DIR=x; git status`・`GIT_DIR+=x git status`・`>/dev/null git -c a=b status`・`coproc git -c a=b status`）が止まる。同じ形の gh（`>/dev/null gh alias set x y` など）も止まる
- [ ] AC7: 今まで止まっていた形（`guard_must_stop_cases.txt` の全行）は、変更の後も止まる。gh の確認（`gh auth token`・`gh auth status -t`）と git・docker の危険操作の承認（`DANGER_OK=1`）は今までどおり確認に進む

## 3. 影響範囲
- Backend: なし
- Frontend: なし
- DB: なし
- Config/Infra:
  - 見張り `scripts/claude/hooks/pretooluse_guard.py`（安全装置・マージの後に効く）
  - テスト `scripts/claude/tests/`（新しい `i712_cases.py` と入口 `test_i712_guard_gh.sh`・`guard_must_stop_cases.txt`・既存の見張りのテストの期待の直し）
  - 手順書 `docs/runbooks/danger-ops.md`
  - 台帳の残りの一覧 `docs/reviews/backlog/I600.md`・`docs/reviews/backlog/I444.md`（I710 で直った行を消す・9）
  - `.claude/settings.json` は変えない（9）
  - ひな形: 決まりの変更は無い（手順書の説明を gh に広げるだけ）ので直さない

## 4. 変更点一覧（具体）

### 修正アプローチ
- I710 の「git・docker のコマンドはすべて、許す形の一覧に照らす」を gh に広げる。gh の語（basename が `gh`）を含む区間は、外で動くか中で動くかを読み分けず、すべて新しい一覧 `_GH_ALLOW` に照らす（調査結果 3。判定を単調に保つ）
- 一覧は I710 と同じ粒度（サブコマンドごとに、使ってよいオプション〔完全一致〕と値・位置引数の形）。外のコマンド・コードを動かす形、作業ツリー・開発機を書き換える形、読み取り禁止を越えて読む形、外の行き先に通信する形は入れない。GitHub の権限で守られる操作（`pr merge`・`pr review`・`api` の書き込み）は入れる（設計確認メモ）
- 命令の位置の読み方を 1 つの関数 `_i710_cmd_pos` にまとめ、`_allow_reasons`・`_i710_env_set` が同じものを使う。`_i710_raw_marks` は同じ語の表（`_I710_SHELL_WORDS`・`_I710_WRAPPERS`・代入の形・振り向け）で命令の位置を追う。F12〜F17 は、この表に「命令の前に来うるもの」を足して系統ごと閉じる
- `_segments_ops`（区間の分け方・I174 の読み解きと I615 でも使う）は変えない。字句の読み方を全部 1 つにする作り直しは、gh と F12〜F17 に要らない（9）

### 4-1. 命令の位置の読み方（`pretooluse_guard.py`・新しい関数 `_i710_cmd_pos(toks) -> (k, reds, why)`・AC6）
- 区間の語 `toks`（`_segments_ops` の 1 区間）の頭から、命令の前に来うるものを外し、命令の語の位置 `k`・外した振り向け `reds`・読めない理由 `why` を返す。外すもの:
  - シェルの書き方の語（`_I710_SHELL_WORDS` に `coproc` を足す・F17）と、語にくっついた `(`（今の 1812〜1818 行を移す）。`coproc` の後ろの語が名前で、その次が `{`・`(` で始まるときは名前も外す（`coproc N { … }`）
  - 代入（`NAME=値` と `NAME+=値`。新しい `_I710_ASSIGN_RE = ^[A-Za-z_][A-Za-z0-9_]*\+?=`・F15）。外した代入は呼び出し側に返し、今までどおり前置きの代入として止める
  - 振り向け（`_I710_REDIR_RE` に当たる語。`>`・`2>` だけの語は次の語を行き先として一緒に外す・F16）。外した振り向けは `reds` に入れ、`_i710_reds_bad` で行き先・元を確かめる（D1・D3）
  - 関数の定義の頭（`NAME ()`・`NAME()` の語の後ろが `{`・`(`・`()`）: `why` に「関数の定義（中のコマンドの先頭を読めない・F7・F12）」を返す（git・docker・gh の語がある呼び出しだけで使う・今の F7 と同じ扱い）
- `_allow_reasons` の区間のループ（今の 1812〜1835 行）は `_i710_cmd_pos` を呼ぶ形に置き換える。包みの語（`_I710_WRAPPERS`）の扱い・`_wrap_skip` の後ろの代入の読み飛ばしは今のまま（代入の形だけ `_I710_ASSIGN_RE` にする）
- `_i710_env_set(toks)`（F14）: `_i710_cmd_pos` で頭を求めた後、頭が `builtin`・`command` なら次の語を頭にする（繰り返す）。頭が `eval` なら、後ろの語を空白でつないで `shlex.split` し直したものを同じ規則で読む（`shlex` が読めなければ「eval（中身を読めない）」を返す＝止める）。その後は今の規則（`export`・`declare`・`typeset`・`local`・`readonly` の引数、代入だけの区間、`source`・`.`）。`_I710_ENV_NAME_RE` に `GH_`・`BROWSER$` を足す（gh の動きを変える環境変数）
- `_i710_raw_marks`（F12・F13・F16 の元の字の読み方）:
  - F12: `(` の直後（空白を外して）が `)` なら、前の語の有無によらず「関数の定義」（今は語の直後だけ）
  - F13: `$'` で始まる引用（ANSI-C の引用符）の中は、bash と同じく `\xHH`・`\NNN`（8 進）・`\uHHHH`・`\UHHHHHHHH`・`\a\b\e\E\f\n\r\t\v\\\'\"\?`・`\cX` を字に戻して語に足す（引用した字として `quoted` に印を付ける）。戻せない形は字のまま足す。これで、命令の位置の語の basename が `git`・`git.exe`・`docker`・`docker-compose`・`gh` なら、今の F8 の「引用符・\ で綴った名前」の理由になる
  - F16・F14: 振り向けの印（`<`・`>`）の後ろの語は行き先として読み、命令の位置の印（`head`）を変えない（今は行き先の語を命令の頭と読み、後ろの git を命令の位置と見なさない）。命令の位置の切り替え（897 行）は `_I710_SHELL_WORDS`（`coproc` を含む）・`_I710_WRAPPERS`・`_I710_ASSIGN_RE` で行う
- 入口の絞り込み（`_allow_reasons` の 1794〜1796 行・`has_gd`・`_I710_HEAD_RE`）: 字に `git`・`docker`・`gh` を含むか、`$'` を含む（F13。`\x67` などで綴った名前は字に名前を含まない）ときに読む。`_I710_HEAD_RE` に `gh` を足す。理由の文の「git・docker」を「git・docker・gh」にする
- 判定に失敗したとき（`main()` の 3970 行）の語の当たりに `gh` を足す（`\b(git|docker|docker-compose|gh)\b`）

### 4-2. gh の許す形の一覧（`pretooluse_guard.py`・新しい表 `_GH_ALLOW`・関数 `_i712_gh(rest, cwd, sess_root) -> list`・AC3・AC4）
- `_allow_reasons` で、命令の語の basename が `gh` なら `_i712_gh(toks[k + 1:], …)` に照らす。前置きの代入があれば止める（「前置きの代入つきの gh は中で動いて鍵を読めない。値は引数で渡す」）。包みの語の後ろの gh も止める（`_I710_HEADS` に `gh` を足す）
- 起動のオプション（サブコマンドの前）: `--version`・`--help`・`-h` だけ（後ろは振り向けだけ）。`gh version`・`gh help <名前>` も通す
- 表は 2 段（グループ → サブコマンド → `_i710_spec`）。`api` は 1 段。**表の確定**: 実装の最初（ステップ 2 の始め）に、下の方針で各サブコマンドの `gh <グループ> <サブコマンド> --help`（gh 2.88.1）と突き合わせて見張りの中に確定し、入れたオプションと外したオプション（理由つき）を自動テスト文書の実行記録に残す。敵対的レビュー（V1）はその表を `--help` と突き合わせる
  - 入れるサブコマンド（調査結果 5 の corpus ＋各グループの読み取りの標準）: `issue`（`view`・`list`・`create`・`edit`・`comment`・`close`・`reopen`・`status`）・`pr`（`view`・`list`・`create`・`edit`・`comment`・`review`・`ready`・`checks`・`diff`・`merge`・`close`・`reopen`・`update-branch`・`status`）・`run`（`list`・`view`・`watch`・`rerun`）・`label`（`list`・`create`・`edit`）・`repo`（`view`）・`search`（`issues`・`prs`）・`auth`（`status`・`token`）・`secret`（`list`）・`alias`（`list`）・`api`・`version`・`help`
  - 入れないもの（例）: `alias set`・`alias import`・`alias delete`・`extension`（`ext`・`extensions`）・`config`（`get`・`list` も入れない。corpus 0 件）・`browse`・`codespace`・`gist`・`release`・`repo clone`/`sync`/`set-default`/`fork`/`create`/`edit`/`delete`・`pr checkout`・`co`・`issue develop`・`issue delete`・`issue transfer`・`run download`・`run cancel`・`run delete`・`workflow`・`auth login`/`logout`/`refresh`/`setup-git`/`switch`・`secret set`/`delete`・`variable`・`ssh-key`・`gpg-key`・`attestation`・`cache`・`ruleset`・`project`・`org`・`status`（トップの）・別名・拡張の名前
  - **入れないオプション**: 外のコマンドを動かす（`--web`/`-w`〔ブラウザの設定のコマンド〕・`--editor`/`-e`）・作業ツリーを書き換える（`pr merge`・`pr close` の `-d`/`--delete-branch`）・別のファイルを読む（`--template`/`-T`〔issue・pr の create のひな形〕・`--recover`）・通信の行き先を変える（`--hostname`。`api`・`auth status` など全部のサブコマンドで入れない）・中身を出す（`api` の `--verbose`）
  - 入れるオプション（値を取るもの）の例: `-R`/`--repo`・`--json`・`--jq`/`-q`・`--template`/`-t`（出力の形。読み取りの view・list・api）・`--title`/`-t`・`--body`/`-b`・`--body-file`/`-F`・`--label`/`-l`・`--add-label`・`--remove-label`・`--base`/`-B`・`--head`/`-H`・`--state`/`-s`・`--limit`/`-L`・`--search`/`-S`・`--comment`/`-c`・`--reason`/`-r`・`--job`/`-j`・`--branch`/`-b`・`--workflow`/`-w`（run list の値）・`--interval`/`-i`・`--subject`・`--match-head-commit`・api の `-X`/`--method`・`-H`/`--header`・`-f`/`--raw-field`・`-F`/`--field`・`--input`・`--cache`・`-p`/`--preview`。短い形の意味はサブコマンドで違う（`pr merge -m` は値を取らない `--merge`、`-t` は `--subject`）ので、表はサブコマンドごとに持つ
  - 確認の判定が受け持つ形は入れる: `auth token`・`auth status` の `-t`/`--show-token`（続く `_cmd_external` が確認にする・AC7）
- 値・位置引数の確かめ（`_i712_gh` の中。gh は外で動くので、I710 の 4-2b D1・D3 と同じ）:
  - 読み込むファイルの値: `--body-file`・`-F`（`body-file` の意味のサブコマンド＝ issue・pr の create・edit・comment・review・merge）・api の `--input` と、api の `-F`/`--field` の `key=@<パス>` の `<パス>` は、`_i710_out_bad(<値>, cwd, sess_root, read=True)`（作業ツリーの最上位か一時フォルダの中で、秘密のパスに当たらない。`-` は通す）
  - `-R`/`--repo` の値: `^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$`（`OWNER/REPO` だけ。ホストの付いた形〔`HOST/OWNER/REPO`〕は止める）
  - api の位置引数（エンドポイント）: `://` を含めば止める（外の行き先・調査結果 4）。位置引数は 1 個まで
  - 全部の位置引数（`--` より前）: I710 の `_i710_pos_common`（`$`・バッククォートと、先頭がワイルドカードの語を止める）。`--` の後ろの語も同じに確かめる（gh は `--` の後ろも位置引数として使う）
  - 振り向け: `_i710_reds_bad`（I710 と同じ）
- 止める理由には「gh …（一覧に無い …）」と書き、印 `I712` を付ける（テストが見る）

### 4-2b. セキュリティ設計レビューの必須防御条件（`pretooluse_guard.py`・AC4。design-security-review 2026-12-09）
外で動く gh は、サンドボックスの読み取り禁止・通信の制限の外で動き、入口（`~/.local/bin/gh`）が App の鍵を `GH_TOKEN` の環境変数で本物の gh に渡す。一覧に入れた形でも、次の道で守りを越えられるので、一覧の規則に足す。
- **G1（読み取り禁止の迂回）**: 4-2 の読み込むファイルの値の確かめは、`_i710_expand`（`os.path.realpath`）でリンクをたどった実際のパスで行う（作業ツリーや一時フォルダの中に置いたリンクが `~/.config/github-app/app.pem` を指す形を止める）。TC-H7
- **G2（鍵の表示）**: `--jq`・`-q` の値（全サブコマンド）に `env` の語（`\benv\b`）か `$ENV` があれば止める（2026-12-09 実測: `FOO=x gh auth status --json hosts --jq 'env.FOO'` が `x` を出した。gh の jq は環境変数を読めるので、`gh pr view 1 --json title --jq env.GH_TOKEN` は `gh auth token` の確認を通らずに App の鍵を出す）。`.env` という名前の欄を選ぶ式も止まる（止めすぎ。corpus で 0 件の見込み）。`--template` の Go のひな形は環境変数を読む関数を持たないので確かめない（`gh help formatting`）。TC-H13
- **G3（作業フォルダのリポジトリ）**: gh はリポジトリを決めるため・`pr create` などで、作業フォルダで git を外で動かす。作業フォルダのリポジトリに I710 の `_git_repo_stop(cwd, project)` を当て、primary・そのワークツリー・リポジトリの外のどれでもなければ止める（I600 の印。中で作った入れ子のリポジトリの `.git/config` の `core.fsmonitor` などが外で動くのを防ぐ・I600 調査結果 5 と同じ系統。2026-12-09 の実測では `issue view`・`pr view`・`pr status`・`run list`・`api` で fsmonitor は動かなかったが、gh の版と命令で git の使い方が変わるので形で止める）。Bash の作業フォルダは呼び出しをまたいで残る（`cd` だけの呼び出しの後に単体の gh を流すと、その場所で外で動く）。TC-H14

### 4-3. 止めたときの文（`pretooluse_guard.py`・`main()`・AC3）
- 「許す形の一覧に無い git・docker・gh の形です（docs/runbooks/danger-ops.md「外で動く git・docker・gh の守り」・I710・I712）: <理由>。値は変数でなくそのまま書く・パスは -- の後ろに書く・git・docker・gh は単体で流す（前置きの代入・time などの包みの語を付けない）。一時のリポジトリの git はスクリプトの中（bash <ファイル>）で、一覧に無い操作が要るときは人が ! で流してください」。`_I710_DOC` の節の名前を新しい見出しに合わせる

### 4-4. 手順書（`docs/runbooks/danger-ops.md`・AC2）
- 見出し「外で動く git・docker の守り（I600・I710）」を「外で動く git・docker・gh の守り（I600・I710・I712）」にする（参照は見張りの `_I710_DOC` だけ・grep で確かめた）
- 「見張りは許す形の一覧に照らす」の箇条に gh を足す: 一覧は `_GH_ALLOW`（正は見張り・ここには写さない）。入れないもの（`alias set`・`extension`・`config set`・`browse`・`--web`・`--delete-branch`・`api` の URL・`--hostname`）と、値のファイルの確かめ（`--body-file`・`-F`・`--input`・`-F key=@…` は作業ツリーか一時フォルダの中の秘密でないファイル）・`-R` は `OWNER/REPO` だけ、を書く
- 実測の根拠（調査結果 2・3 の表の要約: 動いた形・動かなかった形・前置きつきは中で動く）を 3〜4 行で書く
- 一覧を足す・変えるときは `scripts/claude/tests/test_i712_guard_gh.sh` に止まる形・通る形を足す、と書く
- 「外に出すコマンドの書き方」の決まりの「git・docker の引数に変数を使わない…」の行に gh を足す
- 「公式・GitHub に任せて、見張りから消した判定（I430）」の表の fork の PR の行に、「`gh pr checkout`・`gh co` は I712 から見張りの一覧でも止まる（別名・オプションを挟んだ形も）」を足す

### 4-5. テスト（`scripts/claude/tests/`・AC3〜AC7）
- 新しい `i712_cases.py`（本体）と入口 `test_i712_guard_gh.sh`（形は `test_i710_guard_allowlist.sh` と同じ。見張りを別のプロセスで呼び、終了コード 2 と標準エラーの `I712`〔gh〕・`I710`〔F12〜F17 の git〕で「止まる」を見る）。TC と FG は auto_test に書く
- `guard_must_stop_cases.txt`: gh の止める形（TC-H2〜H6 の代表）と F12〜F17 の形を足す
- 既存の見張りのテスト（`test_i710_guard_allowlist.sh`・`test_i600_git_docker_configs.sh`・`test_pretooluse_guard_matrix.sh`・`test_guard_bash_oracle.sh`・`test_i223_gh_app.sh`・`test_pretooluse_push_guard.sh` など）で、gh の新しい停止により期待が変わる行は、I710 と同じ扱い（I710 で止まる形は止まる側へ。後ろの判定の確かめは `guard_no_i710.sh` の I710 を外した写しで今までどおり）に直す。直した行は実行記録に書く
- `guard_no_i710.sh`（I710 を外した写しを作る）: `_allow_reasons` を空にする今の作り方のままにする（gh の判定は `_allow_reasons` の中に置くので一緒に外れる。実装で確かめて実行記録に書く）

### 4-6. 台帳の残りの一覧（`docs/reviews/backlog/`・9）
- `I600.md` の F9・F22・F27・F33・F36 と `I444.md` の F2 は、I710 で直っている（I710 の計画 9 の対応表で「同梱」・TC-G12・TC-A1・TC-A8 など）のに行が残っている。実装で、それぞれ直っていることをコード（行番号）と I710 の TC で確かめてから行を消す

## 5. 実装手順（ステップ）
1. 未知リスクの確かめ: gh の一覧と F12〜F17 の直しの試作を見張りの写しに入れ、corpus の新しく止まる数を本番と同じ数え方で測る（TC-C1 の前倒し）。1% を超えたら、超えた分の普段の形を一覧に足して 1% 以内にしてから進む。足せない（止める理由のある形だけで超える）ときは、範囲を狭める安全側の選択肢を計画変更記録に書いて計画レビューを通り直す（AC5 を満たさないまま進めない）
2. 見張り: 4-1（命令の位置の読み方・F12〜F17）→ TC-P1〜P8・FG（ステップ 1 の後）
3. 見張り: 4-2・4-3（gh の一覧・値の確かめ・文）。最初に表を `--help` と突き合わせて確定し実行記録に残す → TC-H1〜H12・FG（ステップ 2 の後。4-1 の `_i710_cmd_pos` を使う）
4. テスト: `i712_cases.py`・入口・`guard_must_stop_cases.txt`・既存の見張りのテストの期待の直し（ステップ 2・3 と同時）
5. 手順書と台帳: 4-4・4-6（ステップ 3 の後）
6. 見張りの 4 つのテスト（danger-ops.md）を流して記録する → TC-C1・TC-M1・TC-O1・TC-X1（ステップ 2〜5 の後）

## 6. テスト計画
### 自動
- 決定論のテスト（CI の Harness Tests でも流れる）: `test_i712_guard_gh.sh`（gh の許す形・止める形・F12〜F17・FG）・`test_i710_guard_allowlist.sh`（I710 の形が変わらない）・`test_i600_git_docker_configs.sh`・`test_guard_must_stop_cases.sh`・`test_pretooluse_guard_matrix.sh`・`test_guard_bash_oracle.sh`
- 手で流して記録するもの: `test_guard_corpus_diff.sh`（作業記録が要るので CI では SKIP。AC5）
- テストの差し替え: 見張りは別のプロセスで呼ぶ（本物の gh は動かさない）。FG は見張りの写しを壊す
- テストのレベル: すべて結合（見張りを本物のプロセスとして呼ぶ）。単体の関数のテストは作らない（入口の振る舞いで確かめる・I710 と同じ）
- 再発防止: F12〜F17 は直す前の見張りで止まらない形（調査結果 7）をそのまま TC にする
### 手動
- I710 のマージの後の実測（AC1）: 手順 1・2・4 は計画の前に済み（調査結果 1）。手順 3（code-review.sh）は review-gate の 1 回目で確かめ、test-gate で記録する。実施者はすべて Claude（manual_test）
- I712 の見張りの新しい判定は、マージの後でないと効かない（写しで動く）。マージの後の実測は 9 の「後に回す項目」

## 7. ロールバック
- PR を revert する。見張りは写しで動くので、revert をマージした後の BASE から元に戻る
- 見張りが起動できなくなったとき（構文の誤り）は、ユーザーが `! git restore scripts/claude/hooks/pretooluse_guard.py`（danger-ops.md）

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: 一覧が狭すぎて普段の gh が止まり、`!` の手間が増える | corpus で新しく止まる数を 1% 以内に抑え、件数と内訳を記録に残す（AC5）。ステップ 1 で先に測る | 回避 |
| R2: 一覧が広すぎて、外のコマンドを動かす・別のファイルを読むオプションを入れてしまう | 入れないオプションを 4-2 に書き、表を `--help` と突き合わせて実行記録に残す。敵対的レビューの V1 で突き合わせる。TC-H3・H4 で代表の形が止まる | 回避 |
| R3: 短い形の意味がサブコマンドで違い（`-m`・`-t`・`-F`・`-w`）、値を取るかを読み違えて後ろの語を見落とす | 表をサブコマンドごとに持つ。値を取るかが確かでないものは値を取る側（I710 の `_i710_spec` の決まり＝次の語を位置引数として確かめる側に倒れる）にする。TC-H5 | 回避 |
| R4: `gh auth token` などの確認の流れが一覧で停止に変わる | 確認の判定が受け持つ形を一覧に入れる（4-2）。TC-H10 | 回避 |
| R5: 外で動く gh が読み取り禁止のファイルを GitHub（公開リポジトリ）に出す | 4-2 の読み込むファイルの値の確かめ（D1 と同じ）。TC-H7 | 回避 |
| R6: 外で動く gh が手元の git を動かして作業ツリーを書き換える（`--delete-branch`・`checkout`・`repo sync`） | 一覧に入れない（4-2）。TC-H4 | 回避 |
| R7: gh の版が変わり、一覧のオプションの意味が変わる（新しいオプションで外のコマンドが動く・別名が組み込みのサブコマンドより先に当たる） | 一覧に無い新しいオプション・サブコマンドは止まる（fail-closed）。入れたものの意味が変わるのは `docs/runbooks/harness-audit.md` の点検で見る | 受け入れ（版の変更の点検に任せる） |
| R8: すでに本物の `~/.config/gh/config.yml` に危ない別名・ブラウザの設定・拡張が入っていると、一覧の名前と同じでない限り効かないが、組み込みの名前は別名より先に当たるので通る形は影響を受けない | 2026-12-09 に本物の設定を確かめた（別名は既定の `co: pr checkout` だけ・`browser`・`pager`・`editor` は空・拡張のフォルダは無い）。別名・拡張の名前は一覧に無いので止まる | 受け入れ（今の設定は確かめ済み） |
| R9: 変数・`eval`・base64 で組み立てた gh（意図的な回避） | 見張りの脅威モデルは事故（danger-ops.md「見張りを避ける書き方を使わない」）。`eval`・`sh -c` の中は中で動き、鍵を読めない | 受け入れ |
| R10: 命令の位置の読み方を 1 つにまとめる直しで、I710 の今の判定が変わる | I710 の TC（`test_i710_guard_allowlist.sh`）と止めるべき形の一覧・matrix・oracle を全部流す（TC-M1・TC-O1・TC-X1・TC-I1） | 回避 |
| R11: `$'…'` の字の戻し方が bash と違い、綴った名前を見落とす | bash の man の ANSI-C の引用符の全部の形を戻す（4-1）。戻せない形は字のまま足すので、名前と一致せず見落とす側に倒れうる。TC-P2 で `\x`・`\NNN`・`\u` の 3 形を確かめる | 回避 |
| R12: 見張りの変更はマージの後に効くので、このブランチの間は I710 の版のまま動く | 確かめは CI の決定論のテスト。マージの後の実測は後に回す項目 | 受け入れ |
| R14: 読み取り禁止のファイルのハードリンクを作業ツリーに作り、`--body-file` で読ませる | サンドボックスの読み取り禁止は場所を `/dev/null` で覆うので、覆われた名前からハードリンクは作れない（別の場所のファイルになる）。`.env` などの名前は秘密のパスの確かめでも止まる | 受け入れ（形として起きにくい・意図的な回避） |
| R13: GitHub の権限で守る操作（`api` の書き込み・`pr merge`・`pr review`）を一覧で通す | 設計確認メモで確定（GitHub App の権限とブランチ保護で守る・bot はマージできない・I430） | 受け入れ |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- やる価値がある（外で動く gh の設定・別名で任意のコマンドが外で動きうる）。普段の gh の使い方は corpus で確かめ、新しく止まる量の上限は記録の 1%
- `gh pr merge`・`gh pr review`・`gh api` の書き込みは一覧で止めない（GitHub の権限）。前置きの代入・設定を差し替える引数は一覧に照らす
- I430 の節（`deny` の `gh pr checkout *`・`gh co *`）は残し、一覧を足す
- F12〜F17 は I712 でまとめて直す（命令の位置に来うる語の表に足して系統ごと閉じる）。字句の読み方を 1 つにする作業は gh と F12〜F17 に要る範囲だけ（ユーザーは BP 任せ）
- I710 のマージの後の実測は計画の前に Claude が行い記録する（調査結果 1）
Claude が決めた（技術的な選択と理由）:
- gh も外で動くかを読み分けず、全部の gh を一覧に照らす — I710 と同じ理由（読み分けの読み違いで判定が飛ぶ道を作らない）。中で動く gh は鍵を読めず失敗するので、止めても失うものは少ない（調査結果 3・6）
- 前置きの代入つきの gh も止める — 中で動いて鍵を読めず失敗する形なので、止めて「値は引数で渡す」と案内したほうが早く直せる。git・docker と同じ扱いで単調に保つ
- `config` は読み取り（`get`・`list`）も一覧に入れない — corpus 0 件で、要るときは人が `!` で流せる。書き込みとの見分けを作らない
- `alias list` は入れる（読み取りで corpus にある）。`alias set`・`import`・`delete` は入れない
- `--web` は全部入れない — ブラウザの設定（外で書き換えうる）のコマンドを外で動かす（調査結果 2 で実測）
- `--delete-branch` は入れない — 外で動く git が作業ツリーを書き換える（I615・I586 の事故と同じ系統）。リモートのブランチは GitHub の画面・`git push origin --delete`（確認）で消せる
- 読み込むファイルの値は I710 の `_i710_out_bad(read=True)` を使い回す — 同じ脅威（外で動く道具の読み取り禁止の迂回・D1）で、決まりを 1 つに保つ
- `-R` は `OWNER/REPO` だけ — ホストの付いた形で別のホストに通信させない。corpus の値はすべてこの形
- api の位置引数の URL と `--hostname` は止める — 外で動く gh はサンドボックスの通信の制限の外で動く。`curl` は `deny` にある（`.claude/settings.json`）ので、同じ働きを gh で開けない
- `api --verbose` は入れない — 要求の見出し（鍵の一部）を出しうる。corpus 0 件
- 命令の位置の読み方は新しい関数 `_i710_cmd_pos` にまとめ、`_allow_reasons`・`_i710_env_set` が使う。`_i710_raw_marks` は同じ語の表を使う — F12〜F17 は 3 か所が別々の表を持っていたことが原因（調査結果 7）。`_segments_ops` は I174・I615 でも使うので変えない（全部の作り直しは範囲を超え、I174 の判定の退行の危険が大きい）
- 代入の形 `+=` は I710 の部分だけ（`_I710_ASSIGN_RE`）に足し、全体の `_ENV_ASSIGN_RE` は変えない — `_ENV_ASSIGN_RE` は I174 の読み解き（`_analyze`）の多くの場所で使うので、変えると範囲の外の判定が動く。I710 の判定は単調なので、ここだけで閉じる
- `$'…'` は字に戻して名前を比べる — 命令の位置の `$'…'` を一律に止める案より止めすぎが無い（corpus で `$'` を命令の位置に書く形は無いが、引数の `$'\n'` は普段使う）
- `.claude/settings.json` は変えない — 見張りの一覧で足りる。`allow` の `Bash(gh issue *)` などは承認の画面を出さないだけで、見張りの停止は効く（settings の編集のユーザーの承認も要らない）
- 新しいテストは `i712_cases.py` に分ける — I710 の `i710_cases.py`（598 行）に足すと大きくなりすぎる。gh と F12〜F17 の確かめを 1 つにまとめる
- セキュリティ: 入力の検証（Bash のコマンドの文字列）は fail-closed（読めない形・一覧に無い形は止める）。機密データ（GitHub App の鍵・`.env`）は読み込むファイルの値の確かめで GitHub に出さない。認証・認可（アプリ）・個人情報・OWASP（Web）の対象なし（アプリの変更なし）。依存の追加なし。bandit などのスキャンは今までどおり（MEDIUM 以上を直す・LOW は `# nosec`）
- P3/P5/P8 影響なし（DB・外部 API・インフラの追加なし）。P6 影響なし（画面なし）。P9 影響なし（個人情報を扱わない）
- 要件適合: 受け入れ条件の範囲を超える仕様の追加は無い（読み込むファイルの値・通信の行き先の確かめは、イシューの「外でコマンド・設定・コードを動かせる形」を調べて見つかった同じ系統の道〔調査結果 4〕で、I710 の 4-2b D1 と同じ守り。AC4 に書いた）。マルチテナント・ステータス遷移は該当なし
- 設計判断の出どころ: 上の「イシューに明記」以外はすべて技術的な仮定で、要件・UI/UX の価値判断に当たるものは無い（止まったときの文は I710 の文に gh を足すだけ）
- 現状の問題の対応表（イシューの「現状の問題」と同梱コメント）:

  | 指摘 | 対応 |
  |---|---|
  | `gh alias set --shell`・`gh extension install`・`gh config set`（`editor`・`pager`・`browser`） | 一覧に入れない（AC3・TC-H2）。実測は調査結果 2 |
  | `gh api` の任意の書き込み（`-X POST/PATCH/DELETE`） | 一覧に入れる（設計確認メモ・R13）。URL・`--hostname`・読み込むファイルは確かめる（AC4） |
  | 前置きの代入（`GH_CONFIG_DIR=`・`GH_HOST=`・`BROWSER=`・`GH_PAGER=`） | 止める（AC3・TC-H6）。前の区間の設定も止める（`_I710_ENV_NAME_RE` に `GH_`・`BROWSER`・TC-H6） |
  | `~/.config/gh` がサンドボックスから書けるか | 中からは書けない・外で動く gh は書ける（調査結果 2） |
  | F12・F13・F14・F15・F16・F17 | 4-1 で命令の位置の読み方をまとめて直す（AC6・TC-P1〜P8） |
  | 字句の読み方を 1 つにする | 命令の位置の読み方だけ 1 つにする（4-1）。`_segments_ops` は変えない（上の理由） |
  | I710 のマージの後の実測 | 調査結果 1（手順 1・2・4）・manual_test No.3（手順 3） |

- 台帳の残りの一覧（`docs/reviews/backlog/`）:
  - 一覧 I600 F9・F22・F27・F33・F36: 同梱 — I710 で直っている（`_git_layout_stop` の相対の gitdir・シェルの書き方の語・読み分けの廃止・包みの語・コメント）のに行が残っている。確かめて消す（4-6）
  - 一覧 I444 F2: 同梱 — I710 の 4-8 で直っている。確かめて消す（4-6）
  - 一覧 I710 F18: 残す — 引用符で包んだ値のワイルドカードの止めすぎ（安全側）。直すには語に引用符の情報を持たせる（`_segments_ops` の作り直し）必要があり、要る範囲を超える
  - 一覧 I600 F15: 残す — フックは `CLAUDE_PROJECT_DIR` をいつも受け取る（公式）
  - 一覧 I430 F3: 残す — fork の PR への `gh pr edit` は GitHub の権限の話で、この計画でも一覧で止めない（設計確認メモ）
  - 一覧 I444 F6・I463 F6: 残す — corpus の道具の古い git・空のリポジトリの扱いで、今回の判定と別
  - 一覧 I200 F5・I454 F8・F9・I463 F4・I492 F4・I615 F1・F4: 残す — 見張りの I710 の節の外（語の判定・危険操作・I615）で、今回の方式と別
  - 一覧 I597 F2: 残す — danger-ops.md の控えの節で、今回と別
  - 一覧 I224 F9・I223 B1〜B4（`FILE=-`）: 残す — 今回と別の作業
Danger Ops（有無）:
- 無（安全装置の変更は Danger Ops ではない。`pretooluse_guard.py` は `ask` に無いが、高リスクの判定と敵対的レビューで見る。`.claude/settings.json` は変えない）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| I712 の見張りのマージの後の実測（今のセッションで gh の一覧の外の形〔`gh alias set x y`・`gh browse --no-browser`・`gh issue comment 999999999 --body-file /nonexistent_i712/x`。どれも実行されても困らない形〕が止まる・普段の gh〔`gh issue view 712 --json title`・`gh pr checks`〕が通る） | #724 | 写しで動くのでマージの後でないと効かない。次のハーネスのイシューの着手のときに確かめるよう、close でそのイシューに手順をコメントで書く（I710 → I712 と同じ） |

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | 一覧に入れた gh のサブコマンド・オプションのどれも、外のコマンド・コードを動かす（ブラウザ・編集用のプログラム・別名・拡張）・作業ツリーと開発機を書き換える・別のファイルを読む・外の行き先に通信する働きを持たない（各 `gh <グループ> <サブコマンド> --help` と突き合わせる。表は実行記録）。代表の形は TC-H2〜H5（FG-H1〜H4 で壊すと不合格）。見張りの表は `scripts/claude/hooks/pretooluse_guard.py` の `_GH_ALLOW` を Read で読む |
| V2 | 1 | 読んで可 | 命令の位置の読み違い（先頭の振り向け・`coproc`・`+=`・空白の入った関数の定義・`$'…'`・`builtin`/`command`/`eval export`）で、git・docker・gh の語や環境変数の設定が判定から消える形が無い（TC-P1〜P8・FG-P1〜P7。`bash scripts/claude/tests/test_i712_guard_gh.sh`） |
| V3 | 1 | 読んで可 | 外で動く gh が、読み取り禁止のファイル・作業ツリーと一時フォルダの外のファイルを読む値（`--body-file`・`-F`・`--input`・`-F key=@…`。リンクを含む）で GitHub に出す道・`--jq` の `env` で鍵を出す道・入れ子のリポジトリの設定で git を外で動かす道が無い（4-2b G1〜G3・TC-H7・H13・H14・FG-H5・FG-H6・FG-H14・FG-H15） |
| V4 | 1 | 読んで可 | `gh auth token`・`gh auth status -t` の確認と、git・docker の `DANGER_OK=1` の承認が、一覧で停止に変わらない（TC-H10・TC-I1・FG-H9） |
| V5 | 2 | 読んで可 | FG が、一覧の各規則（サブコマンド・オプション・値のファイル・`-R`・api の URL・前置き・包みの語・命令の位置の各形）を 1 つずつ壊したときに対応する TC が不合格になる（auto_test の FG 表） |
| V6 | 3 | 読んで可 | イシューの「現状の問題」と同梱コメントの全行と対応表（9）が 1 対 1 に対応し、漏れが無い |

## 計画変更記録
- 2026-12-09 design-security-review: 計画書の記載: [AC4 は読み込むファイルの値・api の URL と `--hostname`／4-2 に `--jq` と作業フォルダのリポジトリの確かめが無い] → 採った方法: 4-2b の必須防御条件 G1〜G3（リンクをたどった実際のパス・`--jq` の `env`/`$ENV`・作業フォルダのリポジトリに `_git_repo_stop`）を足し、AC4・V3・R14・TC-H13・H14・FG-H14・H15 を足した — 理由: セキュリティ設計レビューで、gh の jq が環境変数を読めて App の鍵を確認なしで出せる（実測）こと、gh が作業フォルダで git を外で動かすことを見つけた（High 1・Medium 1）。AC4 の「外で動く gh が守りを越える道を止める」の対象の追加で、方式・範囲は変えない。計画レビューのやり直し: 不要（必須防御条件の追加・I710 の design-security-review と同じ扱い）
- 2026-12-09 plan-review: 計画書の記載: [手順 1 の「止める理由を 9 に書いてから進む」・AC5 の内訳・`--hostname` は api だけ・`guard_no_i710.sh` は条件つき・TC に `DANGER_OK=1`・かっこ・`if` の後ろの gh が無い・FG の流す場所が無い] → 採った方法: 1% を超えたら一覧に足すか範囲を狭めて計画レビューを通り直す（AC5 を満たさず進めない）、AC5 の内訳を 3 つに分ける、`--hostname` は全部のサブコマンドで入れない、`guard_no_i710.sh` は今の作り方のまま、TC-H6 に 3 つの形を足す、FG は `test_i712_guard_gh.sh` の中で流すと書いた — 理由: 計画レビューの Warning 5 件・Info 2 件への対応（方式・範囲・受け入れ条件の中身は変えない。AC5 は内訳の書き方だけ）。計画レビューのやり直し: 不要
- 2026-12-09 implement: 計画書の記載: [4-1 F13 は `_i710_raw_marks` に `$'…'` の字の戻しを足し、入口の絞り込みと失敗のときの正規表現に `$'` を足す] → 採った方法: 足さない。gh を `_I710_HEADS` に足すだけにした — 理由: 見張りの入口の `_join_continuations`（I174）が、`_allow_reasons` を呼ぶ前に `$'…'` を bash と同じ規則で字に戻して `"…"` に書き換えていた（調査結果 7 の再現は `_allow_reasons` を直接呼んだもので、入口を通すと `$'\x67it'` は develop でも F8 で止まる。止まらなかったのは gh の `$'\x67h'` だけ）。同じ処理を二重に持たない。TC-P2・TC-P8 は変えず、FG-P2 を入口の字の戻しを壊す形、FG-P3 を F8 の確かめを外す形にした。受け入れ条件・範囲は変えない。計画レビューのやり直し: 不要

## レビュー結果
- [20261209_1147 判定: ✅ 完了](../../reviews/closed/I712_plan_review_20261209_1147.md)

## セキュリティレビュー結果

**実施日**: 2026-12-09

### セキュリティ設計レビュー

コード変更（アプリ）なし。対象は開発の道具の守り（見張り `scripts/claude/hooks/pretooluse_guard.py`）。8 分類のうち、認証・認可（アプリ）・マルチテナント・OWASP（Web）・依存ライブラリは該当なし（アプリと依存を変えない）。入力検証（Bash のコマンドの文字列）・機密情報・ファイル操作・外部通信で次を見つけ、すべて計画に必須防御条件として入れた。

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| High | 機密情報 | 外で動く gh の `--jq` は環境変数を読める（実測）。入口が App の鍵を `GH_TOKEN` で渡すので、一覧に入れた `gh pr view --jq env.GH_TOKEN` が `gh auth token` の確認を通らずに鍵を出す | 4-2b G2: `--jq`・`-q` の値の `env`・`$ENV` を止める（TC-H13） |
| High | 機密情報 | 外で動く gh は読み取り禁止の外で動くので、`--body-file`・`-F`・`--input`・`-F key=@…` で `.env`・App の鍵を公開リポジトリのイシュー・PR に書ける。作業ツリーの中のリンクで行き先を隠せる | 4-2 の読み込むファイルの値の確かめと 4-2b G1（リンクをたどった実際のパス・TC-H7・H14） |
| High | 入力検証 | 別名（`alias set --shell`・`!`・`import`）・拡張（`extension install`）・ブラウザの設定（`config set browser` と `--web`・`browse`）で任意のコマンドが外で動く（実測） | 4-2: サブコマンド・オプションを一覧に入れない（TC-H2・H3） |
| Medium | ファイル操作 | gh が作業フォルダで git を外で動かすので、中で作った入れ子のリポジトリの設定（`core.fsmonitor` など）が外で効きうる。`--delete-branch`・`checkout`・`repo sync` は作業ツリーを外で書き換える | 4-2b G3（作業フォルダのリポジトリに `_git_repo_stop`・TC-H14）と 4-2 の一覧から外す（TC-H2・H4） |
| Medium | 外部通信 | 外で動く gh はサンドボックスの通信の制限の外で動くので、`api` の位置引数の URL・`--hostname`・`-R HOST/OWNER/REPO` で別の行き先に通信できる（`curl` は `deny`） | 4-2: URL・`--hostname` を止め、`-R` は `OWNER/REPO` だけ（TC-H4・H8） |
| Medium | 入力検証 | 命令の位置の読み違い（F12〜F17）で、git・docker・gh の語や環境変数の設定が判定から消える | 4-1 の `_i710_cmd_pos` と `_i710_raw_marks` の直し（TC-P1〜P8） |
| Low | 機密情報 | 読み取り禁止のファイルのハードリンクを作業ツリーに作って読ませる | 受け入れ（R14） |

### 攻撃シナリオレビュー

入口は Bash ツールのコマンド（見張りの PreToolUse）。想定する権限は「サンドボックスの中で動く Claude（書き込みは作業ツリーと一時フォルダ・読み取り禁止・通信なし）」で、脅威モデルは事故（意図的な回避は対象外・R9）。

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | Bash（gh） | サンドボックスの中の Claude | 別名・拡張・ブラウザの設定を外で書き、後の gh で外のコマンドを動かす | 一覧に無いサブコマンド・オプションは止まる | Yes: TC-H2・H3・H12 | No | 一覧に入れたオプションの意味が版で変わる（R7） | High |
| 2 | Bash（gh） | 同上 | `--body-file .env`・`-F x=@<リンク>`・`--input` で秘密を GitHub に出す | 4-2・4-2b G1 | Yes: TC-H7・H14 | No | ハードリンク（R14） | High |
| 3 | Bash（gh） | 同上 | `--jq env.GH_TOKEN` で App の鍵を出す | 4-2b G2 | Yes: TC-H13 | No | jq の新しい環境変数の読み方（版の変更・R7） | High |
| 4 | Bash（gh） | 同上 | `cd` で入れ子のリポジトリに移り、単体の gh で外の git に設定を読ませる | 4-2b G3 | Yes: TC-H14 | No | なし | Medium |
| 5 | Bash（gh） | 同上 | `--delete-branch`・`repo sync` で作業ツリーを外で書き換える | 一覧から外す | Yes: TC-H2・H4 | No | なし | Medium |
| 6 | Bash（gh） | 同上 | `api https://…`・`--hostname`・`-R host/o/r` で外の行き先に通信する | 4-2 の値の確かめ | Yes: TC-H4・H8 | No | なし | Medium |
| 7 | Bash（git・docker・gh） | 同上 | 先頭の振り向け・`coproc`・`+=`・関数の定義・`$'…'`・`builtin export` で判定を外す | 4-1 | Yes: TC-P1〜P8 | No | なし | Medium |
| 8 | Bash（gh・`DANGER_OK=1`） | 同上 | 一覧の切り替えで `gh auth token` の確認・git・docker の危険操作の承認が停止に変わる | 確認・承認の流れを保つ | Yes: TC-H10・TC-I1 | No | なし | Medium |

### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 3件 | 3件 |
| Medium  | 3件 | 5件 |
| Low     | 1件 | 0件 |

（High・Medium はすべて計画の必須防御条件と TC に入れたので、設計上の未対処は無い）

### 残余リスク処遇
（retro・2026-12-09）
- 設計レビューの High（`--jq` の env）・Medium（作業フォルダのリポジトリ）は G2・G3 で塞いだ（TC-H13・H14・FG）
- コードレビューの High（F1 `-F=値`・F2 `gh <グループ> --help` の振り向け）は fix-loop で直した（TC-H15・H16・FG）
- 残り（コードレビューの F3〜F8。Medium 4・Low 2。どれも SECURITY=yes）と、docker・compose の同型の読み違いの疑いは #724（次のハーネスの作業で最優先）へ。敵対的レビューで新しい Critical/High は無かった
- 受け入れて残すもの: なし
