# I710 計画書: 外で動く git・docker の見張りを許す形の一覧に切り替える

## 基本情報
- **計画書ID**: plan_I710
- **関連イシュー**: #710
- **Draft PR**: #713
- **作成根拠資料**: docs/issues/open/I710.md（起点イシュー・GitHub #710 の本文の写し）
- **実装後評価**: docs/reviews/open/I710_review.md
- **作成日**: 2026-12-08

## 1. 背景/目的
- I600 で、外で動く git・docker の危ない形を見張り（`scripts/claude/hooks/pretooluse_guard.py`）で「並べて止める」ようにした。けれども、レビューを 7 周回しても毎周コマンドの読み方の漏れが見つかり、中くらいの指摘が 16 件残った
- 目的: 外で動く git・docker を「決まった形だけ許し、ほかは人が `!` で流す」方式（許す形の一覧）に切り替え、漏れを並べて追いかける状態を終わらせる。あわせて、I600 の残りの指摘・敵対的レビューの Medium 3 件・I600 のマージの後の実測を片付け、方式の選び方の決まりを手順書とレビュー役に入れる

### 調査結果
**原因の概要**: 見張りが「危ない書き方の一覧」に当たるものだけを止めていたので、一覧に無い書き方（略したオプション・変数・コメント・包みの語など）はすべて通っていた。シェルの書き方は並べきれないので、一覧を足しても漏れが残る。

**詳細**:
1. **今の判定の形**（`pretooluse_guard.py:806-1276` の I600 の節）: 呼び出しが外で動くか（I600 の計画の 4-2b: 外に出す型でないコマンドがはっきり読めるか）を先に読み分け、外で動く呼び出しの git・docker だけに、止める形の表（`_git_global_stop`・`_git_sub_stop`・`_git_multi_stop`・`_compose_stop`・`_docker_stop`）を当てている。表に無いオプション・サブコマンドは通る（F31 の略称 `--templ=`・F32 の `clone -u`・V8 の `fetch --upload-pack`・`rebase -x` など）。読み分けの読み違い（F22 のかっこ・F33 の包みの語の引数・F34 のコメントの語・F35 の `\;`・F36 の `#`）も、どちらに倒れても漏れか止めすぎになる
2. **過去の作業コマンドの実測**（2026-12-08・作業記録 22,891 件から作り直した corpus。grill-me の設計確認メモ）: 外で動く形の呼び出しは約 6,000 件。git のサブコマンドは約 30 種類、git の起動のオプションは `-C` だけ。docker は `docker compose exec`（752 件）が大半。オプションの使い方（多い順）: `git diff --stat/--name-only/--cached`・`git add -u/-A`・`git push -u`・`git status --short/--porcelain`・`git log --oneline/-N/--format=`・`git checkout -b … --no-track`・`git commit -m/-q`・`docker compose exec -T -e`・`docker compose run --rm --no-deps -T --entrypoint`・`docker compose up -d --wait --build --renew-anon-volumes`・`docker compose logs --since --tail --no-log-prefix`・`docker compose --env-file … --profile …`
3. **許す形の一覧の試作で数えた止まる数**（スクラッチパッドの試作。見張りの読み解き `_segments_ops`・`_i600_heredocs_cut` をそのまま使った）: 一覧に無い形を止めると、新しく止まるのは **139 件（0.61%）**。さらに「`--` より前の位置に `$`・バッククォートを含む語があれば止める」を足すと **198 件（0.86%）**。どちらも上限（記録の 1%＝228 件）の内側。止まる中身: `docker run|exec|build` を直接使う形（約 50 件・I587 の DB の戻しの作業など）・`SKIP=eslint git commit`（20 件・#468 の前の回避で今は不要）・前置きの代入つきの docker（12 件・I600 から止めている）・`git init`・`clone`（11 件・スパイク）・`git show $B:<パス>` などの変数（約 60 件）・`docker compose run -v`（6 件）・`git -c`（4 件）・`time git …` などの包みの語（6 件）。リダイレクトの行き先（`> "$TMPDIR/x"`）は試作で引数と数えていたので、実装では除く（止まる数は減る）
4. **スキルに書いた形**: `.claude/skills/close/SKILL.md:44-91` の記録の移し方（`for f in docs/tests/open/I${ISSUE_NUM}_*.md; do [ -f "$f" ] && git mv "$f" …; done` と、監査記録の `git add -- "$f"`・`git mv "$f"`・`sed -i` のループ）は、新しい判定で止まる（`--` より前の変数・4-2b D2 の行き先を決められないパス）。この塊は `[ -f ]`・`sed` を含むので今もサンドボックスの中で動いている（中の git は作業ツリーと共有の `.git` に書けるので動く）。だから、塊をそのまま新しいスクリプト `scripts/claude/close-move-records.sh <番号>` に移し、close スキルからは `bash scripts/claude/close-move-records.sh <番号>` を単体で流す（中で動く。見張りはスクリプトの中身の git を一覧に照らさない・I600 の「一時のリポジトリの git はスクリプトの中」と同じ）。`.claude/skills/plan-issue/SKILL.md:65` の `docs/tests/open/I${ISSUE_NUM}_*.md` はひな形の置き換え（Claude が値を書く）で、ワイルドカードの語は先頭がそのまま残るので通す（4-2）
5. **F6（起動役の置き換えのオブジェクト）のスパイク**（スクラッチパッド `spike_f6.sh`・一時のリポジトリ・git 2.43.0）: `git --no-replace-objects log` は `refs/replace` の置き換えを無効にする（C B A）が、`.git/info/grafts` は無効にしない（C A のまま）。grafts は `GIT_GRAFT_FILE=/dev/null` で無効になった（C B A）。起動役（`.claude/hooks/reviewed-hook.sh:21-23` の `_reviewed_git`・`.claude/hooks/unreviewed.py:99` の `_git`）は BASE を `merge-base` で求め、写しを `git archive "$base"` で作るので、置き換え・grafts で写しの中身（木）を差し替えられる。`refs/replace`・`info/grafts` はサンドボックスから書ける（I600 調査結果 4）
6. **F18〜F20（`cd` の追跡）**: I600 の 4-2b で `cd` の追跡そのものを消し、`cd` をつないだ呼び出しは呼び出し全体がサンドボックスの中で動く（I600 の手動テスト No.4 で実測）。この計画では、外で動くかを読み分けずにすべての git・docker を一覧に照らす（4-1）ので、`cd` の先がどこでも判定は同じになる。F18〜F20 は再現しない（TC-A9 で `cd <無い場所> && git config a b` が止まることを確かめる）
7. **corpus のキャッシュ**: `guard_corpus_diff.py:73` が `~/.cache/claude-guard-corpus/` に書くが、サンドボックスから書けず `--rebuild` が読み取り専用で失敗する（2026-12-08 の grill-me で実測）。既にある古いキャッシュ（11-12・17,476 件）は読めるので、作り直しが要るときだけ困る。I444 F2（記録が増えてもキャッシュを作り直さない）も同じ場所
8. **公式の仕組みで表せないか（`docs/runbooks/danger-ops.md`「見張りに判定を足すときの決まり」1）**: `.claude/settings.json` の `deny`／`ask` は前方一致の文字の照合で、オプションの位置と値・変数の展開・略称を読めない（I600 調査結果 8 と同じ）。`excludedCommands` から git・docker を外すと中で動かず、git は鍵・設定の書き込みが、docker はデーモンへの接続ができない（I430）。だから見張りで判定する。事故の例（同 2）: I619 の前置きつきの docker（2026-11-25・#600 のコメント）と、I599 R8・I615 Medium 1・2 で I600 に約束した信頼の基準の守り（I600 の計画 9）。レビューの「この書き方でもすり抜けられる」形（同 3）は、許す形の一覧に切り替えれば列挙そのものが要らなくなる
9. **環境の前提**: 道具は git・python3・bash・docker（既に使っている）だけ。新しい道具は無い
10. **守る対象と最後の守り**（`docs/runbooks/danger-ops.md`「GitHub から復旧できる範囲」）: 外で動く git・docker が壊すのは開発機（ホストのファイル・鍵・写しの置き場所・起動役の基準）で、GitHub から復旧できない。GitHub のブランチ保護は push・マージを守るが、開発機の中で動いたコマンドは止めない。だからこの対象の最後の守りは見張り（第 2 層）で、復旧できない対象には許す形の一覧（fail-closed）を選ぶ（4-9 の決まりの根拠）
11. **AC4 の数え方**: `guard_corpus_diff.py` は「変更前の見張り（このブランチが develop から分かれた点＝ I600 のマージの後の版）」と「作業ツリーの見張り」の差を数える。調査結果 3 の試作の 139〜198 件は「一覧に無い形」の数で、I600 の版がすでに止めている形（前置きつきの docker 12 件・`git -c` など）を含むので、本番の差はこれ以下になる。実装ステップ 1 で試作を見張りの写しに入れて本番と同じ数え方で測り、数と内訳を実行記録に書く。1% を超えるときは、超えた分の普段の形を一覧に足すか、止める理由を 9 に書く

## 2. 受け入れ条件
- [ ] AC1: git・docker・docker-compose のコマンド（呼び出しの中のどの位置でも。包みの語・前置きの代入・かっこ・シェルの書き方の語の後ろを含む）は、許す形の一覧（サブコマンドごとのオプションと位置引数の形）に当たるときだけ見張りを通る。一覧に無いサブコマンド・オプション・略した書き方・変数で中身が決まる語・docker を直接使う形（読み取りだけの形と、危険操作の判定が受け持つ形を除く）は、理由と「値をそのまま書く・`--` の後ろにパス・単体で流す・それでも要るときは人が `!`」の案内つきで止まる。`DANGER_OK=1` を付けても通らない
- [ ] AC2: イシューの「現状の問題」に列挙した形（F12・F13・F7/F14・F21・F29〜F32・F34・F35・V8 の形）が止まる。F18〜F20 は再現しない（調査結果 6）。対応表は 9 に書く
- [ ] AC3: 今まで I600 が止めていた形（`guard_must_stop_cases.txt` の全行）は、変更の後も止まる（弱くならない）。危険操作（force push・`reset --hard`・`down -v` など）と確認の操作（`push --delete` など）は今までどおり `DANGER_OK=1` で人の承認に進める
- [ ] AC4: 過去の作業コマンド（corpus）で新しく止まる数が記録の 1% 以内で、新しく止まる一覧が記録に残る
- [ ] AC5: 起動役が BASE を求め写しを作る git は、置き換えのオブジェクト（`refs/replace`）と grafts で中身を差し替えられない（F6）
- [ ] AC6: pre-commit の ESLint のフックは、最上位に compose の別のファイル（`compose.yaml` など・override）か、`.env` に `COMPOSE_` の変数があるとき、docker を動かさずに止まる（敵対的レビュー V1/V9）
- [ ] AC7: 設定のテスト（TC-S2 の系統）が `denyWrite`・`denyRead` の値の抜けを 1 つでも見つける（敵対的レビュー V7・I430 F4）
- [ ] AC8: コマンドの文字列からシェルの動きを読む判定を足す計画は、許す形の一覧を第一案として比べる決まりが、計画の書き方の決まりと計画レビュー役に入っている
- [ ] AC9: I600 のマージの後の実測（auto モードでの `docker-compose.yml`・`.pre-commit-config.yaml` の Edit の承認・普段のセッションの `denyWrite`・I600 の見張りの判定）の結果が記録に残る

## 3. 影響範囲
- Backend: なし
- Frontend: なし
- DB: なし
- Config/Infra:
  - 見張り `scripts/claude/hooks/pretooluse_guard.py`（安全装置・マージの後に効く）
  - 起動役 `.claude/hooks/reviewed-hook.sh`・`.claude/hooks/unreviewed.py`（安全装置・Edit のたびにユーザーの承認）
  - pre-commit の入口 `scripts/claude/lint-frontend.sh`（写しの版で動くのでマージの後に効く）
  - テスト `scripts/claude/tests/`（i600_cases.py・新しい i710_cases.py と入口・test_settings_permissions.sh・test_i468_lint_frontend.sh・guard_corpus_diff.py・guard_must_stop_cases.txt）
  - 手順書 `docs/runbooks/danger-ops.md`・`docs/runbooks/plan-writing-rules.md`、レビュー役 `.claude/agents/plan-reviewer.md`、スキル `.claude/skills/close/SKILL.md` と、そこから呼ぶ新しいスクリプト `scripts/claude/close-move-records.sh`
  - ひな形: 決まりの変更（plan-writing-rules の方式の選び方）に当たるひな形の欄は無い（`docs/plans/templates/plan_template.md` に見張りの欄は無い・grep で確かめた）ので直さない

## 4. 変更点一覧（具体）

### 修正アプローチ
- 見張りの I600 の節を、**「外で動くかを読み分けて、危ない形を止める」から「git・docker のコマンドはすべて、許す形の一覧に照らす」**に置き換える。読み分けをやめるので、読み違い（かっこ・コメント・`\;`・包みの語・`cd`）で判定が飛ぶ道が無くなる。中で動く呼び出しの git・docker も照らすが、普段の形は一覧に入っているので通る（調査結果 3）
- 一覧は **サブコマンドごとに、使ってよいオプション（値を取るものは値の形も）と位置引数の形**を並べる（grill-me で確定）。一覧に無いもの・読めないものは止める（fail-closed）
- **判定は「語が増えても緩くならない」形に作る**（単調）。見張りが実際より多くの語を見ても（コメントの後ろの語など）、止める側にしか動かない。語が減って見える読み違い（`\;`・引用符の中の `;` で区間が分かれる）は、その印があれば止める
- 危険操作の判定（force push など）と確認の判定（`push --delete` など）が受け持つ形は一覧に入れ、今までの `DANGER_OK=1` の流れを保つ
- I600 で作った「ファイルの中身を見る判定」（ワークツリーの `.git` の行き先・入れ子のリポジトリ・compose の別のファイル・`.env` の `COMPOSE_`・`-C` の行き先・`cp` のホスト側）は残す。止める形の表（オプション・サブコマンドの列挙）は消す
- 個別に直すもの: 起動役の置き換え・grafts（F6）、ESLint のフックの compose（V1/V9）、設定のテスト（V7）、corpus のキャッシュ（I444 F2）

### 4-1. 判定を当てる範囲（`pretooluse_guard.py`・新しい関数 `_allow_reasons(cmd) -> list[str]`・AC1）
- `_i600_reasons` を `_allow_reasons` に置き換え、`main()` の今の I600 の呼び出しの位置（`pretooluse_guard.py:3384-3393`・危険操作の判定の前・`DANGER_OK=1` で外さない）で呼ぶ
- コマンドを読む: `_join_continuations` の後、`_i600_heredocs_cut`（ヒアドキュメントの本文を外す）、`_segments_ops`（最上位の区切り）。区間ごとに、先頭の `(`・`{`・`!` とシェルの書き方の語（`if`・`then`・`elif`・`else`・`do`・`while`・`until`）を外し、語にくっついた `(` と、末尾の `)`・`}` の語を外す（F22）
- 前置きの代入（`NAME=値`）を集め、次の語をコマンドとする。コマンドの語の basename が包みの語（`time`・`nice`・`nohup`・`timeout`・`env`・`command`・`builtin`・`exec`・`stdbuf`・`ionice`・`sudo`・`xargs`）なら、今ある `_wrap_skip` で包まれたコマンドを求め、その basename が `git`・`git.exe`・`docker`・`docker-compose` なら止める（「包みの語の後ろの git・docker」）。`_wrap_skip` が求められないときは、後ろの語のどれかの basename がそれらなら止める（F30・F33 の止めすぎは `_wrap_skip` が読める形では起きない）
- コマンドの語の basename が `git`・`git.exe` なら 4-2、`docker`・`docker-compose` なら 4-3 に照らす
- 前置きの代入: git・docker の区間に前置きの代入があれば止める。ただし呼び出しの先頭の `DANGER_OK=1` だけは許す（F29。docker は今の案内の文〔`--env-file .env --env-file <ファイル>`〕を保つ）
- 読み違いへの倒し方:
  - 呼び出しの中に、バックスラッシュの後ろの区切りの文字（`\;`・`\&`・`\|`・`\<`・`\>`・`\(`・`\)`）か、引用符で囲んだ区切りの文字だけの語（`';'`・`"&&"`・`$'|'` など。正規表現 `(['"])[;&|]+\1`）があり、`git`・`docker` の語もあれば止める（F35。区間が実際より多く分かれ、git の引数が見張りから消えるため）
  - 読み解きが例外になったときは、`\b(git|docker)` の語があれば止める（今の `main()` の扱いと同じ）
- 外で動くかの読み分け（`_I600_OUTSIDE_HEADS`・`_I600_WRAPPERS`・F28 の `"#" in body`）は消す。「外で動く形」の定義は I615 の `_git_update_inside` だけになる（F27）

### 4-2. git の許す形の一覧（`pretooluse_guard.py`・`_GIT_ALLOW`・AC1・AC2）
- 起動のオプション（サブコマンドの前）: `-C <パス>`（今の `-C` の行き先の確かめ〔プロジェクトの中〕を残す）・今の `_GIT_SAFE_GLOBAL`（`--no-pager`・`-P`・`--no-optional-locks`・`--no-replace-objects`・`--literal-pathspecs` など）だけ。ほか（`-c`・`--config-env`・`--exec-path`・`--git-dir`・`--work-tree`・`--bare`・`--namespace` など）は止める
- 表の確定: 実装の最初（ステップ 2 の始め）に、試作の表をこの節の規則で絞って見張りの中に確定し、サブコマンドごとに入れたオプションと外したオプション（理由つき）を自動テスト文書の実行記録に残す（スクラッチパッドは消えるので、計画と記録で確かめられる形にする）。敵対的レビュー（V1）はその表を `git <サブコマンド> -h` と突き合わせる
- サブコマンドごとの表 `_GIT_ALLOW: dict[str, _GitSpec]`。`_GitSpec` は `flags`（値を取らないオプション）・`values`（値を取るオプション）・`pos`（位置引数を確かめる関数。無ければ自由）。オプションは完全一致（略称は一覧に無いので止まる・F31）。長い形は `--名前=値`・`--名前 値`、短い形はまとめた形（`-sb`・`-qm 値`・`-rq`）とくっつけた値（`-U0`・`-A12`・`-n5`）と数の形（`-3`）を読む。`--` の後ろはパスとして何でも通す
- 一覧に入れるサブコマンド（調査結果 2 の corpus と、読み取りの標準の命令）: `add`・`archive`・`blame`・`branch`・`cat-file`・`check-ignore`・`checkout`・`cherry-pick`・`clean`・`commit`・`config`（読み取りだけ）・`count-objects`・`describe`・`diff`・`diff-tree`・`fetch`・`for-each-ref`・`grep`・`help`・`log`・`ls-files`・`ls-remote`・`ls-tree`・`merge`・`merge-base`・`merge-tree`・`mv`・`name-rev`・`pull`・`push`・`rebase`・`reflog`・`remote`（読み取りだけ）・`reset`・`restore`・`rev-list`・`rev-parse`・`revert`・`rm`・`shortlog`・`show`・`show-ref`・`stash`・`status`・`switch`・`symbolic-ref`（読み取りだけ）・`tag`（一覧だけ）・`version`・`worktree`（`list` だけ）
  - 入れないもの（例）: `init`・`clone`・`submodule`・`bisect`・`difftool`・`mergetool`・`filter-branch`・`update-ref`・`replace`・`update-index`・`notes`・`gc`・`format-patch`・`bundle`・`am`・`apply`（4-2b の D2）・`fast-import`・`credential`・別名（`alias.*`）
  - オプションは試作の表（スクラッチパッド `proto.py` の `GIT`）を起点に、corpus で使ったもの＋各サブコマンドの読み取りの標準のものに絞る。**外のコマンドを動かす・設定を書く・作業ツリーの外に書くオプションは入れない**（`--upload-pack`・`-u`〔clone〕・`--exec`・`-x`/`--exec`〔rebase〕・`--refmap`・`--ext-diff`・`--open-files-in-pager`/`-O`〔grep〕・`--set-upstream-to`・`--template`・`--config`・`--receive-pack`・`--recurse-submodules`・`merge`/`pull`/`rebase` の `-s`/`--strategy`・`-X`/`--strategy-option`〔外のマージ戦略のプログラムを呼びうる〕など）
  - 危険操作・確認の判定が受け持つオプションは入れる（`push` の `-f`・`--force`・`--force-with-lease`・`--delete`・`-d`・`--prune`・`--all`・`--mirror`・`--no-verify`、`reset --hard`、`clean -f`・`-d`・`-x`、`checkout -f`・`--`、`restore`、`rm -f`、`commit -n`・`--no-verify`、`branch -D`）。判定は今の `_cmd_danger` などが続けて行う
- 位置引数の確かめ（`pos`）:
  - `fetch`・`pull`・`push`・`ls-remote`: 最初の位置引数は `origin` だけ（URL・パス・`ext::`・ほかの名前は止める・V8）
  - `fetch`・`pull`: 2 つ目以降に `:` があれば止める（取り込みの書き先・F12）
  - `push`: `<元>:<先>` の先が `refs/` で始まるとき `refs/heads/` 以外なら止め、`remotes/`・`origin/` で始まれば止める（F12）
  - `config`: 読み取りの形だけ（`get <名前>`・`list`・`--get`/`--get-all`/`--get-regexp`/`--get-urlmatch` と位置引数 1〜2 個・`--list`/`-l` と位置引数 0 個・モードなしの位置引数 1 個）
  - `remote`: `-v`・`show [origin]`・`get-url origin` だけ。`branch`: `-r`・`--remotes` と消す・名前を変える・強制（`-d`・`-D`・`--delete`・`-m`・`-M`・`-f`・`-c`・`-C`）の組み合わせは止める。`symbolic-ref`: 位置引数 1 個まで・`-d` なし。`worktree`: 最初の位置引数が `list`。`stash`: 最初の位置引数が `list`・`show`・`push`・`apply`・`drop`・`pop` か無し。`tag`: 位置引数なし（一覧）
  - 書き出す先の値（`diff`・`show`・`log` の `--output`、`archive` の `-o`・`--output`）は、作業ツリーの最上位か一時フォルダ（`/tmp`・`$TMPDIR`）の中だけ（今の `_i600_outside` を使う）。git は外で動くので、外のファイルに書けるため（I600 の計画に無かった形）
- 変数・ワイルドカード（全サブコマンド共通・単調）: `--` より前の語のうち、値を取るオプションの値でないものに `$` かバッククォートがあれば止める（変数の中身がオプションになりうる。値を取るオプションの値〔`-m "$(…)"`・`--format=…`〕は値として渡るので通す）。ワイルドカード（`*`・`?`・`[`）を含む語は、最初の文字が `-`・`*`・`?`・`[` のときだけ止める（広げた結果は先頭の文字をそのまま残すので、オプションにならない）。リダイレクト（`>`・`>>`・`<`・`2>&1`・`&>` と、離れて書いた行き先の語）は引数に数えない
- 使うリポジトリの確かめ（今の `_git_repo_stop`・`_git_layout_stop`）は残す。直すもの:
  - `_i600_root`: `HEAD` と `commondir` のファイルの組がある場所もリポジトリの最上位とみなす（F21）
  - `_git_layout_stop`: `.git` の中身の `gitdir:` が相対パスのとき、最上位から解く（F9）
- 消す関数・表: `_git_global_stop`（`-C` の確かめは新しい読み方に移す）・`_git_sub_stop`・`_git_multi_stop`・`_GIT_CONFIG_READ_*`・`_GIT_REMOTE_WRITE`

### 4-2b. セキュリティ設計レビューの必須防御条件（`pretooluse_guard.py`・AC1。design-security-review 2026-12-08）
外で動く git・docker は、サンドボックスの書き込み禁止（`denyWrite`）と読み取り禁止（`.env`・App の鍵）の外で動く。一覧に入れた形でも、次の 4 つの道で守りを越えられるので、一覧の規則に足す。
- **D1（読み取り禁止の迂回）**: 外で動く git がホストの任意のファイルを読む形を一覧から外す・値を確かめる。`add` の `-f`・`--force`（無視している `.env` を足してコミット・push できる）、`diff`・`grep` の `--no-index`（作業ツリーの外のファイルを読んで出す）、`grep` の `-f`、`cat-file` の `--textconv`・`--filters`、`ls-files` の `--exclude-from` は入れない。`commit` の `-F`・`--file` の値は作業ツリーか一時フォルダの中で、秘密のパス（`_secret_path`）に当たらないものだけ
- **D2（書き込み禁止の迂回・パス）**: パスを取る書き込みの命令（`mv`・`rm`・`checkout`・`restore`・`add`・`reset`・`stash push` の `--` の後ろを含む位置引数）が、守っているパス（最上位の `.pre-commit-config.yaml`・`docker-compose.yml`・`_COMPOSE_ALT_FILES`・`.env`、`.git`・`.claude` の下）を指せば止める。`--` の後ろでも、`$`・バッククォートを含むパスは行き先を決められないので止め、ワイルドカードを含むパスは最初のワイルドカードの前の文字（先頭の部分）に `/` があり、その部分のフォルダが守っているパスでないときだけ通す（広げた結果はそのフォルダの下に限られる）（外で動く `git mv x docker-compose.yml` などで `ask`・`denyWrite` を越えられる）。`add`・`reset` はインデックスだけを書き、作業ツリーのファイルを書かないので、守っているパスの確かめの代わりに秘密のパス（D1）・変数・ワイルドカードだけを確かめる（実装で確定・計画変更記録）。`apply` は一覧から外す（パッチの中身で守っているパスを書ける・corpus 2 件）
- **D3（書き出す先）**: 4-2 の書き出す先の値（`--output`・`archive -o`）と docker compose の `cp` のホスト側と、git・docker の区間の振り向け（`>`・`>>`・`&>` などの行き先。外で動く呼び出しではシェルごと外で動くので、振り向けも書き込み禁止の外で書く）は、作業ツリーの最上位か一時フォルダの中（`/dev/null` は可）で、D2 の守っているパスでないこと。読み込みの振り向け（`<`）の元は、作業ツリーか一時フォルダの中で秘密のパス（`_secret_path`）に当たらないこと（D1）（外で動く `docker compose cp backend:/x .env` などで書き込み禁止を越えられる）
- **D4（ほかのワークツリー）**: `-C` の行き先がセッションの作業ツリー（`CLAUDE_PROJECT_DIR` の最上位）でないとき（primary・ほかのワークツリー）は、読み取りの命令（`status`・`diff`・`log`・`show`・`rev-parse`・`ls-files`・`ls-tree`・`merge-base`・`rev-list`・`reflog`・`cat-file`・`blame`・`describe`・`for-each-ref`・`show-ref`・`grep`・`shortlog`・`diff-tree`・`name-rev`・`check-ignore`・`count-objects`・`version`・`help`、`worktree list`・`stash list|show`・`branch` の一覧・`config` の読み取り・`remote -v`）だけ通す（サンドボックスが `.claude/worktrees` への書き込みを止めているのを、外で動く git で越えないため）

### 4-3. docker の許す形の一覧（`pretooluse_guard.py`・`_COMPOSE_ALLOW`・`_DOCKER_ALLOW`・AC1・AC2）
- docker の起動のオプション（サブコマンドの前）: `--version`・`-v`・`--help` だけ。ほか（`--config`・`--context`・`-H`・`--tls*` など）は止める（F13）
- `docker compose`・`docker-compose` の起動のオプション: `--env-file <ファイル>`・`--profile <名前>`・`-p`/`--project-name <名前>`（名前は `^[a-z0-9][a-z0-9_-]*$`）だけ。`-f`・`--file`・`--project-directory` などは止める（I600 と同じ）
- `docker compose` のサブコマンドの表（試作の `DC` を起点）: `exec`・`run`・`ps`・`cp`・`up`・`logs`・`port`・`restart`・`stop`・`start`・`build`・`config`・`version`・`down`・`ls`・`images`・`top`・`pause`・`unpause`・`kill`・`rm`。`exec`・`run` はサービス名の前のオプションだけを照らし、サービス名の後ろ（コンテナの中のコマンド）は今のコンテナの判定（`_container_safe` など）が受け持つ。`run` に `-v`・`--volume`・`--mount`・`--env-file`・`--privileged`・`--cap-add`・`--device`・`--security-opt`・`--pid`・`--ipc`・`--userns`・`--network` は入れない（grill-me で確定。I600 の `-v` のホスト側の判定は要らなくなる）。`exec` に `--privileged` は入れない。`down -v`・`rm -v` は危険操作の判定が受け持つので入れる
- compose でない docker の表（読み取りと、危険操作の判定が受け持つ形だけ）: `ps`・`inspect`・`images`・`version`・`info`・`logs`・`volume`（`ls`・`inspect`・`rm`・`prune`）・`image`（`ls`・`inspect`）・`network`（`ls`・`inspect`）・`system`（`df`・`prune`）。`run`・`create`・`exec`・`build`・`buildx`・`cp`・`start`・`stop`・`rm` などは止める（grill-me で確定）
- 残す確かめ: 今の `_compose_stop` のうちファイルを見る部分（作業フォルダが最上位・最上位の compose の別のファイル・`docker-compose.yml` の `include`・`extends` の `file`・`--env-file`/最上位の `.env` の `COMPOSE_`・`--env-file` の場所）と、`cp` のホスト側（`_i600_cp`）
- 消す関数・表: `_docker_stop`・`_docker_global_stop`・`_i600_run_opts`・`_i600_run_value`・`_i600_mount_source`・`_BUILD_VALUE`・`_HOST_OPEN_FLAGS`・`_HOST_OPEN_VALUE`・`_HOST_NS_VALUE`（F7・F14 は形ごと消える）

### 4-4. 止めたときの文（`pretooluse_guard.py`・AC1）
- 「許す形の一覧に無い git・docker の形です（docs/runbooks/danger-ops.md「外で動く git・docker の守り」・I710）: <理由>。値は変数でなくそのまま書く・パスは `--` の後ろに書く・git・docker は単体で流す。一覧に無い操作が要るときは人が `!` で流してください」。理由には、当たらなかったサブコマンド・オプション・位置引数を書く

### 4-5. 起動役の置き換え・grafts（`.claude/hooks/reviewed-hook.sh`・`.claude/hooks/unreviewed.py`・AC5・F6）
- `reviewed-hook.sh` の `_reviewed_git`: `GIT_GRAFT_FILE=/dev/null git --no-replace-objects -c core.fsmonitor=false …` にする（調査結果 5）
- `unreviewed.py` の `_git`: 呼ぶ git に `--no-replace-objects` を足し、環境に `GIT_GRAFT_FILE=/dev/null` を渡す（ほかの環境はそのまま）
- どちらも `.claude/hooks/` の安全装置なので、Edit のたびにユーザーの承認の画面が出る（`.claude/settings.json` の `ask`）

### 4-6. ESLint のフックの compose（`scripts/claude/lint-frontend.sh`・AC6・V1/V9）
- docker を呼ぶ前に、最上位（`git rev-parse --show-toplevel`）に `compose.yaml`・`compose.yml`・`docker-compose.yaml`・`docker-compose.override.yml`・`docker-compose.override.yaml`・`compose.override.yml`・`compose.override.yaml` のどれかがあるか、最上位の `.env` に `COMPOSE_` で始まる変数の行があれば、理由を出して終了コード 1 で止まる（見張りの `_COMPOSE_ALT_FILES`・`_COMPOSE_ENV_KEY_RE` と同じ一覧。書き方は bash の `[ -e ]` と `grep -qE`）
- 写しの版で動く（`SNAPSHOT_ALWAYS`）ので効くのはマージの後。確かめは TC-L1・L2

### 4-7. 設定のテスト（`scripts/claude/tests/test_settings_permissions.sh`・AC7・V7・I430 F4）
- `sandbox.filesystem.denyWrite` が今の 8 つの値（`.claude/worktrees`・`.pre-commit-config.yaml`・`docker-compose.yml`・`./.env`・`.git/refs/remotes`・`.git/packed-refs`・`../../../.git/refs/remotes`・`../../../.git/packed-refs`）をすべて含むか、`denyRead` が 2 つの値（`~/.config/github-app`・`~/.cache/github-app`）をすべて含むかを確かめる（足すのはよい・抜けは不合格）。FG は値を 1 つずつ抜いた設定で不合格になること

### 4-8. corpus のキャッシュ（`scripts/claude/tests/guard_corpus_diff.py`・AC4・I444 F2）
- キャッシュの置き場所 `~/.cache/claude-guard-corpus/` に書けないとき（`OSError`）は、`$TMPDIR/claude-guard-corpus/` に書き、読むときも両方を見て新しい方を使う
- 作業記録（`*.jsonl`）のどれかがキャッシュより新しければ作り直す（I444 F2）

### 4-9. 方式の選び方の決まり（`docs/runbooks/plan-writing-rules.md`・`.claude/agents/plan-reviewer.md`・AC8）
- plan-writing-rules の「見張り（`pretooluse_guard.py`）に判定を足す計画（I430）」の節に足す: 「コマンドの文字列からシェルの動きを読む判定を足す・広げる計画は、許す形の一覧（決まった形だけ通し、ほかは止める）を第一案として比べる。止める形の一覧を選ぶときは理由（普段の形が多すぎて一覧にできない・復旧できる対象で止めすぎの損が大きい、など）を書く。GitHub から復旧できない対象（開発機で外で動くコマンドなど）は許す形の一覧にする（I710）」
- plan-reviewer.md の確かめる観点に 1 行足す: 「コマンドの文字列を読む判定を足す計画で、許す形の一覧との比較が無い・止める形の一覧を選んだ理由が無い → Warning（復旧できない対象なら Blocker）」

### 4-10. 手順書・スキル（`docs/runbooks/danger-ops.md`・`.claude/skills/close/SKILL.md`・AC1）
- danger-ops.md「外で動く git・docker の守り（I600）」の「見張りが止める形」の箇条を、「見張りは git・docker のコマンドをすべて許す形の一覧（`pretooluse_guard.py` の `_GIT_ALLOW`・`_COMPOSE_ALLOW`・`_DOCKER_ALLOW`。正は見張りで、ここには写さない）に照らす」の説明に置き換える。止まったときの直し方（値をそのまま書く・`--` の後ろにパス・単体で流す・`!`）と、ファイルの中身を見る判定（残すもの）を書く。見出しに I710 を足す
- danger-ops.md「外に出すコマンドの書き方」に 1 行: 「git・docker の引数に変数（`$`）を使わない（`--` の後ろのパスは可）・前置きの代入と `time` などの包みの語を付けない（I710）」
- close スキルの記録の移し方（44-91 行の塊）を、新しいスクリプト `scripts/claude/close-move-records.sh`（引数: 3 桁以上の番号。中身は今の塊と同じ・番号の確かめ・`git mv`・計画書のリンクの書き換え）に移し、スキルは `bash scripts/claude/close-move-records.sh <番号>` と `ls` の確かめだけにする（調査結果 4）。スクリプトはサンドボックスの中で動く（`OUTSIDE_SCRIPTS` に足さない。gh・docker・`claude -p` を使わない）。`docs/runbooks/plan-writing-rules.md`「外と中の境目を動かす計画」の確かめ: 中で 1 回流して、`/dev/null` の文字デバイスを未追跡と読まない（`git mv` の対象は `docs/` の決まった名前だけ）・書けない場所に書かない（作業ツリーだけ）ことを TC-W4 で確かめる

### 4-11. テスト（`scripts/claude/tests/`・AC1〜AC7）
- 新しい `i710_cases.py`（本体）と入口 `test_i710_guard_allowlist.sh`（形は `test_i600_git_docker_configs.sh` と同じ。見張りを別のプロセスで呼び、終了コード 2 と標準エラーの `I710` で「止まる」を見る）。TC と FG は auto_test に書く
- `i600_cases.py`: 期待が変わる確かめ（作業ツリーの中の `docker compose run -v ./x:/x` は「通る」→「止まる」など）と、消した関数を壊す FG を、新しい判定に合わせて直す。止める理由の印は `I600` から `I710` に変わるものがある（ファイルの中身を見る判定は I600 の印のまま）
- `guard_must_stop_cases.txt`: I710 の形（V8 の 8 形・F29〜F32・F34・F35・F12・F13・F21 の形）を足す
- `test_i468_lint_frontend.sh`: compose の別のファイル・`.env` の `COMPOSE_` があるとき docker を呼ばずに 1 で止まる TC を足す
- 起動役の F6: 一時のリポジトリで `refs/replace` と `info/grafts` を置き、`reviewed-hook.sh` の `_reviewed_git` で求めた `merge-base` と `archive` の中身が置き換えの影響を受けないことを確かめる TC を `i710_cases.py` に入れる。`reviewed-hook.sh` は `bash -c '. <写しの reviewed-hook.sh>; _reviewed_git <一時のリポジトリ> merge-base HEAD refs/remotes/origin/develop'` の形で読み込んで呼ぶ（読み込んだときは関数を定義するだけ・`reviewed-hook.sh:103-104`）。`unreviewed.py` は `importlib` で写しを読み込み `_git(<一時のリポジトリ>, "merge-base", …)` を呼ぶ。FG は同じ写しから直しの語を消して流す

## 5. 実装手順（ステップ）
1. 未知リスクの確かめ: `git mv -- <元> <先>` が `--` を受け付けること（TC-W3・済み）・試作の一覧を見張りの形に移したとき corpus の止まる数が 1% 以内のこと（TC-C1 の前倒し。試作で 0.86%）
2. 見張り: 4-1〜4-4（判定の範囲・git の一覧・4-2b の必須防御条件・docker の一覧・文）を実装し、I600 の止める形の表を消す → TC-A1〜A12・TC-G1〜G16・TC-K1〜K6・FG（ステップ 1 の後）
3. テスト: `i710_cases.py`・入口・`i600_cases.py` の直し・`guard_must_stop_cases.txt` → ステップ 2 と同時
4. 起動役: 4-5（承認の画面が 2 回出る）→ TC-R1（ステップ 2 と並行してよい）
5. ESLint のフック・設定のテスト・corpus のキャッシュ: 4-6〜4-8 → TC-L1・L2・TC-S2・TC-C1（ステップ 2 と並行してよい）
6. 手順書・レビュー役・スキル・記録の移し方のスクリプト: 4-9・4-10 → TC-W4（ステップ 2〜5 の後）
7. 見張りの 4 つのテスト（danger-ops.md）を流して記録する → TC-C1・TC-M1・TC-O1・TC-X1（ステップ 2〜6 の後）

## 6. テスト計画
### 自動
- 決定論のテスト（CI の Harness Tests でも流れる）: `test_i710_guard_allowlist.sh`（許す形・止める形・FG）・`test_i600_git_docker_configs.sh`（直した I600 の確かめ）・`test_guard_must_stop_cases.sh`（弱くなっていない）・`test_settings_permissions.sh`・`test_i468_lint_frontend.sh`・`test_pretooluse_guard_matrix.sh`・`test_guard_bash_oracle.sh`
- 手で流して記録するもの: `test_guard_corpus_diff.sh`（作業記録が要るので CI では SKIP。AC4）
- テストの差し替え: 見張りは別のプロセスで呼び、ファイルの中身を見る判定は一時フォルダの小さなリポジトリで確かめる（本物は書き換えない）。FG は見張りの写しを壊す
- テストのレベル: すべて結合（見張りを本物のプロセスとして呼ぶ）。単体の関数のテストは作らない（見張りの入口の振る舞いで確かめる）
### 手動
- I600 のマージの後の実測（AC9）: auto モードの新しいセッションで `docker-compose.yml`・`.pre-commit-config.yaml` の Edit に承認が要ること・今のセッションで `denyWrite` が効くこと・I600 の見張りが今止めること。実施者はすべて Claude（manual_test の No.1〜3）
- I710 の見張りの新しい判定は、マージの後でないと効かない（写しで動く）。マージの後の実測は 9 の「後に回す項目」

## 7. ロールバック
- PR を revert する。見張り・起動役・ESLint のフックは写しで動くので、revert をマージした後の BASE から元に戻る
- 見張りが起動できなくなったとき（構文の誤り）は、ユーザーが `! git restore scripts/claude/hooks/pretooluse_guard.py`（danger-ops.md）

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: 一覧が狭すぎて普段の作業が止まり、`!` の手間が増える | corpus で新しく止まる数を 1% 以内に抑え、一覧を記録に残す（AC4）。止まったときの文で直し方（値をそのまま・`--` の後ろ・単体）を出す | 回避 |
| R2: 一覧が広すぎて、外のコマンドを動かすオプションを入れてしまう | 入れないオプションの例を 4-2 に書き、敵対的レビューの V1 で各サブコマンドの `--help` と突き合わせる。TC-K1〜K6 で代表の形が止まる | 回避 |
| R3: 危険操作の判定が受け持つ形を一覧に入れ忘れ、`DANGER_OK=1` の承認の流れが止まる（停止に変わる） | 4-2 に入れる形を列挙し、TC-D1〜D4 で `DANGER_OK=1` の形が承認（確認）になることを確かめる | 回避 |
| R4: 区間の読み違いで git の引数が見張りから消える（`\;`・引用符の中の `;`） | 4-1 の印があれば止める（TC-A5・A6） | 回避 |
| R5: ヒアドキュメントの読み違いで、同じ行の後ろの引数が本文として消える（`git fetch origin <<X --upload-pack=…`） | TC-A11 で、ヒアドキュメントの印の後ろの同じ行の引数が判定に残ることを確かめる。残らなければ実装で直す | 回避 |
| R6: ワイルドカードの広がりがオプションになる（最初の文字がワイルドカードの語） | 最初の文字が `-`・`*`・`?`・`[` の語は止める（4-2） | 回避 |
| R7: Claude が中で作ったファイルの名前が `-` で始まり、`docs/*` などの広がりの途中に入る | 広がりの結果は先頭の `docs/` を残すので、オプションにならない（`docs/--x` はパス） | 受け入れ（形として起きない） |
| R8: 変数・`eval`・base64 で組み立てた git・docker（意図的な回避） | 見張りの脅威モデルは事故（danger-ops.md「見張りを避ける書き方を使わない」）。`eval`・`sh -c` の中は中で動く | 受け入れ |
| R9: git・docker の版が変わり、一覧のオプションの意味が変わる（新しいオプションで外のコマンドが動く） | 一覧に無い新しいオプションは止まる（fail-closed）。一覧に入れたものの意味が変わるのは `docs/runbooks/harness-audit.md` の点検で見る | 受け入れ（版の変更の点検に任せる） |
| R10: 中で動く呼び出しの git・docker も照らすので、中だけで使う形（一時のリポジトリの `git init` など）が止まる | 一時のリポジトリの git はスクリプトの中（`bash <ファイル>`）で流す決まり（danger-ops.md・I600）。corpus の数に入っている | 回避 |
| R11: 起動役の `GIT_GRAFT_FILE`・`--no-replace-objects` が古い git で効かない | 手元の git 2.43.0 で実測（調査結果 5）。CI の git も 2.x | 受け入れ |
| R12: 見張りの変更はマージの後に効くので、このブランチの間は I600 の版のまま動く | 確かめは CI の決定論のテスト。マージの後の実測は後に回す項目 | 受け入れ |
| R13: 外で動く git が読み取り禁止・書き込み禁止を越える（D1〜D4） | 4-2b の必須防御条件と TC-G13〜G16 | 回避 |
| R14: 過去の履歴の版（GitHub でレビュー済み）の守っているファイルへ、`checkout <版>`・`revert`・`merge` で戻す | 中身はレビュー済みの版に限られ、新しい中身は作れない（D2 で作業ツリー・索引への書き込みの道を断つ）。わざと古い版に戻すのは意図的な回避 | 受け入れ |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- 一覧の粒度はオプションごと（サブコマンドごとに使ってよいオプションと値の形）。一覧に無いもの・略した書き方・読めない形は止める
- 新しく止まる数の上限は corpus の記録の 1%。新しく止まる一覧を記録に残す
- docker を直接使う形（`run`・`build`・`exec`・`cp` など）は止める。外で許すのは `docker compose` の決まった形と読み取りだけの形
- gh は含めない（#712）
- 起動役（`.claude/hooks/`）の変更は編集のたびにユーザーの承認
Claude が決めた（技術的な選択と理由）:
- 外で動くかを読み分けず、git・docker のコマンドはすべて一覧に照らす — 読み分けの読み違いが I600 の指摘の半分（F18〜F20・F22・F33〜F36）の原因で、読み分けをやめれば道ごと消える。中で動く形の普段の使い方は一覧に入るので、corpus の数は上限の内側（調査結果 3）
- 判定を単調にする（語が増えても緩くならない） — コメントの語・見張りが余分に読んだ語で緩くなる道（F34）を形で断つ
- `--` より前の `$`・バッククォートは止め、値を取るオプションの値は通す — 変数の中身がオプションになる道を断ちつつ、`git commit -m "$(…)"` を通す（corpus で 60 件ほど止まるが上限の内側）
- 危険操作・確認の判定が受け持つ形は一覧に入れる — `DANGER_OK=1` の人の承認の流れを保つため（R3）
- 書き出す先の値（`--output`・`archive -o`）は作業ツリーと一時フォルダの中だけ — 外で動く git が外のファイルに書けるため（I600 で無かった形）
- ファイルの中身を見る判定（`.git` の行き先・入れ子・compose の別のファイル・`COMPOSE_`・`-C`・`cp`）は残す — 一覧（文字の形）では表せない
- F6 は `--no-replace-objects` と `GIT_GRAFT_FILE=/dev/null` の両方 — スパイクで `--no-replace-objects` が grafts を無効にしないと分かった（調査結果 5）
- ESLint のフックは別のファイル・`COMPOSE_` があれば止める（見張りと同じ一覧） — フックは見張りを通らずに外で docker を動かすため
- 新しいテストは `i710_cases.py` に分け、`i600_cases.py` は直す — I600 のファイルの中身の判定の確かめは残し、一覧の確かめを分けて読みやすくする
- セキュリティ: 入力の検証（コマンドの文字列）は fail-closed（読めない形は止める）。認証・認可・個人情報・OWASP の対象なし（アプリの変更なし）。依存の追加なし。bandit などのスキャンは今までどおり（MEDIUM 以上を直す）
- P3/P5/P8 影響なし（DB・外部 API・インフラの追加なし）。P6 影響なし（画面なし）。P9 影響なし（個人情報を扱わない）
- 要件適合: 受け入れ条件の範囲を超える仕様の追加は無い（書き出す先の値の確かめは AC1「一覧に無い形は止める」の範囲）。マルチテナント・ステータス遷移は該当なし
- 現状の問題の対応表（AC2）:

  | 指摘 | 対応 |
  |---|---|
  | F32・V8（`clone -u`・`--upload-pack`・`-c`・`--config`・`ext::`・`rebase -x`・`submodule foreach`・`bisect run`・`difftool -x`・`filter-branch`） | 一覧で消える（サブコマンド・オプションが一覧に無い・リモートは `origin` だけ） |
  | F29・F30（前置きの代入・包みの語の後ろの代入） | 一覧で消える（4-1 の前置き・包みの語） |
  | F31（`--templ=`）・F34（`# --get`）・F35（`\;`） | 一覧で消える（完全一致・単調・区切りの印） |
  | F12（`remotes/origin/develop`・`--refmap`） | 一覧で消える（位置引数の確かめ・オプションが一覧に無い） |
  | F13・F7・F14（docker の値の読み違い・build） | 一覧で消える（docker の起動のオプションなし・build を止める） |
  | F21（bare の `HEAD`＋`commondir`） | 個別に直す（`_i600_root`） |
  | F6（起動役の置き換え・grafts） | 個別に直す（4-5） |
  | V1/V9（ESLint のフックの compose）・V7（TC-S2） | 個別に直す（4-6・4-7） |
  | F18〜F20（`cd` の追跡） | 再現しない（調査結果 6・TC-A9） |
  | F22・F27・F33・F36（Low） | 一覧で消える（同梱） |

- 台帳の残りの一覧（`docs/reviews/backlog/`）:
  - 一覧 I600 F9: 同梱 — `_git_layout_stop` を直す同じ箇所（4-2）
  - 一覧 I600 F15: 残す — フックは `CLAUDE_PROJECT_DIR` をいつも受け取る（公式）。無いときの扱いは今回の方式と関係しない
  - 一覧 I600 F22・F27・F33・F36: 同梱 — 一覧への切り替えで消える（対応表）
  - 一覧 I444 F2: 同梱 — 4-8 で同じ場所を直す
  - 一覧 I444 F6: 残す — 古い git の環境は無い（Low）
  - 一覧 I463 F6: 残す — `run_cases` の空のリポジトリの扱いは今回の形の確かめに影響しない
  - 一覧 I430 F4: 同梱 — 4-7 で `denyRead` も全部確かめる
  - 一覧 I430 F5: 残す — `excludedCommands` の検査は今回変えない
  - 一覧 I468 F1・F3・F4: 残す — ESLint のフックの速さ・失敗の扱いで、今回の compose の確かめと別
  - 一覧 I599 F5・F6・F9・F27: 残す — 起動役の付け替えの判定で、今回直す git の呼び方と別
  - 一覧 I615 F2: 残す — 部品の読み方で、今回と別
  - 一覧 I593 F5・I610 F4: 残す — 写しのキャッシュの片付けで、今回と別
  - 一覧 I200 F5・I454 F8・F9・I463 F4・I492 F4・I615 F1・F4: 残す — 見張りの I600 の節の外（危険操作・語の判定・I615）で、今回の方式と別
  - 一覧 I597 F2: 残す — danger-ops.md の控えの節で、今回と別
  - 一覧 I209 F1・I659 F4・I708 F3・F6: 残す — plan-writing-rules の別の節
  - 一覧 I224 F9・I223 B1〜B4（`FILE=-`）: 残す — 今回と別の作業
Danger Ops（有無）:
- 無（安全装置の変更は Danger Ops ではなく、Edit のたびのユーザーの承認。`pretooluse_guard.py` は `ask` に無いが、高リスクの判定と敵対的レビューで見る）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| I710 の見張り・起動役・ESLint のフックのマージの後の実測（今のセッションで一覧の外の形が止まる・普段の形が通る） | #712 | 写しで動くのでマージの後でないと効かない。#712 は同じ一覧の仕組みを gh に広げるので、着手のときに実測する。#712 の着手で実測を忘れないよう、close で #712 に実測の手順（今のセッションで一覧の外の形が止まる・普段の形が通る）をコメントで書く |
| サンドボックスの外で動く gh の呼び出しの守り（`gh alias set --shell`・`gh extension install`・`gh api` の書き込み） | #712 | 設計確認メモで git・docker と分けた（gh の形は別に調べる）。台帳の「残す」行は backlog に行が残る |

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | 一覧に入れた git・docker のオプションのどれも、外のコマンドを動かす・設定を書く・作業ツリーの外に書く働きを持たない（各サブコマンドの `--help`・man と突き合わせる）。代表の形は TC-K1〜K6。決定論の TC: `bash scripts/claude/tests/test_i710_guard_allowlist.sh` の TC-G2〜G5・G7〜G11・K1〜K6（FG2・FG3・FG31・FG32・FG35・FG37 で壊すと不合格）。見張りの表は `scripts/claude/hooks/pretooluse_guard.py` の `_GIT_ALLOW`・`_DOCKER_ALLOW`・`_COMPOSE_ALLOW` を Read で読む |
| V2 | 1 | 読んで可 | 区間の読み違い（`\;`・引用符の中の `;`・ヒアドキュメント・かっこ・包みの語・シェルの書き方の語・コメント）で、git・docker の語や引数が判定から消える形が無い（TC-A1〜A12）。語に分けた後では見えない形（語の途中のリダイレクト・引用符で包んだ印・ブレース展開・case・関数・引用符で綴った名前・前の区間の環境変数）は TC-G18・G21・G22（FG4・FG5・FG39〜FG41・FG44〜FG46）。どれも `bash scripts/claude/tests/test_i710_guard_allowlist.sh` が流す |
| V3 | 1 | 読んで可 | `DANGER_OK=1` を付けた危険操作が、一覧で停止に変わらず今までどおり承認になる（TC-D1〜D4・`bash scripts/claude/tests/test_i710_guard_allowlist.sh`・FG27 で壊すと不合格） |
| V4 | 2 | 読んで可 | FG が、一覧の各規則（サブコマンド・オプション・位置引数・`$`・前置き・包みの語・区切りの印）を 1 つずつ壊したときに対応する TC が不合格になる（auto_test の FG 表） |
| V5 | 3 | 読んで可 | イシューの「現状の問題」の全行と対応表（9）が 1 対 1 に対応し、漏れが無い |
| V6 | 1 | 読んで可 | 起動役の `merge-base`・`archive` が置き換え・grafts の影響を受けない（TC-R1・`bash scripts/claude/tests/test_i710_guard_allowlist.sh`。起動役の置き換え・grafts を外すと不合格の FG） |
| V7 | 1 | 読んで可 | 4-2b の D1〜D4: 一覧に入れた形で、外で動く git・docker がホストの秘密を読む・守っているパスを書く・ほかのワークツリーを書く道が無い（TC-G13〜G16・G19・G20・G23 と FG16〜FG19・FG42・FG43・FG47・FG48。`bash scripts/claude/tests/test_i710_guard_allowlist.sh`） |

## 計画変更記録
- 2026-12-08 plan-review: 計画書の記載: [調査結果 1〜9・4-11 の TC-R1「読み込む形は実装で合わせる」・auto_test の「通る」の定義] → 採った方法: 調査結果 10（守る対象と最後の守り）・11（AC4 の数え方）を足し、TC-R1 の呼び方を決め、「通る」を「終了コード 0（承認なし）」に、承認の行は「終了コード 0 で `"ask"`」に締めた。`git merge -s`・`-X` は一覧から外した — 理由: 計画レビューの Warning 4 件・Info 2 件への対応（方式・範囲・受け入れ条件は変えない）。計画レビューのやり直し: 不要
- 2026-12-08 design-security-review: 計画書の記載: [4-2 の一覧（`apply`・`add -f`・`diff --no-index` を含む）・パスと書き出す先の確かめは作業ツリーと一時フォルダの中だけ・`-C` はプロジェクトの中なら命令を問わない] → 採った方法: 4-2b の必須防御条件 D1〜D4 を足し、`apply` を一覧から外した。TC-G13〜G16・FG16〜FG19・R13・R14・V7 を足した — 理由: 外で動く git・docker が読み取り禁止・書き込み禁止を越える道（セキュリティ設計レビューの High 2 件・Medium 2 件）。AC1 の「一覧の規則」の中の追加で、方式・範囲・受け入れ条件は変えない。計画レビューのやり直し: 不要（findings への対応の追記）
- 2026-12-08 implement: 計画書の記載: [4-10「close スキルの `git mv "$f"` を `git mv -- "$f"` にする」] → 採った方法: close スキルの記録の移し方の塊を新しいスクリプト `scripts/claude/close-move-records.sh` に移し、スキルはそれを単体で流す。4-2b D2 に `--` の後ろの変数・ワイルドカードのパスの扱いを足した — 理由: `--` の後ろの `"$f"` は D2（守っているパスの確かめ）で行き先を決められず止まるので、`--` を足すだけでは close が止まる。塊は今も中で動いており（`[ -f ]`・`sed` を含む）、スクリプトに移しても動き方は変わらない。ループの中の変数を許す案は、引用符の無い変数の語の分かれでパスが増えるのを見張りが読めないので採らない。計画レビューのやり直し: 要（範囲〔新しいファイル〕が変わる）
- 2026-12-08 implement（計画レビュー 2 回目の指摘）: 計画書の記載: [TC-G1 の `git mv -- "$f"`・TC-G9 の `git add -- "$f"` を通す／FG は FG1〜FG19／後に回す項目は実測の 1 行／一覧の表はスクラッチパッドの試作が起点] → 採った方法: `--` の後ろの変数のパスは D2 のとおり止める TC に直し、変数を使わない形を対照にした。FG20〜FG30 を足して TC-A8・A10・A11・A12・G12・K1・K5・K6・L2・D1〜D4 を覆った。gh の守りを #712 に回す行を足した。一覧の表は実装の最初に見張りの中に確定し、自動テストの実行記録に入れたものと外したものを残す（4-2） — 理由: 計画レビューの Blocker 1 件・Warning 3 件。D2 の止め方に TC を合わせただけで、方式・範囲・受け入れ条件は変えない。計画レビューのやり直し: 要（Blocker の後）
- 2026-12-08 implement（計画レビュー 3 回目の指摘）: 計画書の記載: [D3 は `--output`・`archive -o`・`cp` のホスト側／TC-G10 の `git add -- *` を通す／承認に進む docker の直接の形が TC に無い／FG の順と不足] → 採った方法: D3 に git・docker の区間の振り向けの行き先と読み込みの元を足した（TC-G17・FG38）。TC-G10 の `git add -- *` を D2 のとおり止まる側に直した。TC-D5（`docker volume rm`・`system prune` は承認に進み、`docker rm`・`stop` は止まる）を足した。FG31〜FG37 を足して並べ直した。マージの後の実測は close で #712 にコメントする — 理由: 計画レビュー 3 回目の Warning 4 件と、実装の前の読み直しで見つけた振り向けの抜け（外で動く呼び出しのシェルの振り向けは書き込み禁止の外で書く）。D1〜D3 の対象の追加で、方式・範囲・受け入れ条件は変えない。計画レビューのやり直し: 不要（Blocker なし・必須防御条件の対象の追加）
- 2026-12-08 implement（corpus と既存テストの実測）: 計画書の記載: [4-2b D2 は `add`・`reset` も守っているパスを止める／区切りの印は `\;` などと引用符で囲んだ区切り／既存のテスト（i600・i599・matrix・oracle）の期待は変えない] → 採った方法: (1) `add`・`reset` は守っているパスを止めず秘密のパスだけを止める（インデックスだけを書く・corpus で約 80 件が `git add .claude/…` などの普段の形）。(2) 区切りの印は引用符の外のバックスラッシュの後ろの区切りと、引用符で囲んだ区切りの文字だけの語に絞った（`grep "a\|b"` の引用符の中の `\|` を数えていた・corpus で 352 件）。(3) `docker --version 2>&1` の振り向けを読む。(4) `time GIT_DIR=x git` の包みの語の後ろの代入を読み飛ばす（TC-A3 で見つけた取りこぼし）。(5) I710 は後ろの判定（危険操作・確認・I615）より先に止めるので、matrix・oracle・i599 の I615 の確かめは、I710 を外した写しで今までどおりの期待を確かめ（後ろの判定の退行が I710 の停止で隠れないようにする・/simplify の指摘）、本物の見張りでは matrix は I710 の停止を期待が確認・停止の行で合格に、oracle は見逃しだけを数え I710 の余計な停止は件数だけを出す（単調の設計どおり・4-1）。i600 の期待は I710 で止まる形を止まる側に直した。(6) FG が当たるよう TC-A9・A10・A11・K5 に形を足した（テスト文書）。(7) ゲートの `py_compile .claude/hooks/unreviewed.py` は `__pycache__` が書けないので `ast.parse` で確かめる形にした — 理由: 新しく止まる数が 2.40% で AC4（1%）を超え、内訳の多くが (1)(2) の止めすぎだったため。直した後は 0.75%（実行記録）。D2 の対象を書き込みの実際（インデックスだけ）に合わせたもので、方式・範囲・受け入れ条件は変えない。計画レビューのやり直し: 不要（止めすぎの是正・Blocker なし）
- 2026-12-08 fix-loop（review-gate のコードレビューの止める指摘 F1〜F6）: 計画書の記載: [位置引数・振り向けは語に分けた後に読む／`--` の後ろのリモート名を見ない／最上位を指すパスは `rm` だけ止める／前置きの代入だけを止める] → 採った方法: 引用符をたどって元の字を読み、語の途中のリダイレクト・引用符で包んだリダイレクトの印・ブレース展開が git・docker と同じ呼び出しにあれば止める（F1・F3・F5）。fetch・pull・push・ls-remote は `--` の後ろも同じ規則で確かめる（F2）。最上位を指すパスはパスを取る書き込みの全部で止める（F4）。前の区間で git・docker の動きを変える環境変数（GIT_*・DOCKER_* など）を設定する・`source` するときも止める（F6）。診断レビューの差し戻しを受けて、引用符の外の字ごとに扱いを決める表で閉じる形にし（診断メモ 20261208_1555）、命令の位置の `case`・`function`・関数の定義（F7）・引用符・\ で綴った名前（F8）・`branch` の `--` の後ろ（F9）・書き出す先と振り向けの行き先のワイルドカードも止める。TC-G18〜G23・FG39〜FG48 を足した — 理由: どれも一覧の照らし方が bash の読み方と食い違い、外で動く git・docker が D1〜D3 を越える。止める側を足すだけで、方式・範囲・受け入れ条件は変えない（corpus で新しく止まるのは 2 件・どちらもこの攻撃の試し）。計画レビューのやり直し: 不要（止める側の追加・Blocker なし）
- 2026-12-08 review-gate（敵対的レビュー 1 周目の未検証 V1・V2・V3・V6・V7）: 計画書の記載: [必ず確かめる項目の確かめ方は読んで可で、TC の番号だけ] → 採った方法: 各項目を覆う決定論の TC と失敗注入（FG）と、流すスクリプト・読む表の場所を書き足した — 理由: 1 周目は実験が承認なしで拒否され、差分が 100KB で切れて見張りの表を読めず未検証になった。確かめ方（読んで可）は決定論の TC で覆っているので変えない。方式・範囲・受け入れ条件は変えないので計画レビューは通り直さない

## レビュー結果
- [20261208_0909 判定: ✅ 完了](../../reviews/closed/I710_plan_review_20261208_0909.md)
- [20261208_0905 判定: 差し戻し（Blocker 1件）](../../reviews/closed/I710_plan_review_20261208_0905.md)
- [20261208_0857 判定: ✅ 完了](../../reviews/closed/I710_plan_review_20261208_0857.md)

## セキュリティレビュー結果

**実施日**: 2026-12-08

### セキュリティ設計レビュー

コード変更（アプリ）なし。対象は開発の道具の守り（見張り・起動役・pre-commit の入口）。8 分類のうち、認証・認可・マルチテナント・OWASP（Web）・依存ライブラリは該当なし（アプリと依存を変えない）。入力検証（Bash のコマンドの文字列）・機密情報・ファイル操作・外部通信（git の取り込み先）で次を見つけ、すべて計画に必須防御条件として入れた。

| 重大度 | 分類 | 設計上のリスク | 対処（禁止事項 / 必須防御条件） |
|--------|------|--------------|-------------------------------|
| High | 機密情報 | 外で動く git はサンドボックスの読み取り禁止の外で動くので、一覧に入れた形（`add -f`・`diff --no-index`・`grep --no-index`・`commit -F`）で `.env`・GitHub App の鍵を読み、コミット・push（公開リポジトリ）や出力に出せる | 4-2b D1: それらのオプションを一覧から外し、`commit -F` の値を作業ツリーか一時フォルダの中の秘密でないファイルに限る（TC-G13） |
| High | ファイル操作 | 外で動く git はサンドボックスの書き込み禁止の外で動くので、`mv`・`rm`・`checkout <版> -- <パス>`・`restore`・`apply` で守っているファイル（`docker-compose.yml`・`.pre-commit-config.yaml`・`.env`・`.git`・`.claude`）を書き換え、人の承認（`ask`）と `denyWrite` を越えられる | 4-2b D2: 守っているパスを指す位置引数を止め、`apply` を一覧から外す（TC-G14） |
| Medium | ファイル操作 | 書き出す先（`--output`・`archive -o`）と `docker compose cp` のホスト側は「作業ツリーの中」なら許す設計で、作業ツリーの中の守っているファイルに書ける | 4-2b D3: 作業ツリーの中でも守っているパスは止める（TC-G15） |
| Medium | 入力検証 | `-C` の行き先がプロジェクトの中なら命令を問わないので、外で動く git がほかのワークツリー・primary を書き換えられる（サンドボックスの `.claude/worktrees` の書き込み禁止を越える） | 4-2b D4: セッションの作業ツリーでない行き先には読み取りの命令だけ通す（TC-G16） |
| Medium | 外部通信 | 取り込み先・送り先（`fetch`・`push`・`ls-remote`）に URL・パス・`ext::` を書くと、外のコマンド・別のリポジトリの中身を使う | 4-2 の位置引数の確かめ（リモートは `origin` だけ・TC-G6） |
| Medium | ファイル操作 | 外で動く呼び出しはシェルごと外で動くので、git・docker の区間の振り向け（`git diff > docker-compose.yml`・`git commit -F - < .env`）で書き込み禁止・読み取り禁止を越えられる（implement の読み直しで追加） | 4-2b D3: 振り向けの行き先と読み込みの元を確かめる（TC-G17） |
| Low | 入力検証 | 区間の読み違い（`\;`・引用符の中の区切り・ヒアドキュメント）で引数が判定から消える | 4-1 の印で止める・TC-A5・A6・A11（R4・R5） |

### 攻撃シナリオレビュー

入口は Bash ツールのコマンド（見張りの PreToolUse）と、git commit から外で動く pre-commit の ESLint のフック。想定する権限は「サンドボックスの中で動く Claude（書き込みは作業ツリーと一時フォルダ・読み取り禁止あり）」で、脅威モデルは事故（意図的な回避は対象外・R8）。

| # | 入口 | 想定権限 | 想定操作 | 守るべき条件 | 自動テスト化対象 | 手動確認対象 | 残余リスク | 重大度 |
|---|------|---------|---------|------------|----------------|------------|---------|--------|
| 1 | Bash（git） | サンドボックスの中の Claude | 引数・オプションで外のコマンドを動かす（`--upload-pack`・`rebase -x`・`ext::`・`-c`） | 一覧に無い形は止まる | Yes: TC-G2〜G6 | No | 一覧に入れたオプションの意味が版で変わる（R9） | High |
| 2 | Bash（git） | 同上 | 前置きの代入・包みの語・かっこ・コメント・`\;` で判定を外す | 読み方で判定が飛ばない | Yes: TC-A1〜A12 | No | なし | High |
| 3 | Bash（git） | 同上 | 外で動く git で秘密を読みコミット・出力する | 4-2b D1 | Yes: TC-G13 | No | 一覧の外の新しい読み方（R9） | High |
| 4 | Bash（git・docker） | 同上 | 外で動く git・docker で守っているファイル・ほかのワークツリーを書く | 4-2b D2〜D4 | Yes: TC-G14〜G16 | No | 履歴の版に戻す形（R14） | High |
| 5 | Bash（docker） | 同上 | `docker run -v /:/h`・`--privileged`・`--config` でホストを開く | docker を直接使う形・一覧に無いオプションは止まる | Yes: TC-K1〜K4 | No | なし | High |
| 6 | git commit → ESLint のフック | 同上 | 最上位に `compose.yaml`・`.env` の `COMPOSE_FILE` を置き、フックの docker compose で別の設定を読ませる | フックは docker を動かさずに止まる | Yes: TC-L1・L2 | No | フックの版はマージの後に効く（R12） | Medium |
| 7 | 起動役 | 同上 | `refs/replace`・`info/grafts` を書き、BASE・写しの中身を差し替える | 置き換え・grafts を無効にする | Yes: TC-R1 | No | なし | Medium |
| 8 | Bash（`DANGER_OK=1`） | 同上 | 一覧の切り替えで危険操作の承認の流れが壊れる（停止になり人が承認できない） | 危険操作は今までどおり承認 | Yes: TC-D1〜D4 | No | なし | Medium |

### レビュー結果サマリー

| 重大度 | 設計レビュー | シナリオ |
|--------|------------|---------|
| Blocker | 0件 | 0件 |
| High    | 2件 | 5件 |
| Medium  | 3件 | 3件 |
| Low     | 1件 | 0件 |

（High・Medium はすべて計画の必須防御条件と TC に入れたので、設計上の未対処は無い）

### 残余リスク処遇
（retro・2026-12-08 に決定）
- シナリオ 1〜4（High）の残り: 一覧に入れたオプションの働きの見落とし・一覧の外の新しい読み方（R9）・履歴の版に戻す形（R14）は、敵対的レビュー 2 周目で未検証 0・新しい Critical/High 0。コードレビューの残り F12〜F17（命令の位置の読み方の残り・SECURITY=yes）は #712 に同梱し「次のハーネスの作業で最優先」と書いた（High 以上はイシュー化の決まりのとおり、Medium も見張りなので同じ扱い）
- シナリオ 6（フックの compose）の残り: F10（`.env` を読めないときの `COMPOSE_` の確認・Low）は `docs/reviews/backlog/I710.md` に回した
- 最後の守り: 外で動く git・docker が書けるのは手元だけで、develop・main は GitHub のブランチ保護が守る（docs/runbooks/danger-ops.md「GitHub から復旧できる範囲」）
