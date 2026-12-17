# I803 計画書: Dependabot の PR を続けてマージするときの進め方

## 基本情報
- **計画書ID**: plan_I803
- **関連イシュー**: #803
- **Draft PR**: #804
- **作成根拠資料**: docs/issues/open/I803.md（起点イシュー・GitHub #803 の本文の写し）
- **実装後評価**: docs/reviews/open/I803_review.md
- **作成日**: 2026-12-18

## 1. 背景/目的
- Dependabot の PR を何本も続けてマージするとき、ユーザーの作業を「Claude の知らせを受けて Approve & Merge を押す」だけにする。develop の取り込み・CI の待ち・マージしてよいかの判断・マージされたかの確かめは Claude が 1 本ずつ行う（設計確認メモで案 1 に確定）

### 調査結果
**原因の概要**: develop のブランチ保護は「マージの前に最新の develop を取り込んでいること」を求める。1 本マージすると残りがすべて古くなるが、手順書は「マージを頼む前に 1 回取り込む」までしか書いておらず、取り込みと CI 待ちを 1 本ずつ Claude が進める道具も無い。

**詳細**:
1. 今の手順: `docs/runbooks/dependency-audit.md`「### 気づき方と片付け方（I784）」の 4 つ目の箇条が「マージを頼む前に `gh pr update-branch <番号>`」だけを書く。マージ後に残りが BEHIND に戻ることを扱っていない
2. 今ある部品: `scripts/claude/pr-base-sync.sh`（`sync`・`final`）は「自分のブランチ」用。BEHIND のとき手元で `git merge origin/<base>` して push する（`merge_base()`・`scripts/claude/pr-base-sync.sh:66`）。Dependabot の PR のブランチは手元に無いので、この取り込み方は使えない。GitHub の上で取り込む `gh pr update-branch` は App の名義で使える（I784 で確かめた）
3. CI 待ちの正は `scripts/claude/code-review.sh` の `wait_ci()`（`scripts/claude/code-review.sh:244`）。最初に「PR の最新のコミット（headRefOid）が手元の HEAD と同じ」を求める（`:247`〜`:252`）。Dependabot の PR は手元の HEAD と関係がないので、このままでは必ず `CI_WAIT: NOT_PUSHED` で止まる。比べる相手を引数で渡せるようにすれば、待ち方（ジョブ名を ci.yml・e2e.yml から読む・fail/cancel で止める・上限 1980 秒）をそのまま使える
4. Dependabot の PR の CI: ci.yml・e2e.yml とも `pull_request: branches: [develop, main]` で、パスの絞り込みが無い（`.github/workflows/ci.yml:3`〜`:7`・`.github/workflows/e2e.yml:3`〜`:7`）。どの Dependabot の PR でも全ジョブが動くので、`wait_ci` の「期待するジョブが全部 pass/skipping」がそのまま使える
5. `gh pr view 740 --json author,state,isCrossRepository,baseRefName,headRefOid,mergeStateStatus`（2026-12-18）: `author.login` は `app/dependabot`・`is_bot` は true・`isCrossRepository` は false・`baseRefName` は develop・`mergeStateStatus` は BEHIND。作者の確かめは `author.login == app/dependabot` で書ける
6. 外で動くスクリプトの一覧（`.claude/hooks/unreviewed.py:49` の `OUTSIDE_SCRIPTS`）に `pr-base-sync.sh` は入っている。新しいスクリプトを作ると一覧（`.claude/hooks/`・起動役そのもの）を変えることになるので、`pr-base-sync.sh` にモードを足す（9 の判断）。このブランチの間は、入口（`pr-base-sync.sh`）と部品（`code-review.sh`）を変えるので、close の `pr-base-sync.sh sync`・`final` は 75 になり、ユーザーに `!` で流してもらう（I615 の決まりどおり）
7. 一緒にマージすべき組（#740 e2e の `@playwright/test`・#685 docker-compose の playwright の像）: I784 の計画 9 で「`groups` は対象の種類をまたげないので運用で一緒にマージする」と決めている（`docs/reviews/backlog/I432.md` F2）。対象をまたぐまとめ（multi-ecosystem groups）は、組がこの 1 組・版が上がるときだけで、運用（続けて知らせる）で足りるので採らない（9）
8. `.git/config.lock` が残っているため、`git push -u` の上流の設定だけが書けなかった（push は成功）。以後は `git push origin feature/I803-sequential-dependabot-merge` で送る（`.git/config.lock` は前からある返事待ちのもので触らない）
9. DB の控え: `docker compose ps` がサンドボックスの中で `.env` を読めず失敗した。このイシューは DB・Redis を触らない（手順書とハーネスのスクリプトだけ）ので、控えを取らずに進める（自律判断の記録に書く）

## 2. 受け入れ条件
- [ ] 手順書に、Dependabot の PR を続けてマージするときの進め方が書かれていて、ユーザーの作業が「Claude の知らせを受けて Approve & Merge を押す」だけになっている（ユーザーが「Update branch」を押す・CI を見張る・マージしたと返信する場面が手順に無い）。知らせは 1 本ずつ（組は続けて）
- [ ] 一緒にマージすべき組の見つけ方（基準）と、続けて扱う決まりが手順書にある
- [ ] Claude が「マージしてよい」と知らせる元になるスクリプトの合格（exit 0）は、その PR が Dependabot の PR で、今の develop を取り込んだうえで（BEHIND でない）、合格を出す時点の PR の最新のコミットに対して CI のジョブが全部緑のときだけ出る。CI の途中で develop が進んで BEHIND に戻った・PR の最新のコミットが変わった・CI が赤・取り込めない（DIRTY）・Dependabot 以外の PR のときは合格を出さない（TC-01 で確かめる）
- [ ] マージされたかの確かめもスクリプトで行い、マージされたら exit 0・マージされずに閉じられたら非 0・待ちの上限で非 0 になる（TC-01）
- [ ] 自分のブランチ用の今の `sync`・`final` の振る舞いが変わらない（既存の T1〜T26 が全部通る・TC-01）

## 3. 影響範囲
- Backend: なし
- Frontend: なし
- DB: なし
- Config/Infra: `scripts/claude/pr-base-sync.sh`（モード `dependabot`・`merged` を足す）・`scripts/claude/code-review.sh`（`wait_ci` に比べる相手のコミットを渡す任意の引数）・`scripts/claude/tests/test_pr_base_sync.sh`・`docs/runbooks/dependency-audit.md`・`docs/reviews/backlog/I530.md`（同梱する F1・F2 の行を消す）。ブランチ保護・`.github/`・`.claude/` は変えない
- 呼び出し元: `pr-base-sync.sh` の `sync`・`final` を呼ぶ close・proceed のスキルは変えない（引数の形を変えない）。`wait_ci` を 1 引数で呼ぶ `code-review.sh:1387` も変えない（2 つ目を省けば今と同じ）

## 4. 変更点一覧（具体）

### 修正アプローチ
- 「マージしてよいか」の判断を、手で書くコマンドの並びではなくスクリプトの合否（exit 0）にする。判断の要（今の develop を取り込んだ・CI が全部緑・その間に動いていない）を決定論のテストで守る
- 新しい部品を作らず、今ある 2 つ（`pr-base-sync.sh` の状態の読み方・`wait_ci` の待ち方）を使い回す。違いは「取り込みを GitHub の上でする（`gh pr update-branch`）」「比べる相手が手元の HEAD でなく PR の最新のコミット」だけ
- マージの確かめもスクリプトにし、Claude は背景で流して終わりの知らせを待つ（ユーザーの返信を要らなくする）

### 変更 1: `wait_ci` に比べる相手のコミットを渡せるようにする（`scripts/claude/code-review.sh`）
- 達成すること: 手元に無いブランチの PR でも、決まった 1 つのコミットに対する CI を待てる
- `wait_ci <PR番号> [比べるコミット]`。2 つ目を省けば今と同じ `git rev-parse HEAD`。渡したときはそのコミットと PR の headRefOid を比べ、違えば今と同じく `CI_WAIT: NOT_PUSHED` で失敗する
- 関数の頭のコメントに 2 つ目の引数を書く

### 変更 2: `pr-base-sync.sh` にモード `dependabot`・`merged` を足す
- 達成すること: 1 本の Dependabot の PR を「マージしてよい状態」まで進めて合否を出す／ユーザーのマージを待って結果を出す
- 使い方の行・コメントの先頭に 2 つのモードを足す。どちらも PR 番号は必須（省くと exit 1。今のブランチの PR を推し量らない）
- 今の cross-repo の確かめ（`isCrossRepository`）は 2 つのモードにも同じく効く（MODE の分岐より前にあるまま）
- **`dependabot <番号>`**（終了コード: 0=マージしてよい／1=止まる／2=UNKNOWN の上限）:
  1. 作者が `app/dependabot`（`gh pr view <番号> --json author -q .author.login`）で、`state` が `OPEN`、`baseRefName` が `develop` でなければ exit 1（取得の失敗・空値も exit 1）
  2. 次を最大 `LOOP_MAX`（既定 3）回まわす:
     - 状態を `resolve_status`（今の UNKNOWN のやり直しを使う）で読む
     - `BEHIND`: `gh pr update-branch <番号>` を流し（失敗は exit 1）、PR の最新のコミットが前の値から変わるまで `RETRY_INTERVAL` 秒ごとに最大 `HEAD_WAIT_MAX`（既定 24＝2 分）回待つ（変わらなければ exit 1）。回数を 1 つ数えて先頭へ
     - `DIRTY`: 「取り込めない。ユーザーに PR へ `@dependabot recreate` のコメントを頼む」と出して exit 1
     - `DRAFT`・未知の値: exit 1。`UNKNOWN`: exit 2
     - `BLOCKED`・`UNSTABLE`・`CLEAN`・`HAS_HOOKS`: その時点の PR の最新のコミットを読み、`run_wait_ci <番号> <そのコミット>` で CI を待つ。合格したら、もう一度状態（`resolve_status`。UNKNOWN が続けば exit 2・取得の失敗は exit 1。どちらも合格を出さない）と最新のコミットを読み、BEHIND でなく最新のコミットが待った相手と同じなら `✅ #<番号> はマージしてよい（develop を取り込み済み・CI 全部緑）` を出して exit 0。BEHIND か最新のコミットが変わっていれば回数を 1 つ数えて先頭へ（CI の途中で develop が進んだ場合）
  3. 回数を超えたら「develop が進み続けている」と出して exit 1
- **`merged <番号>`**（終了コード: 0=マージされた／1=マージされずに閉じられた・取得の失敗／3=待ちの上限）:
  - `gh pr view <番号> --json state -q .state` を `MERGED_POLL_INTERVAL`（既定 30 秒）ごとに読み、`MERGED` なら exit 0、`CLOSED` なら exit 1、`OPEN` なら待つ。`MERGED_WAIT_TIMEOUT`（既定 3600 秒）を超えたら exit 3。取得の失敗・空値・ほかの値は exit 1
- `run_wait_ci` に任意の 2 つ目の引数（比べるコミット）を足し、`wait_ci` にそのまま渡す。`final` からは今と同じく 1 引数で呼ぶ
- 同梱（`docs/reviews/backlog/I530.md`）: F1 時間切れの分岐で `CI_WAIT: TIMEOUT` の行も確かめる（無ければ想定外の終わり方の分岐へ）／F2 `run_wait_ci` の一時ファイルを `trap … RETURN` で消す

### 変更 3: 試験を足す（`scripts/claude/tests/test_pr_base_sync.sh`）
- 達成すること: 「マージしてよい」の合格が、取り込み済み・CI 全部緑・その間に動いていないときだけ出ることを CI が毎回確かめる
- 偽の `gh` に足す答え: `author`（`AUTHOR_VALUE`・既定 `app/dependabot`）・`state`（`STATE_VALUE` のキュー・既定 `OPEN`）・`pr update-branch`（呼ばれたことを `GH_LOG` に書く。`UPDATE_FAIL=1` で失敗）・`headRefOid` をキュー（`HEAD_FILE`）からも返せるようにする（今の `PR_HEAD` の使い方は残す）
- 足すケース（D は `dependabot`・M は `merged`。期待する終了コードと副作用）:

| ケース | 与えるもの | 期待 |
|---|---|---|
| D1 取り込み不要・CI 緑 | 状態 BLOCKED・CI 緑 | exit 0・`update-branch` を呼ばない |
| D2 BEHIND→取り込み→緑 | 状態 BEHIND,BLOCKED,BLOCKED・最新のコミット a→b→b・CI 緑 | exit 0・`update-branch` を 1 回呼ぶ |
| D3 CI 赤 | 状態 BLOCKED・CI fail | exit 1 |
| D4 CI の途中で develop が進む | 状態 BLOCKED,BEHIND,…・CI 緑・上限 1 | exit 1（合格を出さない） |
| D5 CI の途中で最新のコミットが変わる | 状態 BLOCKED・最新のコミット a,a,c・CI 緑・上限 1 | exit 1 |
| D6 DIRTY | 状態 DIRTY | exit 1・`recreate` の案内を出す |
| D7 Dependabot 以外 | 作者 `osushi0404-claude` | exit 1・`update-branch` を呼ばない |
| D8 閉じた PR | `state` CLOSED | exit 1 |
| D9 取り込みに失敗 | 状態 BEHIND・`UPDATE_FAIL=1` | exit 1 |
| D10 取り込んでも最新のコミットが変わらない | 状態 BEHIND・最新のコミット a のまま | exit 1 |
| D11 番号なし | `dependabot` だけ | exit 1・gh を呼ばない |
| D12 fork | `isCrossRepository` true | exit 1 |
| D13 CI の後の読み直しで UNKNOWN が続く | 状態 BLOCKED,UNKNOWN…・CI 緑 | exit 2（合格を出さない） |
| M1 マージされた | state OPEN,MERGED | exit 0 |
| M2 閉じられた | state CLOSED | exit 1 |
| M3 待ちの上限 | state OPEN のまま・上限を小さく | exit 3 |
| W1 `wait_ci` の比べる相手 | 渡したコミットと PR の最新のコミットが違う | `CI_WAIT: NOT_PUSHED`・非 0（手元の HEAD が一致していても） |

- 失敗の注入（`CASE_SCRIPT` で壊した写しを流す・今の FG1・FG2 と同じ形）: FG3 合格の前の 2 回目の確かめ（状態と最新のコミットの読み直し）を消した写しで D4・D5 が exit 0 になり、試験が NG を出す／FG4 作者の確かめを消した写しで D7 が NG を出す
- 既存の T1〜T26・FG1・FG2 はそのまま通す

### 変更 4: 手順書（`docs/runbooks/dependency-audit.md`）
- 達成すること: 手順書だけで、続けてマージするときの Claude の進め方とユーザーの作業（押すだけ）が分かる
- 「### 気づき方と片付け方（I784）」の「マージを頼む前に `gh pr update-branch`」の箇条を、新しい節への参照に置き換える（`@dependabot rebase` が動かないこと・作り直しはユーザーに `@dependabot recreate` を頼むことは残す）
- 新しい節「### 続けてマージするとき（I803）」:
  - 前提: ブランチ保護が「最新の develop を取り込んでいること」を求めるので、1 本マージすると残りは古くなる。取り込み・CI 待ちは 1 本ずつ直列にしかできない（先に次の PR を進めても、前の PR のマージで古くなる）
  - 順番: 一緒にマージすべき組を先にまとめ、ほかは PR の番号の小さい順
  - 1 本の進め方（Claude）: ① `bash scripts/claude/pr-base-sync.sh dependabot <番号>` を Bash ツールの `run_in_background: true` で流す（CI 待ちが前面の上限 10 分を超えうる） ② exit 0 なら、ユーザーに 1 行だけ「#<番号>（<中身を一言>）をマージしてよい状態です。Approve & Merge をお願いします」と知らせる ③ 続けて `bash scripts/claude/pr-base-sync.sh merged <番号>` を背景で流し、ユーザーの返信を待たずに終わりの知らせを待つ ④ exit 0 なら次の PR の ① へ
  - 止まったとき: `dependabot` が exit 1 なら、理由（CI が赤・取り込めない・develop が進み続ける）を報告し、その PR は I784 の表の扱いに戻す（赤はイシュー・取り込めないは `@dependabot recreate` をユーザーに頼む）。残りの PR は続ける。exit 2 は少し置いてやり直す。`merged` が exit 3（1 時間マージされない）なら、知らせ直さずに会話を終え、次の会話の始めに作業の始めの表示（`開いている Dependabot の PR`）から続ける。exit 1（閉じられた）は次の PR へ
  - 一緒にマージすべき組: 基準は「同じ道具の版を 2 か所（例: e2e の npm のパッケージと docker-compose の像）で持ち、片方だけ上がると版が食い違うもの」。見つけ方は PR の中身（変わったファイルと依存の名前）を見て、同じ道具の名前が 2 本に出るか。組は 2 本を続けて進め、1 本目のマージを確かめたらすぐ 2 本目の `dependabot` を流し、知らせにも「#a と組です」と書く。1 本目だけマージされて 2 本目が赤なら、すぐ報告する（版が食い違ったまま develop に残るため）
  - 知らせ方は 1 本ずつ（マージしてよい PR は同時に 1 本しか無いので、まとめて知らせない）

## 5. 実装手順（ステップ）
1. 変更 1（`wait_ci` の引数）と変更 3 の W1 → TC-01
2. 変更 2（`dependabot`・`merged`・同梱の F1・F2）と変更 3 の D・M・FG3・FG4 → TC-01。ステップ 1 の後
3. 変更 4（手順書）と `docs/reviews/backlog/I530.md` の F1・F2 の行を消す。ステップ 2 と並行してよい
4. shellcheck（pre-commit）を通す → TC-01 と一緒に commit の時点で走る

## 6. テスト計画
### 自動
- `bash scripts/claude/tests/test_pr_base_sync.sh`（TC-01。D1〜D13・M1〜M3・W1 と FG3・FG4 を足す。CI の Harness Tests でも流れる）
- 手順書の文言はテストにしない（plan-writing-rules「決定論テストの対象の選び方」）
### 手動
- `docs/tests/open/I803_manual_test.md`（TC-M1: 本物の Dependabot の PR に `dependabot` モードを流す。マージ前は入口を変えているので 75 になるため、マージ後の実測とする）

## 7. ロールバック
- この PR を戻す。`sync`・`final` の引数と振る舞いは変えないので、戻しても close・proceed には影響しない。手順書は I784 の形に戻る

## 8. Risk & 回避策
| リスク | 回避策 | 処遇 |
|---|---|---|
| R1: CI の途中で develop が進み、古い取り込みのまま「マージしてよい」と知らせる | 合格の前に状態と最新のコミットを読み直す（変更 2）。D4・D5・FG3 で確かめる | 回避 |
| R2: Dependabot 以外の PR（人の PR・fork）に `update-branch` をかける | 作者・state・base・cross-repo を最初に確かめる（D7・D8・D12・FG4） | 回避 |
| R3: `wait_ci` の変更で、自分のブランチの CI 待ち（code-review・final）が変わる | 2 つ目を省けば今と同じ値を使う。既存の T1〜T26 を通す | 回避 |
| R4: `wait_ci` が期待するジョブ名は手元の ci.yml・e2e.yml から読むので、Dependabot の PR がワークフローを変えた（github-actions の版上げ）ときにずれうる | 版上げはジョブ名を変えない（`uses:` の SHA だけ）。ずれたときは待ちが時間切れか赤で止まる側に倒れる | 受け入れ（止まる側に倒れ、緑と誤らない） |
| R5: このブランチの間、close の `pr-base-sync.sh` が 75 になり、ユーザーに `!` で流してもらう手間が出る | close の案内どおり 1 回だけ頼む（I615） | 受け入れ（入口を変えるイシューの決まりどおり・1 回だけ） |
| R6: ユーザーが知らせの後すぐにマージしないと、Claude の背景の待ちが 1 時間で切れる | 切れたら知らせ直さず、次の会話の始めの表示から続ける（手順書） | 受け入れ（ユーザーを急かさない。続きの入口は作業の始めの表示で既にある） |
| R7: `gh pr update-branch` の取り込みの後、Dependabot がその PR を自分で取り込み直さなくなる | マージまでの間だけなので困らない（I784 の手順書の記述のまま） | 受け入れ（I784 と同じ） |

## 9. 確定事項と自律判断
イシューに明記されている（設計確認メモ）:
- 案 1（Claude が 1 本ずつ取り込み・CI 待ち・知らせる）。ブランチ保護は変えない（マージキュー・「最新であること」の要求の変更は採らない）
- ユーザーのマージは Claude が確かめて次へ進む（返信は要らない）
- major をまとめて PR の本数を減らすことはしない
- マージはユーザーだけ（`CLAUDE.md` 絶対ルール 2・3）
Claude が決めた（技術的な選択と理由）:
- 新しいスクリプトを作らず `pr-base-sync.sh` にモードを足す: 外で動く一覧（`.claude/hooks/unreviewed.py`・起動役）を変えずに済む。状態の読み方・cross-repo の確かめを共有できる
- `wait_ci` は引数を足すだけにする: CI 待ちの正を 1 か所に保つ（I530 の決まり）
- 知らせは 1 本ずつ: マージしてよい PR は同時に 1 本しかない（1 本マージすると残りは古くなる）ので、まとめて知らせても押せない
- マージの確かめはスクリプトで背景に流す（30 秒ごと・1 時間まで）: ユーザーの返信を要らなくする。間隔は GitHub の読み取りが 1 時間で 120 回と軽い
- 順番は組を先に・ほかは番号の小さい順: 古い PR ほど CI の結果が古く、Dependabot が 30 日で取り込み直しをやめるため
- 対象をまたぐまとめ（multi-ecosystem groups）は採らない: 組は今 1 組で、版が上がるときだけ。運用（続けて知らせる）で足り、`dependabot.yml` の変更と I213 の試験の見直しの手間に見合わない
- `.github/dependabot.yml` は変えない（上）
- セキュリティ: GitHub への書き込みは `gh pr update-branch`（Dependabot の PR だけ・作者を確かめてから）だけ。アプリのコードの変更なし。秘密を扱わない。P3/P5/P8 影響なし・P6 影響なし・P9 影響なし
- 一覧 docs/reviews/backlog/I530.md F1: 同梱 — 触る `run_wait_ci` の時間切れの分岐で、直すのが 1 行
- 一覧 docs/reviews/backlog/I530.md F2: 同梱 — 触る `run_wait_ci` の一時ファイルの片付けで、直すのが 1 行
- 一覧 docs/reviews/backlog/I530.md F3: 残す — 直下から流す前提は手順書の書き方どおりで、今回の変更と関係しない
- 一覧 docs/reviews/backlog/I530.md F4・docs/reviews/backlog/I498.md F4: 残す — `final` の最悪の合計待ちの話。`dependabot` も同じ上限の形（LOOP_MAX）を使うが、背景で流すので待ちの長さは困らない
- 一覧 docs/reviews/backlog/I727.md F1: 残す — CI 待ちの上限の見直しは `wait_ci` 全体の話で、今回の引数の追加と別
- 一覧 docs/reviews/backlog/ の code-review.sh の行（I206・I207・I208・I212・I227・I512・I547・I593・I799）: 残す — 触らない関数（台帳・組み込みのレビュー・差分の解析）の話
- 一覧 FILE=- の行（I223 B1〜B4・I224 F9）: 残す — このイシューの範囲と関係しない
Danger Ops（有無）:
- 無（GitHub への書き込みは Dependabot の PR への取り込みだけで、テストは偽の gh で行う）

### 後に回す項目
| 項目 | 行き先（#番号） | 理由 |
|---|---|---|
| なし | なし | ハーネスのトラックで、範囲の中で取りこぼしまで扱う。対象をまたぐまとめは採らないと決めた（9） |

## 必ず確かめる項目（高リスク時の敵対的レビューが判定に使う）
| 項目 | 観点 | 確かめ方 | 内容 |
|---|---|---|---|
| V1 | 1 | 読んで可 | `dependabot` が exit 0 を出すのは、作者が Dependabot・取り込み済み（BEHIND でない）・合格を出す時点の最新のコミットに対して CI が全部緑のときだけ（TC-01 の D1〜D13・FG3・FG4） |
| V2 | 2 | 読んで可 | 足した試験が false-green でない（FG3・FG4 の壊した写しで NG になる・TC-01） |
| V3 | 3 | 読んで可 | `wait_ci`・`run_wait_ci` の変更で `sync`・`final`・code-review の CI 待ちの振る舞いが変わらない（2 つ目の引数を省いた呼び出しは今と同じ・T1〜T26） |

## 計画変更記録
- 2026-12-18 plan-review: 計画書の記載: 合格の前の読み直しで UNKNOWN の扱いが無い → 採った方法: 読み直しも `resolve_status` で読み、UNKNOWN が続けば exit 2・取得の失敗は exit 1（合格を出さない）。D13 を足す — 理由: 計画レビューの Warning。止まる側に倒す。計画レビューのやり直し: 不要（findings への対応の追記だけ）

- 2026-12-18 implement: 計画書の記載: 「合格したら、もう一度状態と最新のコミットを読み、BEHIND でなく最新のコミットが待った相手と同じなら合格」 → 採った方法: CI が緑だったコミットを `PASSED` に覚えてループの先頭に戻り、先頭の状態の読み直し（BEHIND・UNKNOWN・DIRTY の分岐をそのまま使う）の後、最新のコミットが `PASSED` のままのときだけ合格にする。`get_head`・`get_status` を `get_pr_field` 1 つにまとめ、作者と state を 1 回の gh で読む。`merged` を fork の確かめ・base の取得より前に分ける。FG3 の壊し方は「CI の合格の後そのまま合格にする」写しにした。試験に D5b（コミットが変わった後は待ち直して合格）を足し、D7・FG4 の状態を BEHIND,BLOCKED にした — 理由: /simplify の指摘（読み直しの分岐の写し・gh の呼び出しの重複）。振る舞い（合格の条件・止まる条件・終了コード）は計画どおりで、D1〜D13・FG3・FG4 は同じ期待のまま通る。計画レビューのやり直し: 不要（方式・範囲・受け入れ条件を変えない）

## レビュー結果
- [20261218_0248 判定: ✅ 完了](../../reviews/closed/I803_plan_review_20261218_0248.md)
