---
name: plan-issue
description: ユーザーが /plan-issue I### を打ったときだけ使う。ブランチ・Draft PR・計画書・テスト文書・レビュー文書を作り、そのまま proceed で計画レビュー → 実装 → レビュー → テストまで進め、人の手動テストの手前（人の分が無ければマージ依頼）で止まる。
argument-hint: "I###"
disable-model-invocation: true
---

# /plan-issue

必読:
- イシューの本文: `bash scripts/claude/issue-source.sh body $ARGUMENTS` の出力（手元のイシューファイル、無ければ GitHub の本文・`docs/runbooks/workflow.md`「イシューの置き場所」。終了コード 2 なら出力の理由をユーザーに伝えて止まる）
- docs/runbooks/plan-writing-rules.md
- rules/ultimate_django_coding_standards.md
- rules/react-coding-standards-integrated.md

### ブランチ作成・プッシュ・Draft PR（必須）
イシューの本文を読んで GitHub Issue 番号（`bash scripts/claude/issue-source.sh gh-number I${ISSUE_NUM}`）を確認した後、以下を実行する。

#### 1. ブランチ作成
`origin/develop` をベースに feature ブランチを作成（develop はチェックアウトしない。別ワークツリーが develop を使っていても失敗しないため）：
```bash
git fetch origin
git checkout --no-track -b feature/I${ISSUE_NUM}-[概要を英語化したもの] origin/develop
```
- 未コミットのイシューファイルはそのまま新ブランチへ持ち越される（新しいイシューは手元にファイルが無いので、持ち越すものは無い）。イシューファイル以外の未コミット変更は先に片付けてから実行する（`docs/runbooks/worktree.md` §3）。
- `--no-track` は上流が `origin/develop` に設定されるのを防ぐ（上流は step 2 の `git push -u` で付く）。

**ブランチ命名規則**:
- フォーマット: `feature/I{イシュー番号（I＋GitHub の番号・3 桁以上）}-{概要を英語化してケバブケース}`
- 例: `feature/I030-media-asset-models`

**概要の英語化ルール**:
- 日本語の概要をシンプルな英語に変換
- スペースは`-`（ハイフン）に変換
- 最大5単語程度に要約

#### 2. イシューファイル（または本文の写し）のコミット・プッシュ

まず、コミットするイシューファイルを決める。新しいイシュー（I427 以上で手元にファイルが無いもの）は、ここで GitHub の本文を `docs/issues/open/I${ISSUE_NUM}.md` に 1 回だけ写す（同期しない・正は GitHub・I221）。今までのイシュー（手元にファイルがあるもの）は、そのファイルのパスがそのまま出る:
```bash
bash scripts/claude/issue-source.sh snapshot I${ISSUE_NUM}
```
この 1 行を単体で流す（`$(…)` で包むとサンドボックスの中で動いて gh が失敗する・I599）。出たパスを、下の `git add` の `<イシューファイル>` にそのまま書く。終了コードが 0 でなければ止まり、出力の理由をユーザーに伝える（番号に当たるファイルが無い・PR の番号・今までの流れのイシューなど）。

**前提（invariant）**: イシューファイルは **plan-issue が feature ブランチで初コミットする**のが原則。新しいイシューは手元に未コミットのファイルを持たない（写しはこの手順で作ってすぐコミットする）。今までのイシューファイル（I427 未満）は、`/issue-bootstrap` で作ったローカル（未コミット）のまま develop 等のベースブランチへ事前コミットしない（retro/close のハンドオフでも同様）。同一ファイルシステム上の untracked ファイルは context clear をまたいでも残り、別コンテキストの plan-issue が拾える（develop 事前コミットもハンドオフ PR も不要）。

イシューが既にベースへコミット済みかを自動判定する（既コミットだと `docs: create issue` が no-op 化し `gh pr create` が「No commits between develop and feature/…」で失敗するため）。パスはバージョン非依存になるよう open/closed を明示列挙する（`**` glob は git バージョン/設定依存のため使わない）:
```bash
if git log origin/develop --oneline -- \
     "docs/issues/open/I${ISSUE_NUM}.md" "docs/issues/closed/I${ISSUE_NUM}.md" \
     "docs/issues/open/${ISSUE_NUM}.md"  "docs/issues/closed/${ISSUE_NUM}.md" | grep -q .; then
  echo "ISSUE_ALREADY_ON_BASE"   # → 既コミット経路（issue commit をスキップ）
fi
```

- **未コミット（通常）**:
  ```bash
  git add <イシューファイル>
  git commit -m "docs: create issue I${ISSUE_NUM}"   # 新しいイシューは "docs: create issue I${ISSUE_NUM}（GitHub #${ISSUE_NUM} の本文の写し）"
  git push -u origin feature/I${ISSUE_NUM}-[概要]
  ```
  → step 3 でそのまま draft PR を作成する。
- **既コミット（`ISSUE_ALREADY_ON_BASE`）**: `docs: create issue` コミットを **スキップ**する。本スキルで生成する計画書 docs（plan/tests/review）を最初のコミットとする:
  ```bash
  git add docs/plans/open/plan_I${ISSUE_NUM}.md docs/tests/open/I${ISSUE_NUM}_*.md docs/reviews/open/I${ISSUE_NUM}_review.md
  git commit -m "docs(I${ISSUE_NUM}): plan/tests/review 作成"
  git push -u origin feature/I${ISSUE_NUM}-[概要]
  ```
  → step 3 で draft PR を作成する（docs コミットが差分になるため PR 作成は成功する）。

#### 3. Draft PR 作成
（既コミット経路の場合は、上記の計画書 docs を commit・push した後に本コマンドを実行する。）
```bash
gh pr create \
  --title "feat: I${ISSUE_NUM} [イシュータイトル]" \
  --body "$(cat <<'EOF'
## 概要
I${ISSUE_NUM}: [概要]

## 関連イシュー
Closes #[GitHubイシュー番号（bash scripts/claude/issue-source.sh gh-number I${ISSUE_NUM} の出力）]
EOF
)" \
  --draft \
  --base develop
```

Draft PR 番号をイシューファイルの「## 関連資料」セクションに追記する（手元のファイルだけ。GitHub のイシュー本文は同期しない。push は上の 2 の 1 回だけで、この後の段階は手元でコミットだけ・`docs/runbooks/workflow.md`「GitHub への書き込みの時点」）:
```
- Draft PR: #XX
```

#### 4. DB の控え（保険・I725）
DB・Redis のデータの操作は承認なしで流すので、イシューの初めに今いるワークツリーの DB の控えを取る（close で消す・`docs/runbooks/danger-ops.md`「控え（I597・I725）」）。まず DB のコンテナが動いているかを見る:
```bash
docker compose ps --status running --services
```
出力に `db` の行があれば、次を単体で流す（`<番号>` は値をそのまま書く）。無ければ控えを取らずに進む（データが無いか、作り直せる状態）:
```bash
bash scripts/claude/db-backup.sh I<番号>_before
```
控えが取れなかった（非 0）ときは、理由を「## 自律判断の記録」に書いて進む（DB を消す操作の前に取り直す）。

生成物:
- docs/plans/open/plan_$ARGUMENTS.md
- docs/tests/open/$ARGUMENTS_manual_test.md
- docs/tests/open/$ARGUMENTS_auto_test.md
- docs/reviews/open/$ARGUMENTS_review.md

テスト文書（`$ARGUMENTS_manual_test.md`）の「実施者」欄は `docs/runbooks/plan-writing-rules.md`「実施者の区別」で決める（要約: 原則 Claude。Claude で確かめられるものを人に頼まない。Human にするのは、そこに挙げた観測手段を試して、どれでも観測できなかったものだけ。Human の行の備考には `試した手段: …` を必ず書く）。

テスト文書を作ったら、実施者の振り分けを判定する（0 以外なら Human の行を直してからやり直す）:
```bash
bash scripts/claude/check-manual-test-executor.sh $ARGUMENTS
```

レビュー文書（`$ARGUMENTS_review.md`）には、「## 変更概要」「## 変更点」「## 影響範囲」「## テスト結果」「## 計画との差分」「## ロールバック」に加えて、空の「## 自律判断の記録」節を作る（各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足していく）。段階の結線の行（`STAGE_DONE:`）はこのファイルの末尾に足していく。

止めてユーザーに聞くのは `docs/runbooks/workflow.md`「止めて聞く条件」に当たるときだけ。

禁止:
- コード変更（計画レビューを通す前の Edit/Write 開始は禁止。計画書・テスト文書・レビュー文書は除く）

**台帳の残りの一覧（必須・I207）**
軽い指摘の一覧（`docs/reviews/backlog/`。retro の手順 4-0 が追記する）から、計画書の変更点（実装対象）のファイルに当たる行と、ファイルの分からない行（`FILE=-`）を拾う（ファイルごとに `-e` を足す。後ろの ` |` までを付けて、別のファイル・フォルダの下の行に当たらないようにする・I208）:
```bash
grep -rnF -e "FILE=<実装対象のパス1> |" -e "FILE=<実装対象のパス2> |" -e "FILE=- |" docs/reviews/backlog/ || true
```
当たった行ごとに、このイシューで直す（同梱）か残すかを決め、計画書の「## 9. 確定事項と自律判断」に `- 一覧 <ファイル> <番号>: 同梱／残す — 理由` を 1 行ずつ書く。同梱する行は計画書の変更点に入れ、実装で直したらその行を一覧から消す（行が無くなったファイルは消す）。当たる行が無ければ「一覧の該当なし」と書く。

計画レビューの前に必ず以下を実施する:

**要件適合性・業務ロジックチェック（必須）**
計画書の変更点について以下を確認する:
- 計画書が受け入れ条件の範囲を超えた仕様追加・仕様変更を含んでいないか
- マルチテナント・組織スコープの閲覧範囲・操作範囲の制約が計画書に明示されているか（該当する場合）
- ステータス遷移・承認条件・更新可否条件が計画書で正しく定義されているか（該当する場合）
- エッジケース・境界値での業務ルールが計画書で考慮されているか

**セキュリティ・ベストプラクティスチェック（必須）**
計画書の変更点について以下を確認し、該当する項目を計画書の「## 9. 確定事項と自律判断」に記載する:
- 入力バリデーション・サニタイズの考慮が含まれているか
- 認証・認可の変更が適切に設計されているか（最小権限の原則）
- 機密データ（パスワード・トークン・個人情報）の扱いが適切か
- OWASP Top 10 関連リスク（XSS・SQLインジェクション・CSRF 等）への対策が含まれるか
- フレームワーク推奨パターン（Django セキュリティ設定・React のセキュアコーディング）に準拠しているか
- 追加・更新する依存ライブラリに既知脆弱性がないか（必要に応じて pip-audit / npm audit）
- セキュリティスキャンツールの重大度基準を計画書に明記しているか（bandit: MEDIUM以上を修正対象・LOW は # nosec で抑制、npm audit: high/critical を修正対象）
該当なし（バックエンド・フロントエンドのコード変更がない等）の場合は「セキュリティ影響なし」と明記する。

**テスト計画チェック（必須）**
計画書のテスト計画について以下を確認する:
- バグ修正の場合、再発防止テストがテスト計画に含まれているか
- テストレベルの選択（ユニット/結合/E2E の使い分け）が計画書に明示されているか
- 認証・認可・テナント境界を検証するテストケースが計画に含まれているか（認可変更がある場合）

**データ整合性・運用性・コスト設計チェック（該当する場合）**
計画書の変更点について以下を確認し、該当する場合は計画書への記載を確認する:
- DB変更がある場合: データ整合性設計（セクション10）が計画書に含まれているか
- 外部API・非同期処理・バッチがある場合: 運用設計（セクション11）が計画書に含まれているか
- 新規インフラリソース・外部サービス追加・大規模設計変更がある場合: コスト・保守見積もり（セクション12）が計画書に含まれているか
- 依存関係ファイル（requirements*.txt / package*.json）を変更する場合: Dockerfile のインストール対象・docker-compose.yml のビルドターゲットへの波及を確認し、計画書の影響範囲テーブルに記載する
該当なし（コード変更なし・既存パターンの踏襲のみ等）の場合は「P3/P5/P8 影響なし」と明記する。

**性能・UX設計チェック（該当する場合）**
計画書の変更点について以下を確認する:
- フロントエンド変更がある場合: ローディング・空状態・エラー状態の表示方針が計画書に含まれているか
- フロントエンド変更がある場合: 破壊的操作（削除等）の確認導線の設計があるか
- パフォーマンス懸念（N+1・キャッシュ・ページネーション等）が計画書で考慮されているか（大量データ・外部API連携がある場合）
- 上記のいずれかに該当する場合: セクション13（性能・UX設計）が計画書に含まれているか
該当なし（コード変更なし・UIなし・データ量や外部API懸念なし等）の場合は「P6 影響なし」と明記する。

**プライバシー・コンプライアンスチェック（該当する場合）**
計画書の変更点について以下を確認する:
- 個人情報・未成年データ・テナントデータを扱う変更がある場合: プライバシー・コンプライアンス設計（セクション15）が計画書に含まれているか（同意取得・保持期間・削除権・未成年配慮・データ所有権・目的外利用禁止・ポリシー面のテナント分離）
- 未成年データ・個人情報のテナント越境・目的外利用がある場合: 高リスク判定（I043）に該当し design-security-review 段階（I044）の対象になるため、その旨が計画書で考慮されているか
該当なし（コード変更なし・個人情報や未成年データ・テナントデータを扱わない等）の場合は「P9 影響なし」と明記する。

**設計品質チェック（必須）**
計画書の設計判断について以下を確認する:
- 旧来のアンチパターン（Django: Fat View・Raw SQL 乱用、React: Props drilling・巨大コンポーネント等）を踏襲しない設計か
- null / undefined / 空値の扱い方針が設計で統一されているか（複雑なデータ処理がある場合）
- 例外処理・エラーハンドリングの方針が計画書に含まれているか（外部API・複雑な処理がある場合）
- 設定値・定数がハードコードされない方針になっているか

**設計判断の明示チェック（必須）**
計画書に書いた設計判断（権限範囲・エラー時の挙動・ディレクトリ構成・使用ライブラリ等）を列挙し、
それぞれについて「イシューに明記されている / 仮定で決めた」を区別して計画書の「## 9. 確定事項と自律判断」に記載する。
「仮定で決めた」項目のうち、要件・基本設計・UI/UX の価値判断に当たるもの（受け入れ条件・仕様・画面の配置/文言/操作の流れを決めるもの）が 1 つでもある場合は、計画レビューの前にユーザーへ確認して止まる（止める条件 1）。技術的な仮定は Claude が決めて理由を書き、止まらない。

**文書品質ゲート（計画レビューの前に必ず自己チェック）**
以下を 1 つでも満たせない場合は、計画レビューの前に計画書・テスト文書を修正する:
- [ ] 全 API エンドポイントに URL・HTTP メソッド・レスポンス型が明記されているか
- [ ] 全 permission_classes が具体的なクラス名で記載されているか
- [ ] エラーレスポンスの HTTP ステータスコードと body 形式が明記されているか
- [ ] DB フィールドの型・制約（null/blank/on_delete）が明記されているか（DB 変更がある場合）
- [ ] 自動テストの期待値（status_code・body の具体的な値）が記載されているか
- [ ] 手動テストの期待結果が「〜できる」ではなく、具体的な画面表示・動作で記載されているか
- [ ] 計画書の各実装ステップ本文内に検証コマンドが残っていないか（ある場合は自動テスト文書のTCに昇格する）
- [ ] 作ると決めた（`docs/runbooks/plan-writing-rules.md`「決定論テストの対象の選び方」に照らした。作らないテストは消し、FG を付けない）否定・不在・回帰・無改変を検証する決定論テスト（grep 等の合否判定 TC・lint / 静的解析ツールの異常系を含む）は、失敗条件を注入して実際に不合格（NG / 非ゼロ終了）になることを確認済みか（正常系で合格するだけの false-green でないか）
- [ ] 決定論 TC の合否判定インターフェースが exit code に統一されているか（合格=exit 0・不合格=非ゼロ終了。出力値の目視比較を合否基準にせず、不在判定は `! grep -q` 等の合格=exit 0 形で書かれているか）
- [ ] 新しいテストケース（auto_test.md の TC）を追加したステップがある場合、今の時点で実行できる TC はすべて実行・記録しているか（実装の後でないと動かない TC は「実装前のため未実行」と記録する）

**この先へ続ける（必須・止まらない）**
上の文書品質ゲートを満たしたら、ユーザーの入力を待たずに先へ進む（計画の承認は待たない。計画は plan-review 段階のレビューで確かめる）。
1. 計画書・テスト文書・レビュー文書を commit する（push しない・`docs/runbooks/workflow.md`「GitHub への書き込みの時点」）。
2. `docs/reviews/open/$ARGUMENTS_review.md` の末尾に次の 1 行を足して commit する:
   ```
   STAGE_DONE: plan NEXT: plan-review
   ```
3. Skill ツールで `proceed` を呼ぶ（引数 `$ARGUMENTS`）。proceed が plan-review → （高リスクなら）design-security-review → implement → review-gate → test-gate を順に進め、人の手動テストの手前（人の分が無ければ retro・close を経てマージ依頼）で止まる。
