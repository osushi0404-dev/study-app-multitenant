# 敵対的レビュー [I698]（別プロセス・2026-12-07 02:30）

- 見た範囲: e4f6af98b1173d9f9fad78c1e2ca84e067a501da...afc15b5601fcedd2cc104ac214a34b786671b3f8
- 所要時間: 33 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: backend を起こして確かめた（18 秒・締め切りの外）
- 一覧: docs/plans/open/plan_I698.md の「## 必ず確かめる項目」（5 項目）
- 引き継ぎ: 引き継がない（I698_adversarial_review_20261207_0100.md の REVIEWED_COMMIT e4f6af98b1173d9f9fad78c1e2ca84e067a501da から HEAD までに記録の場所の外が変わった: backend/core/tests/test_I698_broker_socket_timeout.py docs/runbooks/branch-protection-setup.md frontend/index.html frontend/public/apple-touch-icon.png frontend/public/favicon.ico frontend/public/icon-192.png frontend/public/icon-512.png frontend/public/icon-maskable-512.png frontend/public/logo192.png frontend/public/logo512.png frontend/public/manifest.json frontend/src/App.tsx frontend/src/components/Layout.tsx frontend/src/components/PageLoading.tsx frontend/src/components/RouteErrorBoundary.tsx frontend/src/components/__tests__/PageLoading.test.tsx frontend/src/components/__tests__/RouteErrorBoundary.test.tsx frontend/src/components/__tests__/TodayReviewCard.test.tsx frontend/src/components/settings/__tests__/LearningSubjectsCard.test.tsx frontend/src/components/settings/__tests__/PasskeyReauthDialog.test.tsx frontend/src/components/settings/__tests__/PasskeysCard.test.tsx frontend/src/contexts/__tests__/AuthContext.passkey.test.tsx frontend/src/contexts/__tests__/NotificationContext.test.tsx frontend/src/pages/__tests__/Dashboard.test.tsx frontend/src/pages/__tests__/Login.test.tsx frontend/src/pages/__tests__/MemberManagement.test.tsx frontend/src/pages/__tests__/PasskeySetup.test.tsx frontend/src/pages/__tests__/QuizManagement.source.test.tsx frontend/src/pages/__tests__/QuizSession.review.test.tsx frontend/src/pages/__tests__/QuizSession.source.test.tsx frontend/src/pages/__tests__/QuizSession.start.test.tsx frontend/src/pages/__tests__/QuizSession.test.tsx frontend/src/pages/__tests__/QuizSession.weak.test.tsx frontend/src/pages/__tests__/Register.test.tsx frontend/src/pages/__tests__/Settings.test.tsx frontend/src/pages/__tests__/Statistics.test.tsx frontend/src/services/__tests__/api.refresh.test.ts frontend/src/services/__tests__/auth.service.test.ts frontend/src/utils/__tests__/apiResponseUtils.test.ts frontend/src/utils/apiResponseUtils.ts frontend/vite.config.ts）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V5 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 22 秒 | 0 | 0 | $0.2807 | ― | ― | ― |
| 2 | 報告あり | 29 秒 | 0 | 0 | $0.2836 | ― | ― | ― |
| 3 | 報告あり | 18 秒 | 0 | 0 | $0.2711 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I698] ── 観点: 1. ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | - | V3 を反証できなかった。`settings.py:252-255` の `CELERY_BROKER_TRANSPORT_OPTIONS`（`socket_timeout`・`socket_connect_timeout` ともに 5 秒）は、`celery.py:16` の `config_from_object(..., namespace='CELERY')` で app に渡る。このため `start_worker` が起動前に開く `default_channel` にも上限がかかる。計画書の調査結果 1 には、返事をしない宛先では 300 秒止まり、断る宛先は 6.6 秒、名前の引けない宛先は約 9 秒で失敗したという実測がある。止まる場所も kombu の `socket_timeout = None` として特定済み。 | `backend/core/settings.py:252`、`backend/core/celery.py:16` | 静的読解のみ。実験は実行していない。 |

反証失敗（新規指摘なし）。探索した仮説:
- 設定が app に届かず上限が効かない。名前空間の対応を確認し、届くと判断した。
- 断る宛先と名前の引けない宛先は、上限の有無にかかわらず元から数秒で失敗する。実測値が計画書にあり、60 秒を超えない。
- 返事をしない宛先は、上限が 5 秒でも再接続の繰り返しで 60 秒を超えうる。TC-07 は 30 秒の枠で確かめ、診断メモに 5.21 秒で通ったという実測がある。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I698] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 2 | ペアの確かめ（TC-05）は `grep -qF` で行を探すだけなので、コメントアウトした行や別の段にある行でも合格する。計画の失敗の注入（本番用だけの監査に戻す）では落ちるので、普通の事故の範囲では実害が小さい。 | scripts/claude/tests/test_i109_dependency_audit.sh:56-61 | 静的読解 |
| Low | 2 | 再発防止のテストは `broker_connection_timeout` の既定値に頼っている。コードレビューの F5 と同じ内容で、既知の指摘。 | backend/core/tests/test_I698_broker_socket_timeout.py:49 | 既知（F5） |

新規の Critical と High はありません。

## 項目ごとの確認

**V1**
- CI の段 `Lock files match inputs` は、`backend` の中で `sh scripts/compile-requirements.sh` を流し、そのあと `git diff --exit-code -- requirements.txt requirements-dev.txt` で比べます（ci.yml:34-40）。
- TC-03 は、この計画書の記載どおり、同じスクリプトを写しに対して流す形です。比べ方も CI と同じです。
- `pip-tools` は `requirements-dev.txt` に入っているので、手前の `pip install` で入ります。
- 元ファイルだけを書き換えた写しで差分が出る、という前提は成り立ちます。
- 実験では確かめていません。

**V2**
- `pip-audit` は CI（ci.yml:32）と dependency-audit.yml:50 の両方で `-r requirements.txt -r requirements-dev.txt` を読みます。
- ペアの確かめは完全な文字列 `pip-audit -r requirements.txt -r requirements-dev.txt` を両方のファイルで探します（test_i109_dependency_audit.sh:56-57）。片方を本番用だけの監査に戻すと、`grep -qF` が外れて不合格になります。
- TC-04 は、`requirements-dev.txt` の写しに弱点のある版を足した場合です。`pip-audit` は `-r` で開発用ファイルを実際に読むので、非 0 になるはずです。
- 実験では確かめていません。

**V5**
- 宛先は `app.connection_for_write(...)` で、`config_from_object` の `namespace='CELERY'` を通ります。そのため `CELERY_BROKER_TRANSPORT_OPTIONS`（settings.py:252-255）が使われます。
- 待ち受けは受け付けるだけで何も返しません。そのため `default_channel` を開くと、kombu の `ping` が返事を待ちます。ここで止まる点が、上限の有無を見分けます。
- 設定を外すと待ちが終わらず、`worker.join(30)` が切れて `not worker.is_alive()` の assert で落ちます。診断メモの実測（`1 failed in 30.05s`）とも合います。
- 例外の型を `OperationalError` に絞っているのと、経過時間の assert があるので、同語反復にはなっていません。

> ITEM: V1 RESULT=read
> ITEM: V2 RESULT=read
> ITEM: V5 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I698] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | 3 | 反証失敗（新規指摘なし） | - | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説:
- ワークフローの権限の弱まり: `ci.yml` は `permissions: contents: read`（10〜11 行）のままで、トリガーも `push` と `pull_request` のままです。`dependency-audit.yml` の `permissions` も `contents: read`（22〜23 行）のままです。`pull_request_target` は無く、`secrets` を新しく使う箇所もありません。`SKIP: eslint` も従来のままです。
- 足した段の脅威: `sh scripts/compile-requirements.sh` は PR の中身のスクリプトを動かします。ただし、トークンは読み取りだけで、`pull_request` なので fork の PR に secrets は渡りません。この動かし方は、既存の pre-commit や pytest が PR の中身を動かすのと同じ水準です。
- スクリプトの引数の経路: 引数は CI からは渡さないので、外部の入力が入る経路はありません。

> ITEM: V4 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: afc15b5601fcedd2cc104ac214a34b786671b3f8
ROUNDS: 1
VERDICT: OK
