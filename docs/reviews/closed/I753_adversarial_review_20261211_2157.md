# 敵対的レビュー [I753]（別プロセス・2026-12-11 21:57）

- 見た範囲: 2094d4ad34bc3b9e3fb35b0d78867204d4950e59...7e6832a001baa97c6993aedc543c3e8feb6b5dab
- 所要時間: 21 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: backend を起こして確かめた（5 秒・締め切りの外）
- 一覧: docs/plans/open/plan_I753.md の「## 必ず確かめる項目」（5 項目）
- 引き継ぎ: 引き継がない（I753_adversarial_review_20261210_1905.md の REVIEWED_COMMIT 2094d4ad34bc3b9e3fb35b0d78867204d4950e59 から HEAD までに記録の場所の外が変わった: frontend/src/pages/QuizSession.tsx frontend/src/pages/SubjectDetail.tsx frontend/src/pages/SubjectManagement.tsx frontend/src/pages/__tests__/QuizSession.test.tsx frontend/src/pages/__tests__/SubjectDetail.test.tsx frontend/src/pages/__tests__/SubjectManagement.test.tsx frontend/src/services/__tests__/subjectService.test.ts frontend/src/services/subjectService.ts）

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
| 1 | 報告あり | 17 秒 | 0 | 0 | $0.2646 | ― | ― | ― |
| 2 | 報告あり | 14 秒 | 0 | 0 | $0.2336 | ― | ― | ― |
| 3 | 報告あり | 18 秒 | 0 | 0 | $0.2338 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I753] ── 観点: ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | ロジック | `delete_subject` が捕まえるのは `RestrictedError` だけ。将来 PROTECT の外部キーができて `ProtectedError` が出ると 500 になる。ただし `atomic` の中なので、何も消えない点は保たれる。前の周と同じ指摘で、今は PROTECT が無い。 | backend/problems/services/subject_deletion.py:62 | 静的読解 |

V3 の確認結果:
- `subject.delete()` は `transaction.atomic()`（57 行）の中にある。`RestrictedError` は Collector の収集段階で出るので、削除は始まっていない。
- `SubjectInUseError` は `atomic` ブロックの内側から外へ抜ける。ブロックを抜けるときに取り消される。
- `on_commit` の登録（69 行）は `delete()` の成功後にある。失敗時は登録されず、取り置きだけが消えることもない。
- ビューは `SubjectInUseError` を 409 の `SubjectInUse` に変える（`views.py:129-130`）。
- TC-B07 は 409 の本文に加えて、次の項目を確かめている。
  - 科目が残っている。
  - 問題が 2 件ある。
  - 解答が 1 件ある。
  - 画像が 1 件ある。
  - 参照元の問題が残っている。

  取り消しは件数で確かめられている。
- この周の差分は画面側（`skipErrorToast` と「再読み込み」）だけで、この backend の経路は変わっていない。

反証失敗（新規指摘なし）。探索した攻め筋:
1. `RestrictedError` が削除の途中で出て、一部だけ消える。収集段階で出るので該当しない。
2. 例外が `atomic` の外で変換されて、取り消しが効かなくなる。例外は内側から出るので、取り消される。
3. 失敗時に `on_commit` の取り置き消去が走る。登録が `delete()` の後なので走らない。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I753] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| - | - | 新規指摘なし | - | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説:
- TC-B01 が、直す前のパターン（KEY_PREFIX つき）でも通ってしまう false-green ではないか。
  - USER=1 と OTHER=12 の両方を `_fill` で本物の Redis に実際に set している。
  - `invalidate_user_dependent_caches(USER)` の後、USER の 3 種が `(None, None, None)` であることを確かめている。
  - 消去のパターンが KEY_PREFIX を二重に付けるなど、どのキーにも当たらない形なら USER の値が残るので、テストは落ちる。
  - 文字列の組み立てを比べているわけではない。set→invalidate→get の結果を見ているので、実装の再確認にはなっていない。
- 番号の頭が同じ利用者のキーが残ることを確かめているか。
  - OTHER=12 の 3 種を値まで比べている（`['card']`、`{'total_cards': 3}`、`{'value': 1}`）。
  - パターンを `1*` のように広げると OTHER が消えて落ちる。
- 今回の差分（画面側 8 ファイル）が TC-B01 に影響しないか。
  - backend のテストと実装は今回の差分に含まれていない。前の周の確認（既知 findings）から変わっていない。

> ITEM: V1 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I753] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 要件 | `submit_answer` と `next_problem` の共通の通知を止めたので、429 や 403 のときに原因が出ず、「回答の送信に失敗しました」だけになる。コードレビューの F7 と同一なので、新規には数えない。 | QuizSession.tsx:233 | 静的読解 |

反証失敗（新規指摘なし）。探索した仮説:
- **今回の差分が backend の取り置きの扱いを変えていないか（V2・V4・V5）。**
  - 差分は frontend の 8 ファイルとドキュメントだけだった。
  - backend のキー生成・消去・組織の絞り込みは変わっていない。
  - 前の周（`closed/I753_adversarial_review_20261210_1905.md`）の確認がそのまま当てはまる。
  - TC-B03・B04・B05・B08・B09 の対象コードも差分に無い。
- **`skipErrorToast` を付けた取得の呼び出し元が、失敗の知らせを出さないものを含まないか。**
  - `getOrgSubjects` と `getSubject` の呼び出し元は `useSubjectAdmin.ts` の 2 か所だけだった（grep で確認）。
  - 計画で述べた画面は、どちらも `Alert` で失敗を出す。知らせが無くなる経路は見つからなかった。
- **401 の延長・ログイン画面への移動が止まらないか。**
  - 計画書の設計レビューで、`api.ts:127` の分岐が `handleApiError` より前にあると確認されている。この差分は触れていない。
  - 脅威モデル上、新しい入口や権限の穴は無い。

> ITEM: V2 RESULT=read
> ITEM: V4 RESULT=read
> ITEM: V5 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 7e6832a001baa97c6993aedc543c3e8feb6b5dab
ROUNDS: 1
VERDICT: OK
