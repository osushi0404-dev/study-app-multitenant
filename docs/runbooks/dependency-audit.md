# 依存監査と Dependabot の運用

依存脆弱性ドリフト（リポジトリ無変更でも時間経過で発生する新規 CVE）を、PR 契機を待たずに検知する仕組みの運用手順（I109）と、新しい版を PR で届ける Dependabot の受け取り方（I213・下の「## Dependabot（版上げの PR）」）。

backend の依存を足す・上げるときの固定の作り直しは、下の「## backend の依存の固定（I499）」。

**役割分担**: 依存監査は「今入っている版に穴がある」を毎日見つけてイシューにする。Dependabot は「直した版・新しい版」を PR で届ける。監査が fail したとき、Dependabot のセキュリティの修正の PR が来ていればそれを通すのが最短。来ていなければ下の「検知時の対応手順」で直す。

## 仕組みの概要

- `.github/workflows/dependency-audit.yml` が**毎日 JST 7:00**（cron `0 22 * * *` UTC）に develop（`ref: develop` 固定）を checkout し、**PR ゲート（ci.yml）と同一条件**の監査を実行する:
  - backend: `pip-audit`（本番用と開発用の両方・全件 fail 対象。例外は下の「修正版が無いとき（例外）」の表だけ。開発用は I698 から）
  - frontend: `npm audit --audit-level=high`（devDependencies を含め high 以上を fail 対象）
  - 「同一条件」は**判定条件**の同一を指す。frontend の `npm ci` は省略している（npm audit は package-lock.json とレジストリ advisory DB のみで判定するため node_modules 不要・判定結果は PR ゲートと同一）
- 監査 fail 時は `scripts/claude/dependency-audit-issue.sh` が GitHub イシューを自動起票する:
  - タイトル: `[dependency-audit] <backend|frontend>: 依存脆弱性を検知（scheduled audit）`・ラベル: `dependency-audit`
  - **重複防止**: 監査種別ごとに open イシュー最大 1 本。既存 open があれば新規作成せず**コメント追記**（＝open のまま放置すると毎朝コメントが増えるが、イシューは乱立しない）
- 起票先は GitHub のイシューだけ（番号は I＋GitHub の番号・`docs/runbooks/issue-flow.md`「イシューの番号と置き場所（I221）」）。

## 検知時の対応手順

1. 起票されたイシューを確認する: `gh issue list --label dependency-audit --state open`
2. そのイシューを I<番号> として、通常のイシューフロー（計画 → 実装 → テスト）で CVE に対応する。自動起票の本文は短いので、計画の前に `/grill-me I<番号>` で本文をひな形（`docs/issues/templates/issue_template.md`）の形に書き足す。別のイシューを起票し直さない
3. 対応の PR の `Closes #<番号>` で、マージのときに dependency-audit イシューが閉じる
4. クローズ後に監査が再度 fail した場合（新規 CVE）は新しいイシューが起票される

## 修正版が無いとき（例外）
脆弱性に修正版が無いと、版を上げて直せず、全部の PR の CI が止まる。次の 3 つがそろうときだけ、その 1 件を番号で見逃す（I815）。1 つでも欠けるときは例外にせず、その部品をやめる・使い方を変える・古い版に下げるを検討する。

1. 修正版が無い（監査の `Fix Versions` が空で、PyPI の最新の版にも穴がある）
2. このアプリに当たらない（穴のある機能を、`backend/` のコードとコンテナの site-packages のどちらも使っていないことを grep で確かめた）
3. ユーザーの承認がある（監査は安全装置。`docs/runbooks/workflow.md`「止めて聞く条件」2）

- 書き方: `--ignore-vuln <番号>` を 1 件ずつ付ける。直す所は `.github/workflows/ci.yml`・`.github/workflows/dependency-audit.yml`・`scripts/claude/tests/test_i109_dependency_audit.sh` の `BACKEND_AUDIT`・下の表の 4 か所（前の 3 つが食い違うとテストが落ちる）
- 外し方: 修正版に上げる PR（Dependabot の PR なら、そのマージの後の PR）で、同じ 4 か所から消す

| 番号 | 部品 | 当たらない理由 | 外すとき | 決めた日 |
|---|---|---|---|---|
| CVE-2026-137940 | pillow 13.0.0 | `ImageMath` の整数の割り算・剰余でプロセスが落ちる穴。アプリもほかの部品も `ImageMath` を使っていない | 修正版が出たとき。`ImageMath` を使うことにしたとき | 2026-12-27 |

## 手動実行（検証・任意時点の監査）

```bash
gh workflow run dependency-audit.yml
gh run list --workflow=dependency-audit.yml
```

- `simulate_failure` 入力（none/backend/frontend）は**検知動作のテスト専用**（監査を強制 fail させて起票経路を検証する）。通常運用では使わない。

## 検知漏れ・workflow 失敗時の確認

- 実行履歴: `gh run list --workflow=dependency-audit.yml`（GitHub 高負荷時に schedule がスキップ・遅延することがある。daily 実行のため翌日リカバーされるが、必要なら上記の手動実行で即時監査できる）
- 自動起票が 403 等で失敗する場合: リポジトリの Settings → Actions → General → Workflow permissions を確認する（オーナー操作。workflow 側は `permissions: issues: write` を宣言済みだが、リポジトリ設定が read-only 強制だとキャップされる）

## 前提・変更時の注意

- **workflow 定義が default branch（現在: develop）上に存在すること**が schedule / workflow_dispatch の発火条件（GitHub 仕様）。default branch を main に戻す場合は、develop → main のマージで本 workflow が main に載っていれば schedule は継続する。
- **監査コマンドと判定の基準は ci.yml（PR ゲート）と同じに保つ**（「定期監査が緑なら PR も緑」）。どちらかを変えるときは両方を同時に直す。食い違いは `scripts/claude/tests/test_i109_dependency_audit.sh`（ペア検証）が止める。

## backend の依存の固定（I499）

backend の依存は、間接の依存まで全部の版とハッシュを固定する（いつイメージを作っても同じものが入るようにする。I499 では、固定していなかった kombu が上がって celery が起動しなくなった）。

- 人が直すのは入力のファイルだけ: `backend/requirements.in`（本番で使う直接の依存）・`backend/requirements-dev.in`（開発・テスト・CI の道具。`-c requirements.txt` で本番用と版をそろえる。ruff は入れない・版は `.pre-commit-config.yaml` の `rev`・I783）
- `backend/requirements.txt`・`backend/requirements-dev.txt` は入力から作るファイルで、手で直さない。全部の行にハッシュがあるので、ハッシュの無い行・固定していない依存が入ろうとすると、`pip install -r`（Dockerfile・CI）が `Hashes are required in --require-hashes mode` で止まる
- 使う機能の extra を入力に書く（例: `celery[redis]`）。書くと、その機能が求める版の条件（kombu の `redis>=6.4` など）を解決が守り、合わない組み合わせは固定したファイルに入らない
- 作り直し: 入力を直したら、リポジトリの最上位で次を流し、入力と作ったファイルを一緒にコミットする。backend のイメージ（`backend/Dockerfile` の土台＝本番と同じ Python）の使い捨てのコンテナで作る（`./backend` が `/app` に載っているので、書いたファイルがリポジトリに残る）。今の `requirements*.txt` を出力先に置いたまま流すので、今の版を優先し、入力を変えた依存とその依存だけを解決し直す
  ```bash
  docker compose run --rm --no-deps -T backend sh -c "sh scripts/compile-requirements.sh && chown --reference=requirements.in requirements.txt requirements-dev.txt"
  ```
  - 作り直しのコマンドの正は `backend/scripts/compile-requirements.sh`（CI も同じものを流す・I698）。使う pip-tools は開発用の依存（`requirements-dev.in`）に版とハッシュで固定してあり、backend のイメージに入っている。`pip-compile: not found` になるときは、イメージが古いので先にイメージを作り直す（`docs/runbooks/common-commands.md`「開発環境起動」）
  - 間接の依存もまとめて新しい版にしたいときは、スクリプトと同じ `pip-compile` を `--upgrade` を足して同じコンテナで本番用・開発用の順に流す（スクリプトは CI と共有なので書き換えない。ふつうは Dependabot に任せる）
  - Python の版を上げるとき（#554）は、`backend/Dockerfile` を変えてイメージを作り直してから流し、CI（`.github/workflows/ci.yml` の backend-lint）の `python-version` もそろえる（版によって入る依存が変わる。版がずれて部品の版が変わると、下の CI の確かめが落ちる）
- **CI のずれの確かめ（I698・I703）**: CI の backend-lint の `Lock files match inputs` の段が、今の固定と入力を写した一時のフォルダで同じスクリプトを流して作り直し、`backend/scripts/check-lock-pins.sh` で今の固定と比べる。比べないのはハッシュの行と注釈（`# via`・見出しの `with Python 3.x`）だけで、部品の行（`名前==版` と環境の条件）と、行の頭から書くオプションの行（`--index-url`・`--extra-index-url` など。依存の取り出し先を変える）は比べる（PyPI で同じ版に配布ファイルが後から足されてハッシュの行が増えても、依存を触っていない PR を落とさないため・I703）。入力だけを直して作り直しを忘れた PR は落ち、違う行がログに出る。落ちたら上のコマンドで作り直してコミットする（Dependabot の PR は Dependabot が作り直すので落ちない）。ハッシュの行は比べないので、手で書き換えないこと（上の「手で直さない」）と、コードレビューで固定ファイルの差分を見ることで守る
- 作り直した後は、イメージを作り直す（`docs/runbooks/common-commands.md`「開発環境起動」）
- Dependabot の pip の PR は、入力のファイルと作ったファイルの両方を直して届く（受け取り方は下の「届いた PR の通し方」のまま）

## Dependabot（版上げの PR）

設定は `.github/dependabot.yml`。書き間違いは pre-commit の `check-dependabot`（check-jsonschema の公式のスキーマ）が手元のコミット時と CI で止める。

### 見張るもの・見張らないもの
- 見張る: 対象と頻度の正は `.github/dependabot.yml`（ここに写さない）
  - ruff は `pre-commit` の PR だけで上がる（`pip` の依存に入れない・`docs/runbooks/pre-commit.md`「ruff の版」・I783）
- 見張らない（理由）:
  - ハーネスの道具の uv（`scripts/claude/tests`）: Dependabot の中で動く uv の版と、`pyproject.toml` の `required-version`（ぴったりの版・I211）がぶつかり、ロックファイルを作り直せない。版は onboarding.md「手元の準備（ハーネスのテスト）」の手順で手で上げる
  - 動かす環境の版を変える版上げ（python の minor 以上・node・postgres・redis の major）: `ignore` で出させない。上げるときは別のイシューを立てる

### 届き方
- minor・patch は対象ごとに 1 つの PR にまとまる（普段の版上げとセキュリティの修正の両方。画面の「Grouped security updates」は Off のままで、まとめ方はこの設定ファイルで決める）。major は 1 件ずつ
- 出たばかりの版は待つ（`cooldown`: 7 日。pip・npm の major は 14 日。ほかの対象は版の大きさ別の日数に対応していない）。セキュリティの修正は待たずに届く
- ラベル: `dependencies` と、アプリ側（pip・npm・Docker）は `track:app`、ハーネス側（GitHub Actions・pre-commit）は `track:harness`
- `target-branch` は書かない（書くとセキュリティの修正の PR にまとめ・ラベルの設定が効かない）。PR は既定のブランチ（今は develop）宛てに来る。既定のブランチを変えると、Dependabot の PR の宛先も変わる

### 届いた PR の通し方
| PR の種類 | CI | すること |
|---|---|---|
| minor・patch のまとめ／セキュリティの修正（major でも） | CI が緑 | イシュー → 計画の流れを通さず、ユーザーがマージする（自動マージは使わない） |
| 同上 | CI が赤 | マージしない。Claude が issue-bootstrap で直すイシューを立てる（タイトルに PR 番号。セキュリティの修正なら優先度を上げる） |
| major（セキュリティの修正以外） | どちらでも | マージしない。Claude が issue-bootstrap でイシューを立て（同じ系統は 1 本にまとめる。例: GitHub Actions の major・MUI）、PR にイシューの番号をコメントして閉じる。同じ系統のイシューが開いていれば、新しく立てずにそのイシューに PR の番号をコメントして閉じる |

- major の PR を開いたまま置かない理由（I784）: 開いている本数が減らず、下の「気づき方」の本数で新しい PR に気づけなくなる。閉じるときに `@dependabot ignore` は使わない（GitHub の見えない場所に保存され、イシューを片付けた後に戻し忘れる）。同じ major の次の版の PR はまた届くので、上の表のとおり閉じる
- セキュリティの修正の見分け方: PR の題・本文・ラベルに security の印があるか、`gh api repos/{owner}/{repo}/dependabot/alerts` で開いた通知の対象の依存か。App に読む権限が無く失敗したら、毎日の依存監査（`gh run list --workflow=dependency-audit.yml`）の最新の結果が緑なら、今の版の pip・npm に既知の穴は無いとみなす

### 気づき方と片付け方（I784）
- 気づく場面: 作業の始めの表示（`scripts/claude/hooks/sessionstart_context.py`）の `開いている Dependabot の PR: N 本（#…）` の行。番号だけを出す（題名は出さない）
- 1 本以上出たら、Claude はその会話で最初にユーザーへ報告して止まるとき（マージ依頼・人の手動テストの依頼・相談の答え）までに、まだ仕分けていない PR を上の表のとおり仕分ける
- マージを頼んだ PR が開いたまま残っていたら、報告の最後に `マージ待ちの Dependabot の PR: #a #b` の 1 行を添えて頼み直す（ほかの依頼と混ぜず、1 行だけ）
- マージを頼むときは、下の「続けてマージするとき（I803）」の進め方で 1 本ずつ頼む（今の develop の取り込みと CI の待ちは Claude がする。取り込みは `gh pr update-branch`。以後 Dependabot はその PR を取り込み直さないが、マージまでの間だけなので困らない）。Claude（GitHub App）の名義で `@dependabot rebase`・`@dependabot recreate` をコメントしても、Dependabot は返事をせず動かない（I784 で 10 分待って確かめた）。作り直しが要るとき（食い違いで取り込めない・中身を新しくしたい）は、ユーザーに PR へ `@dependabot recreate` のコメントを頼む
- 溜まったとき: 上の表で 1 本ずつ仕分け、結果の表（PR・中身・区分・CI・行き先）をそのイシューの記録に残す。GitHub への書き込み（コメント・閉じ・起票）は 1 件ずつ順に流し、まとめて並べて流さない（短時間の大量の書き込みで App が止められないように・I223 の前例）

- CI が緑の Dependabot の PR は、`CLAUDE.md` 絶対ルール 5（記録が残る形で進める）の例外とする。記録は PR そのもの（差分・CI の結果・Dependabot の説明）で足りる（I213 F7）

- Dependabot の PR の CI は secrets を使わない（E2E のパスワードは e2e.yml がジョブごとに作る）。pull_request で動くワークフローに secrets を足すと、Dependabot の PR の CI が落ちる（`scripts/claude/tests/test_i213_dependabot.sh` の W2 が止める）

### 続けてマージするとき（I803）
- 前提: develop のブランチ保護は「マージの前に最新の develop を取り込んでいること」を求める。1 本マージすると残りはすべて古くなるので、取り込みと CI の待ちは 1 本ずつ直列にしかできない（先に次の PR を進めても、前の PR のマージで古くなる）。ユーザーの作業は「Claude の知らせを受けて Approve & Merge を押す」だけにし、「Update branch」を押す・CI を見張る・マージしたと返信することは頼まない
- 順番: 一緒にマージすべき組（下）を先に続けて進め、ほかは PR の番号の小さい順（古い PR ほど CI の結果が古い）
- 1 本の進め方（Claude）:
  1. `bash scripts/claude/pr-base-sync.sh dependabot <番号>` を Bash ツールの `run_in_background: true` で流す（CI 待ちが前面の上限 10 分を超えうる）。Dependabot の PR か・開いているか・宛先が develop かを確かめ、古ければ GitHub の上で取り込み、PR の最新のコミットに対する CI を待ち、合格の前に状態と最新のコミットを読み直す（CI の途中で develop が進んだらやり直す）
  2. exit 0 なら、ユーザーに 1 行だけ知らせる: `#<番号>（<中身を一言>）をマージしてよい状態です。Approve & Merge をお願いします`。知らせは 1 本ずつ（マージしてよい PR は同時に 1 本しか無いので、まとめて知らせない）
  3. 続けて `bash scripts/claude/pr-base-sync.sh merged <番号>` を背景で流し、ユーザーの返信を待たずに終わりの知らせを待つ（30 秒ごとに読み、1 時間まで）
  4. exit 0（マージされた）なら次の PR の 1. へ
- 止まったとき:
  - `dependabot` の exit 1: 理由（CI が赤・取り込めない〔DIRTY〕・develop が進み続ける）を報告し、その PR は上の「届いた PR の通し方」の表の扱いに戻す（赤はイシュー・取り込めないときはユーザーに PR へ `@dependabot recreate` のコメントを頼む）。残りの PR は続ける。exit 2（状態が UNKNOWN のまま）は少し置いてやり直す
  - `merged` の exit 3（1 時間マージされない）: 知らせ直さずに会話を終える。次の会話の始めの表示（`開いている Dependabot の PR`）から続ける。exit 1（閉じられた）は次の PR へ
- 一緒にマージすべき組:
  - 基準: 同じ道具の版を 2 か所（例: e2e の npm のパッケージ `@playwright/test` と docker-compose の playwright の像）で持ち、片方だけ上がると版が食い違うもの
  - 見つけ方: 開いている PR の中身（変わったファイルと依存の名前）を見て、同じ道具の名前が 2 本に出るか
  - 扱い: 2 本を続けて進める。1 本目のマージを確かめたらすぐ 2 本目の `dependabot` を流し、知らせにも `#<1 本目> と組です` と書く。1 本目だけマージされて 2 本目が赤になったら、すぐ報告する（版が食い違ったまま develop に残るため）
  - `dependabot.yml` の対象をまたぐまとめ（multi-ecosystem groups）は使わない（組は版が上がるときだけで、この運用で足りる・I803）

### 取り込んだあと手元でやること
- `docs/runbooks/common-commands.md`「開発環境起動」のコマンドで起動し直すだけ
- ハーネスの uv・pre-commit・e2e の npm は、次の実行で自動で合わせる（`uv run --locked`・pre-commit の版ごとの環境・e2e の `npm install` と `npx playwright install chromium`）

### 固定の決まり（新しく足すときも）
- action はコミットの SHA で書き、行末に版を書く（例: `actions/checkout@<40 桁の SHA> # v4.4.0`）。Dependabot は SHA と版のコメントを一緒に上げる（W1 が止める）
- 土台イメージは「タグ＋指紋」で書く（例: `python:3.11-slim@sha256:<64 桁>`）。Dependabot は指紋の更新を PR にする（I1 が止める）。指紋は `docker buildx imagetools inspect <タグ>` の `Digest:` の値。OS の修正を急ぐときは、この値で手で上げてよい
- 例外: CI のワークフローの `services:` のイメージ（`ci.yml` の postgres・redis）は指紋で固定しない。Dependabot はワークフローの services を更新しないので、固定すると更新が届かず古いまま止まる。CI の services は毎回使い捨てで secrets を持たないので、タグのまま毎回新しいものを取る。残るリスク: タグが乗っ取られると、そのイメージが CI（develop・main への push でも動く）の中で動く。CI は最上位で `contents: read` だけなので、書き込みの権限は持たない（I213 F10・受け入れ）

- pre-commit のフックの `rev` はタグのまま書く（I784・I213 F2）。pre-commit の Dependabot は公式の説明（dependabot-core の `pre_commit`）で「開発中」とあり、SHA と行末の版（`# frozen: v0.17.6`）の書き方を上げられるかの説明が無い。上げられないまま SHA にすると版上げの PR が来なくなり、古い版で止まったことに気づけない（タグの付け替えの危険より大きい）。公式の説明が出たら見直す

### 止まったときに見る場所
- PR が来ない: Settings → Advanced Security の「Dependabot alerts」「Dependabot security updates」が On か（I213 の原因はここが無効だったこと）。Actions の「Dependabot Updates」の実行記録（対象ごとの成否とエラーの文言）
- 設定は bot から読めない（管理者権限が無い）ので、画面の確認と変更はユーザーの操作
