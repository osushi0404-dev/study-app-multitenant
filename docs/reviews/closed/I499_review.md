# I499 レビュー: celery・celery-beat が起動直後に落ちる問題を直し、backend の依存を全部固定する

## 変更概要
- celery・celery-beat が起動直後に落ちていた（kombu 5.7.0 と固定の redis 5.0.1 が合わない）のを直した。redis を 8.1.0 に上げ、`celery[redis]` と書いて解決に組み合わせを守らせ、backend の依存を間接の依存まで全部、版とハッシュで固定した
- ずれの再発を CI のテスト（ワーカーを起動して本物の Redis でタスクを往復）で止め、celery・celery-beat の healthcheck で止まったことを `docker compose ps` に出すようにした

## 変更点
- `backend/requirements.in`・`backend/requirements-dev.in`（新規）: 直接の依存だけを書く入力
- `backend/requirements.txt`・`backend/requirements-dev.txt`: pip-compile（ハッシュ付き）で作った固定（67 個・37 個）
- `backend/core/tests/test_I499_celery_worker_redis.py`（新規）: TC-01
- `docker-compose.yml`: celery・celery-beat の healthcheck
- `docs/runbooks/dependency-audit.md`: 「backend の依存の固定（I499）」の節

## 影響範囲
- Backend/Frontend/DB/Config: Backend は依存の版（redis 5.0.1 → 8.1.0。ほかは今の版のまま固定）とテスト 1 本。Frontend・DB はなし。Config は compose の healthcheck。Dockerfile・CI・Dependabot の設定は変えていない。取り込んだ後は `docker compose up -d --build` でイメージの作り直しが要る

## テスト結果
- 自動: CI 緑（PR #697・`5b258837`）。TC-01（ワーカーの往復）は implement で Red→Green・失敗の注入で `1 failed` を確認。TC-03 の監査・TC-04 の作り直しの一致も OK（`docs/tests/closed/I499_auto_test.md`）
- 手動: No.1〜No.5 すべて OK（Claude・2026-12-05）。起動して healthy・Redis を止めると unhealthy・戻すと healthy・本番イメージは kombu 5.7.0／redis 8.1.0・固定の漏れ 0 とハッシュの無い行で pip が止まる・`/health/` 200（`docs/tests/closed/I499_manual_test.md`）

## 計画との差分
- あり: 手順書の作り直しのコマンドを、土台のイメージを写した `docker run python:3.11-slim@sha256:…` から `docker compose run --rm --no-deps -T backend` に替えた（`/simplify` の指摘・出力は同じ。計画変更記録に記載）。計画レビューの Warning 3 件の反映（TC-04・手動 No.4・R2）

## 振り返り

### かんたんなまとめ

**良かった点**
- 設計の確認（grill-me）の段階で、実際に依存の解決と脆弱性の監査を流しました。そのため、イシュー本文の「redis 6.1 以上」が実は「6.4 以上」だと分かりました。計画の前の試し（使い捨てのコンテナでの固定・キャッシュの読み書き・ワーカーの往復・直す前の組み合わせで落ちること）で、計画どおりの実装が 1 回で通りました
- 原因を「版を上げる」だけで終わらせませんでした。「celery が redis を使う」ことを依存の書き方（`celery[redis]`）で伝え、解決の仕組みそのものが合わない組み合わせを入れないようにしました（同じ壊れ方の再発を断つ直し方）
- CI の定義（安全装置）を変えずに、今ある CI の Redis と pytest で確かめられる形にしたので、あなたに止めて聞く場面がありませんでした

**今回の問題への直接の対処**
- レビューで止めなかった軽い指摘 4 件（Redis が無い環境でテストが止まりうる・開発用の依存を監査していない・healthcheck が遅い環境で誤って異常になりうる・本番用と開発用の共通の依存がずれうる）と、マージ後に Dependabot が新しい形の依存ファイルを作り直せるかの確認を、1 つの後続のイシュー #698 にまとめました。どれも今回の受け入れ条件は満たしていて、直すかどうかの判断に実測や設定の変更の確認が要るためです

**同じ問題を次回から防ぐ改善**
- `/plan-issue` の手順が示す「PR を作るコマンド」の書き方（本文をコマンドの中で組み立てる形）は、この環境の守り（サンドボックス）の中で動いて失敗しました。本文をファイルで渡す形に替えて通しましたが、手順の例そのものが古いままです。→ 同じ種類の問題（スキル・手順書の、外に出られない書き方）を直すイシュー #538 に、この例を追加しました
- docker のコマンドを `&&` でつないだり、繰り返しの中で使ったりすると、守りの中で動いて失敗しました（単体で流し直すと通りました）。待ちの繰り返しは 5 分を使い切ってから失敗に気づきました。→ つないだ形をその場で止めて案内するイシュー #613 に、docker の場合を追加しました

### 詳細版

#### 良かった点
- grill-me でツール（pip の試し解決・pip-audit）を実際に流し、AC と版の条件（kombu の `redis>=6.4,<9`）を確定した
- 計画前のスパイク（`docs/plans/closed/plan_I499.md` の調査結果 7）で、固定・ハッシュ・`celery[redis]` の効き方・テストの形・healthcheck のコマンド・失敗の注入まで確かめ、implement での計画変更は手順書のコマンドの形 1 件だけだった
- `.github/` を変えない設計を選び、止める条件 2 に当たらずに最後まで進んだ

#### 是正処置（Corrective）
| # | カテゴリ | 根本原因 | 対処内容 |
|---|---------|---------|---------|
| C1 | 予期しない問題・成果 | コードレビューの台帳の F1〜F4 は止める条件に当たらず、計画の後に回す項目（Dependabot のマージ後の確認）はこの PR の中で確かめられない | 後続のイシュー #698（I698）にまとめて起票 |

#### 予防処置（Preventive）
| # | カテゴリ | 根本原因 | 予防策 | 対象ファイル |
|---|---------|---------|--------|------------|
| P1 | スキル・規約 | スキルの例のコマンドが、サンドボックスの外に出られない書き方（コマンドの置き換えで本文を組み立てる）のまま残っている | 既存イシュー #538 に同梱（plan-issue の Draft PR の作成を `--body-file` にし、書き足しを決定論で止める対象に入れる） | `.claude/skills/plan-issue/SKILL.md` |
| P2 | 予期しない問題 | 外で動くコマンドをつないだ形で流すと、その場で止まらずサンドボックスの中の失敗として終わる | 既存イシュー #613 に同梱（docker・docker compose もその場で止めて単体で流し直す案内の対象にし、待ちの書き方を手順書に書く） | `scripts/claude/hooks/pretooluse_guard.py`・`docs/runbooks/danger-ops.md` |

#### なぜを繰り返す原因分析（P1・P2）
- Why 1: なぜコマンドが失敗したか → サンドボックスの中で動き、App の鍵・`.env`・docker のソケットに届かなかった
- Why 2: なぜ中で動いたか → 外に出す仕組み（起動役・`excludedCommands`）は単体の形だけを外に出し、置き換え・つなぎ・繰り返しの形は中で動く
- Why 3: なぜその形で流したか → スキルの例（P1）がその形で書かれている／つないだ形を流したときにその場で止める仕組みが無い（P2）
- 根本原因（イシュー固有の文脈を除いても成立）: 「スキル・手順書の例と、流したコマンドの形を、外に出す仕組みの決まりと機械で突き合わせていない」→ 既存の #538（例の書き方を決定論で止める）・#613（流した形をその場で止める）がちょうどこの 2 か所を扱うので同梱
- 実害: 1 回ずつの失敗と流し直し・待ちの 5 分の空振り（手戻りは小さいが、毎回のイシューで起こりうる）

#### 見送り
- テスト用にスパイクのファイルを bind mount 越しに一時的にリポジトリへ置いた件 — すぐ消し、`git status` で残っていないことを確かめた。一度きりで実害なし
- 計画レビューの TC-04・手動 No.4 の Warning — 計画レビューがその場で捕まえ、手戻りなし（4 問の 2）

#### 観点ごとの確認
- 成果: 受け入れ条件 8 項目を満たした（自動・手動テストの記録の通り）
- セキュリティ: アプリのコードの変更なし。依存は pip-audit で 0 件。ハッシュの固定で供給網の守りが強くなった。security-review は対象外（高リスク No）なので残余リスクの処遇・設計ルールの昇格はスキップ
- ベストプラクティス・モダン開発: 規約 §0（最新の安定版）・§1（Celery＋Redis）に沿う。N+1・API・アクセシビリティの変更なし
- 指示ファイル: レビュー役の観点に足すものなし（今回の問題はレビューではなく、コマンドの書き方と依存の宣言の仕方。依存の宣言の決まりは手順書の新しい節に書いた）

## ロールバック
- この PR を revert し、`docker compose up -d --build` でイメージを作り直す（計画書 7）

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] redis は 8.1.0（「公開から 2 週間以上」の中の最新の安定版。8.2.0 は 11-23 公開で当たらない）— kombu 5.7 の条件 `>=6.4,<9` を満たし、スパイクでキャッシュとワーカーの動きを確かめた
- [plan] 固定は pip-tools の pip-compile・ハッシュ付き・`celery[redis]` と書く — Dependabot が公式に扱う形で、ファイル名・Dockerfile・CI を変えずに済む。ハッシュで固定していない依存を pip が止め、`celery[redis]` で合わない組み合わせを解決が入れない
- [plan] ワーカーの確かめは pytest のテストにし、`.github/workflows/` は変えない — CI に Redis がもうあり、安全装置（GitHub Actions）の変更を避けられる
- [plan-review] 計画レビューの Warning 3 件（TC-04・手動 No.4・R2）を文書に反映し、再レビューはしない — 方式・範囲・受け入れ条件を変えない追記のため（計画変更記録に記載）
- [implement] `/simplify` の指摘のうち、テストの二重の import と長い説明・入力のファイルの説明の重複・手順書のイメージの指紋の写しを直した — 重複を減らし、Dockerfile と手順書の食い違いをなくすため（計画変更記録に記載）
- [implement] `/simplify` の指摘のうち次は直さない: `requirements.in` から `redis` を外す（外すと公開から 2 週間たっていない 8.2.0 が選ばれ、計画の版の決まりに反する）／入力と固定のずれの CI の確かめ（計画の R3 で受け入れ。`.github`・pre-commit の安全装置の変更が要る）／Redis のサービスの healthcheck と beat の見方の変更・healthcheck の間隔を延ばす・compose のアンカー（範囲の外か、計画で決めた値と既存の書き方にそろえたもの。beat の確かめは kombu の部品を通るので、今回の VersionMismatch も見つける）／テストに印を付けて普段の実行から外す（計画どおり CI で毎回流す）／Redis が無いときの再試行の短縮（R7 で受け入れ）
- [review-gate] コードレビュー OK（CI 緑・敵対的レビューは不要）。台帳の F1（Medium・R7 で受け入れ済み・止めない）・F2〜F4（Low）は直さず retro に回す — スクリプトが止める指摘なしと判定したため（`docs/reviews/closed/I499_code_review_20261205_0256.md`）
- [test-gate] 手動テスト No.1〜No.5 を Claude が行い全部 OK。人の手動テストは無いので retro へ — No.2 の待ちの繰り返しはサンドボックスの中で docker に届かず空振りしたので、`docker compose ps` を単体で流し直して確かめた
- [retro] 台帳の残り: F1・F2・F3・F4 → #698（I698・後続のイシュー。スクリプトの振り分けはすべて「アプリ本体」で後続イシュー。判定の仕組み・SECURITY=yes の行は無いので最優先の書き込みは無い）。一覧（backlog）に回す行は 0 件
- [retro] 計画の後に回した項目: Dependabot のマージ後の確認 → #698（台帳の残りと同じイシューにまとめた）
- [retro] 改善案: P1（スキルの例が外に出られない書き方）→ #538 にコメントで同梱／P2（docker をつないだ形がその場で止まらない）→ #613 にコメントで同梱／スパイクのファイルの一時的な置き場所・計画レビューで捕まった Warning → 見送り（実害なし・その場で捕まった）
- [close] develop の取り込みは不要（`pr-base-sync.sh sync` が「追従不要」）。gate-check OK の後に記録を closed へ移し、計画書・レビュー文書の記録への参照を closed 向きに直した — 記録の場所だけの変更のため

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
STAGE_DONE: retro NEXT: close
STAGE_DONE: close NEXT: merge
