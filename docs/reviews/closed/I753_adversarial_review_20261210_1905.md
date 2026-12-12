# 敵対的レビュー [I753]（別プロセス・2026-12-10 19:05）

- 見た範囲: origin/develop...2094d4ad34bc3b9e3fb35b0d78867204d4950e59
- 所要時間: 37 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: backend を起こして確かめた（19 秒・締め切りの外）
- 一覧: docs/plans/open/plan_I753.md の「## 必ず確かめる項目」（5 項目）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V5 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 18 秒 | 0 | 0 | $0.2475 | ― | ― | ― |
| 2 | 報告あり | 21 秒 | 0 | 0 | $0.2666 | ― | ― | ― |
| 3 | 報告あり | 34 秒 | 0 | 0 | $0.3483 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I753] ── 観点: ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | ロジック | `delete_subject` が捕まえるのは `RestrictedError` だけ。ほかの `ProtectedError`（PROTECT の外部キー）が将来できると 500 のままになる。何も消えない点（取り消し）は保たれる。 | backend/problems/services/subject_deletion.py | 静的読解（差分内に PROTECT の参照は見当たらない） |

V3 の確認結果は次のとおり。
- `subject.delete()` は `transaction.atomic()` の中にある。`RestrictedError` は Django の Collector の収集段階で出る。この時点では削除は始まっていないので、1 件も消えない。
- そこから `SubjectInUseError` を `atomic` の外へ投げる。ブロックを抜ける時点で、件数の数え上げなど読み取りも含めて取り消される。
- `on_commit` の登録は `delete()` の成功後なので、失敗時には登録されない。取り置きだけ消えることもない。
- ビューは `SubjectInUseError` を `SubjectInUse`（`APIException`・409）に変える。`custom_exception_handler` が 409 の枝で決まった文を返す。
- TC-B07 は、409 のステータスと本文に加えて、次の件数を確かめている。
  - 科目が残っていること
  - 問題が 2 件
  - 解答が 1 件
  - 画像が 1 件
  - 参照元の問題が残っていること

  これで取り消しを確かめられている。

反証失敗（新規の Critical/High なし）。探索した攻め筋は次の 3 つ。
1. `RestrictedError` が削除の途中で出て、部分的に消える可能性。収集段階で出るため該当しない。
2. 例外が `atomic` の外で変換されて、取り消しが効かなくなる可能性。例外は `atomic` の内側から出るので、取り消される。
3. 失敗時に `on_commit` の取り置き消去が走る可能性。登録が `delete()` の後なので、走らない。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I753] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| - | - | 新規指摘なし | - | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説は次の 3 つ。

- **TC-B01 が直す前のコードで通ってしまう（false-green）か。**
  - `test_b01_invalidates_only_that_users_keys` は、USER=1 と OTHER=12 の 2 人分を `_fill` で実際に set する。
  - 続けて `invalidate_user_dependent_caches(USER)` を呼び、USER の 3 種（復習・統計・分析）がすべて `None` になることを確かめる。
  - 直す前のパターンは `learning_app:spaced_repetition_1_*` のように KEY_PREFIX が二重に付く。django-redis の `delete_pattern` はさらに前置きを付けるので、どのキーにも当たらず USER の値が残る。
  - よって `_read(USER) == (None, None, None)` は落ちる。
  - 根拠は `cache_service.py:211-237` の set/get/invalidate が同じ `_generate_key` と同じキャッシュ alias（`default_cache`・`analytics_cache`）を使っていること。
- **「番号の頭が同じ利用者のキーが残ること」を確かめているか。**
  - 新しいパターンは `spaced_repetition_1_*` で、`spaced_repetition_12_…` には当たらない。
  - テストは OTHER=12 の 3 種がすべて残ることを値まで比較している（`['card']`、`{'total_cards': 3}`、`{'value': 1}`）。
  - パターンを `*` や `…_1*` のように広げすぎると OTHER が消えて落ちる。
  - 「何も消さない」実装と「広すぎる」実装の両方を検出できる。
- **実装の再確認だけになっていないか（tautology）。**
  - パターン文字列の組み立てを比べるのではなく、本物の Redis の `set`→`invalidate`→`get` の結果を見ている。tautology ではない。
  - autouse の fixture が全 alias を `clear()` するので、テスト間の汚染もない。
  - 弱点は 1 つ。`_delete_by_pattern` が例外を握る。ただし、握っても消去は失敗扱いになり USER の値が残るので、テストは落ちる。

> ITEM: V1 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I753] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| - | - | 反証失敗（新規指摘なし） | - | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説:
- **V2: 取り置きの取りこぼし**
  - 利用者ごとの取り置きを読み書きする呼び出しは `studylogs/services.py` の 3 か所（`get_due_cards` の 44・58 行、`get_user_statistics` の 260・278・310 行）だけでした。
  - `get_user_profile_cache` と `analytics` の読み書きは、本番コードのどこからも呼ばれていません。
  - `get_problems_cache` はキーに利用者が入る（kwargs に `user_id`）うえ、`invalidate_problem_dependent_caches` が消します。
  - 科目で古くなる利用者ごとの取り置きは、復習のカードと統計のほかにありません。TC-B03・B04 は API の応答で確かめています。
- **V4: ほかの組織の取り置き**
  - `subject_learner_ids` は `problem__subject=subject` だけで選びます。
  - 科目は組織で絞った `get_object()` と `serializer.instance` から来るので、ほかの組織のカードは選ばれません。
  - TC-B05 は `learner_b` の取り置きが残ることを確かめています。
- **V5: キーに利用者の ID が入るか**
  - `_generate_key` の呼び出し元は一覧で全部確認しました。
  - 位置引数の `user_id` は UUID を受けるようになりました。
  - `problems` の `user_id` は kwargs なので、これまでも文字列になって入っていました。
  - `None` や未知の型は `TypeError` になりますが、本番の呼び出し元で `None` が渡る箇所は見つかりませんでした。
  - 消去側は `invalidate_*` の呼び出し元（`studylogs/services.py:210-212`、`tasks.py`、`invalidate_user_dependent_caches`）をすべて確認し、どれも `user.id` を渡しています。
  - TC-B08 は同じ組織・ほかの組織の別の人の値を返さないことを API の応答で確かめています。TC-B09 は UUID が入ることと、`None`・`object()` が `TypeError` になることを確かめています。
- **実験について:** 実験は出していません。直す前のコードで TC-B08 が落ちるかは、実機では確かめていません。

その他の所見は Low で、既知の R2 と観点外の範囲です。
- 消す相手を確定前に数えるので、その後にカードを作った人の取り置きが最長 5 分残ります。これは代替台帳の F3 と同一です。
- パターンが 200 文字を超えるとハッシュに置き換わる前提は、docstring に書いてあります。

> ITEM: V2 RESULT=read
> ITEM: V4 RESULT=read
> ITEM: V5 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 2094d4ad34bc3b9e3fb35b0d78867204d4950e59
ROUNDS: 1
VERDICT: OK
