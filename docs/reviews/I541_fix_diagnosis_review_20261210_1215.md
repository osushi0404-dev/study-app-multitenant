# 診断レビュー [I541]

## 指摘一覧
| 重大度 | 観点 | 指摘内容 | 該当箇所 |
|--------|------|---------|---------|
| Info | 対応方針 | F1 案 A は、`invalidate_problems_cache` が `subject_id` を無視して `problems_*` を一括で消す実装なので、そのまま有効です（cache_service.py 122–135 行）。メモの「全体の消去にはならない」は `clear_all_cache` を指すなら正しいです。ただし `problems_*` は全部消えるので、「粗く確実」という説明と合います。 | 対応方針 F1 |
| Info | 対応方針 | `transaction.on_commit` を使うので、TC-B23 は Django の TestCase 内では `captureOnCommitCallbacks(execute=True)` が要ります。現状の `perform_update` は `atomic` を抜けた後に `invalidate_cache` を呼ぶ形なので、同じく `atomic` の後に呼べば `on_commit` は不要かもしれません。`ATOMIC_REQUESTS` が有効かどうかだけ確認してください。 | F1 案 A・テスト |
| Info | 影響調査 | F2 の同型として SubjectFormDialog を調べて、範囲外と判断しています。この判断は妥当です。親の mutate が部品の外にあるため、実害がないという理由も書かれています。 | 影響調査 同型（F2） |

## 影響調査の網羅性評価
- **F1:** 科目名を返すキャッシュとして、科目の一覧、問題一覧、フロントの React Query、ダッシュボードを挙げています。統計・「はじめにすること」は F5（Low）として retro に回す扱いです。`subject_name` の出所は serializers.py の 174・323・383 行まで確認されています。ダッシュボードの selectors も科目名を出しますが、キャッシュを消す対象には入っています。
- **F2:** `SubjectDeleteDialog` の呼び出し箇所 2 か所（SubjectManagement・SubjectDetail）を挙げ、どちらも同じ直しで足りるとしています。
- 削除側が `invalidate_problem_dependent_caches` を呼んでいることもコードで確認できました（subject_deletion.py 57 行）。
- 根本原因は、更新側だけが問題一覧のキャッシュを消し漏らしたこと、確認ダイアログに処理中のガードがなかったことです。どちらも症状の言い換えではなく、コードの差に裏づけられています。
- 代替案（F1 案 B、F2 案 B）の検討と、採らない理由も示されています。

VERDICT: OK
