# 診断レビュー [I541]

## 指摘一覧
| 重大度 | 観点 | 指摘内容 | 該当箇所 |
|--------|------|---------|---------|
| Info | 根本原因 | 原因は成立している。`SubjectFormDialog.tsx` を読んで確認した。`Dialog onClose={onClose}`（75行）と「キャンセル」の `onClick={onClose}`（112行）は、`isSubmitting` に関係なく閉じられる。保存ボタンだけが `disabled={isSubmitting}` になっている。`SubjectManagement.tsx` はこのダイアログを1つ使い回す。そのため、後から届いた `setError` や `setFormTarget(null)` が、次に開いたフォームに作用する。 | `SubjectFormDialog.tsx` 75・112行 |
| Info | 対応方針 | 案 A（`isSubmitting` 中は `close` を無効化し、「キャンセル」も `disabled` にする）は原因に合っている。案 B を採らない理由（サーバーでは保存済みなのに画面が知らせない）も妥当。テストの失敗注入（直す前に落ちることを確認する）も含まれている。 | 対応方針 |
| Info | 対応方針 | 実装では次の2点を確認するとよい。(1) `Dialog` に `disableEscapeKeyDown` を足さなくても、`onClose` 側のガードだけで Esc と背景クリックを止められる。(2) `onClose` の理由が `backdropClick` でも、同じ `close` を通す。TC-F12 で Esc も検証する計画なので、この点はカバーされる。 | 修正時の注意 |
| Info | 影響調査 | `isSubmitting` 中は `reset` が走らない。`open` と `initialValues` が変わらないためで、案 A と矛盾しない。 | `SubjectFormDialog.tsx` 56–58行 |

## 影響調査の網羅性評価
- 呼び出し箇所は一覧（`SubjectManagement.tsx` 237行）と詳細（`SubjectDetail.tsx` 185行）の2か所です。コードでも2か所だけと確認できました。診断メモの記載と一致します。
- 修正はダイアログ部品の中だけで済みます。そのため、2つの呼び出し側は同じ直しで足ります。
- 同型の削除ダイアログは TC-F10 で直し済みと書かれています。「処理中は閉じない」の考え方は、他のダイアログにも当てはまります。ただし今回の範囲は科目のフォームと削除に限られており、問題はありません。
- 詳細ページでも、保存後に呼び出し側が閉じる流れは同じです。部品内のガードで足ります。

VERDICT: OK
