# 診断レビュー [I753]
## 指摘一覧
| 重大度 | 観点 | 指摘内容 | 該当箇所 |
|--------|------|---------|---------|
| Info | 根本原因 | 診断どおりに成立している。`handleApiError` は `skipErrorToast` が無いと 409 を `default` の枝に落とし、「予期しないエラーが発生しました」を出す（`api.ts` 202〜245 行）。`SubjectDeleteDialog.onError` は常に自分のトーストも出す（52〜55 行）。このため 2 つ重なる。`deleteSubject` には `skipErrorToast` が付いていない（`subjectService.ts` 96〜98 行）。 | api.ts / SubjectDeleteDialog.tsx |
| Info | 対応方針 | 案 A（1 行）は妥当。同じ形の先行例が `mediaService` と `quizSession.ts` にあり、`skipErrorToast` の分岐は `handleApiError` の先頭にある。案 B は画面全体の 409 に影響するので不採用でよい。案 C は共通の文が残るので不採用でよい。推奨の理由は示されている。 | 対応方針 |
| Info | 対応方針 | 案 A で 403・404・500 などの共通トーストも消える。ダイアログの `extractApiErrorMessage` が代わりの文か「科目の削除に失敗しました」を必ず出すので、知らせは消えない。ただしネットワークエラーやタイムアウトでは、固有の文（「ネットワークエラーが発生しました」など）がダイアログの汎用文に置き換わる。この点は計画かテストの注記に 1 行あるとよい。 | 対応方針 |
| Info | 影響調査 | `updateSubject`・`createSubject` に同型の重なりがあり、止める指摘の範囲外として retro に回す判断は fix-loop の決まりに合う。ただし retro に確実に載せること。 | 影響調査 |

## 影響調査の網羅性評価
- 呼び出し箇所: grep で確認した。非テストの `SubjectService.deleteSubject` の呼び出しは `useDeleteSubject` だけで、使うのは `SubjectDeleteDialog` だけだった。`quiz.service.ts` の `deleteSubject` は別物で、診断メモの調査対象外だが影響しない。
- 同型バグ: 同じ subject 系の更新・作成を挙げて、扱いを決めている。
- 波及: `skipErrorToast` は通知だけを止める。例外は呼ぶ側に届く。401 の延長や認証失敗の処理は `handleApiError` の外にある。
- テスト: `skipErrorToast: true` を付けたことを確かめるテストを足し、付けないと落ちることまで確かめる方針で妥当。

VERDICT: OK
