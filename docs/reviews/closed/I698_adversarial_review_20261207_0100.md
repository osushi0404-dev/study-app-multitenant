# 敵対的レビュー [I698]（別プロセス・2026-12-07 01:00）

- 見た範囲: origin/develop...e4f6af98b1173d9f9fad78c1e2ca84e067a501da
- 所要時間: 27 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: backend を起こして確かめた（32 秒・締め切りの外）
- 一覧: docs/plans/open/plan_I698.md の「## 必ず確かめる項目」（4 項目）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 16 秒 | 0 | 0 | $0.2348 | ― | ― | ― |
| 2 | 報告あり | 23 秒 | 0 | 0 | $0.2522 | ― | ― | ― |
| 3 | 報告あり | 18 秒 | 0 | 0 | $0.2410 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I698] ── 観点: ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | ロジック回避 | 反証失敗（新規指摘なし） | backend/core/settings.py:250-255 | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説は次のとおり。

- **設定が効かない可能性**: `backend/core/celery.py:16` は `config_from_object('django.conf:settings', namespace='CELERY')` を使っている。このため `CELERY_BROKER_TRANSPORT_OPTIONS` は `broker_transport_options` に対応する。調査結果 1 で実証した設定（`app.conf.broker_transport_options = {...}`）と同じ値になる。
- **テストの待ちが別の経路で残る可能性**: 止まる場所は `_start_worker_thread` の `conn.default_channel` への接続（PING の待ち）と、計画書は特定している。この経路には `socket_timeout` が効く。TC-01 の記録では 3 通りとも 60 秒未満で失敗している（7 秒・8 秒・8 秒）。
- **正常時の誤失敗**: 5 秒の上限が、無音の接続を誤って切る可能性がある。これは手動 No.2 が確かめる項目で、ロジックの抜け道ではない。コードレビューの指摘（pub/sub の無音）と同じ話なので再報告しない。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I698] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 2 | TC-05 の確かめは、ワークフロー全体を `grep -qF` で探すだけで、`pip-audit` の段の中かどうかは見ていない。同じ文字列をコメントに残すと、コマンドを戻しても通る。普通の書き方の事故ではほぼ起きない。 | scripts/claude/tests/test_i109_dependency_audit.sh:56-58 | 静的読解 |

反証失敗（新規の Critical/High なし）。探索した攻め筋は次の 3 つ。

- **V1（CI と注入が同じスクリプト・同じ比べ方か）**
  - CI の `Lock files match inputs` の段と TC-03 は、どちらも `compile-requirements.sh` を流す。
  - TC-03 は引数にフォルダを渡し、スクリプト内で `cd` して `requirements.in` から作り直すので、出力先の名前は CI と同じになる。
  - CI は `git diff --exit-code`、TC-03 は `diff -q` で比べる。どちらも「差分があれば非 0」で、向きが同じ。
  - CI の段が実際に `pip-compile` を使えるかも確かめた。`pip install -r backend/requirements-dev.txt`（ci.yml:25）が pip-tools を入れるので、段は成立する。
  - したがって、注入が CI と別の経路を通っているとは言えない。
- **V2（開発用の依存を本当に監査しているか）**
  - TC-04(b) は、どちらのファイルにも無い部品（jinja2）を `-r requirements.txt -r requirements-dev.txt` の形で監査にかけて、非 0 になることを確かめている。実際の CI のコマンドと同じ形なので、「本番用だけを見ている」状態で通る恐れは小さい。
  - TC-05 は、探す文字列を長い形に直した。短い `pip-audit -r requirements.txt` に戻すと、長い文字列が見つからず落ちる。
  - 残る弱点は上の Low の 1 件だけ。
- **TC-06 が CI 上では落ちる側を確かめていない点**
  - 計画書が TC-03 で代える理由を明記している。同じスクリプトを使っているので、代わりとして成り立つ。

> ITEM: V1 RESULT=read
> ITEM: V2 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I698] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 脅威モデル | 新しい段は、PR が書き換えられるスクリプトと入力ファイルを CI で動かす。ただし同じジョブはすでに `pip install -r requirements-dev.txt` と pre-commit で PR の中身を動かしている。トークンは `contents: read` のままで、新たに得る権限は無い。Low として扱い、件数には数えない。 | ci.yml:34-40 | 静的読解。差分と ci.yml の先頭 60 行を読んだ。 |

V4 は次の理由で満たしている。
- `permissions` は最上位の `contents: read` のままで、差分に変更が無い。
- トリガーは `push`・`pull_request` のままで、`pull_request_target` は足していない。
- 新しい段に `env` と secrets は無い。
- `SKIP: eslint` は pre-commit の段に残っていて、差分に変更が無い。
- `dependency-audit.yml` の差分は `pip-audit` の 1 行だけで、`permissions`・トリガー・secrets は変わっていない。

反証失敗（新規指摘なし）。探索した仮説は次の 3 つ。
1. `permissions` を広げる変更や secrets の混入が、差分や ci.yml の本文のどこかにあるか。→ 無い。
2. 新しい段（`compile-requirements.sh`）でトークンが漏れるか。同じジョブの `checkout` は `persist-credentials` の既定が true なので、`.git/config` にトークンが残る。このトークンは読み取り専用で、既存の pre-commit や pytest でも PR の中身が動くから、新しい権限は増えない。
3. 入力を書き換える PR による供給網リスク。pip-tools は版とハッシュで固定してあり、既定の PyPI のみを使う。固定ファイルとの差分があれば CI が落ちる。

既知 findings の台帳 F1 は、ハッシュ行が増えて差分が出る点で、観点 2 の範囲に近い。既知として再報告しない。

> ITEM: V4 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: e4f6af98b1173d9f9fad78c1e2ca84e067a501da
ROUNDS: 1
VERDICT: OK
