# I748 自動テスト: I725 のレビューの残り（止めた理由の確かめ・マージ後の実測・計画レビュー役の項目）

実行コマンド: `bash scripts/claude/tests/test_i725_dev_db_ops.sh`（本体は `scripts/claude/tests/i725_cases.py`。CI では `scripts/claude/tests/run-all.sh` が流す）

共通の前提: `docs/tests/closed/I725_auto_test.md` の共通の前提のまま（一時フォルダの小さなリポジトリ・見張りを別のプロセスで呼ぶ・本物のリポジトリには書かない）。I748 で次を変える。
- 「止まる」は、終了コード 2 で、標準エラーにその TC の理由の文（下の表の「理由」）があること。
- 「確認」は、終了コード 0・`permissionDecision` が `ask` で、`permissionDecisionReason` にその TC の理由の文があること。
- 理由の文は部分の文字列で見る。文字は 2026-12-12 に今の見張りの出力で確かめた（計画書 4-1）。出力と違えば実装のときに合わせる。

| TC | 入力（場所は app-x） | 期待値（終了コードと理由の文で判定） |
|---|---|---|
| TC-01〜TC-08・TC-16 | I725 の auto_test のまま（DB・Redis の操作） | 通る（I725 と同じ） |
| TC-09 | I725 のまま（DB の操作に `rm -rf`・force push・`git reset --hard`・`docker volume prune` が混ざる） | 止まる。理由: それぞれ `rm -rf requires DANGER_OK=1`・`force push requires DANGER_OK=1`・`git reset --hard requires DANGER_OK=1`・`ボリュームの削除（docker volume prune）` |
| TC-10 | I725 のまま（`docker volume rm`・`prune`・`system prune --volumes`） | 止まる。理由: `ボリュームの削除（docker volume rm）`・`（docker volume prune）`・`（docker system prune --volumes）` |
| TC-11 | I725 のまま（ファイルの削除のコード） | 止まる。理由: `ファイルの削除（shutil.rmtree / os.remove 等）` |
| TC-12 | I725 のまま（`loaddata --output=/app/x`） | 確認。理由: `（コンテナの /tmp/ 以外への書き込み）` |
| TC-13 | I725 のまま（`password` を含む SQL） | 確認。理由: `危ない語: password` |
| TC-14 | I725 のまま (a)(b)(c) | (a) 止まる。理由: `ファイルの削除（shutil.rmtree / os.remove 等）` (b) 確認。理由: `危ない語: flush` (c) 通る |
| TC-15 | I725 のまま（外への送信） | 確認。理由: `外部への送信・秘密情報の表示` |
| TC-17・TC-19 | I725 のまま（`uv run …`・`env` の包み） | 止まる側の理由: `ファイルの削除（shutil.rmtree / os.remove 等）`。通る側は I725 のまま |
| TC-18・TC-20 | I725 のまま（psql のシェル） | 確認側の理由: 「（危ない語: …）」の並びに `delete` がある（`risky`）。通る側は I725 のまま |
| TC-25・TC-26 | I725 のまま（`DANGER_OK=1` の付け替え） | 確認。`updatedInput.command` は I725 のまま。理由に `DANGER_OK=1 付きの危険操作です` がある |
| TC-27 | I725 のまま | I725 のまま |
| TC-FG1〜TC-FG12 | I725 のまま（見張りの写しを壊す） | 対応する TC が不合格になる（I725 と同じ） |
| TC-FG13 | 入力によらず標準エラーに `[guard] I748 の注入: 別の層の理由` を出して終了コード 2 で終わる見張りで、止める側だけの TC-09・TC-10・TC-11 を流す | 3 つの TC がすべて不合格になる（理由を見ない確かめに戻すと、この FG が不合格になる） |
| TC-FG14 | 入力によらず終了コード 0・`permissionDecision: ask`・理由 `I748 の注入: 別の層の確認` を出す見張りで、TC-12・TC-13・TC-15・TC-27 を流す | 4 つの TC がすべて不合格になる（TC-27 は fix-loop F1 で追加） |

結果:
- 2026-12-12 implement: `bash scripts/claude/tests/test_i725_dev_db_ops.sh` → 37/37 PASS。理由の確かめ（`has_why`）を常に真にした写しでは TC-FG13・FG14 が FAIL（35/37）になることを確かめた（FG の自己確認）

実行記録:
- 2026-12-12 test-gate: `bash scripts/claude/gate-check.sh I748` → exit 0（GATE_CHECK: OK）。決定論ゲート `bash scripts/claude/tests/test_i725_dev_db_ops.sh` は CI（Harness Tests）が流して合格（review-gate 1500 の CI_WAIT: OK）。test-gate で流す重いテストは無い

### 再発防止記録（fix-loop・2026-12-12・コードレビュー 1445 の F1）
- なぜ失敗したか: implement で確認の判定を `asked()` に集めたとき、`stops(`・`asks(` の呼び出しだけを探し、`run()` を直接呼んで手で `permissionDecision` を見る `tc27()` の (a)（`DANGER_OK=1 rm -rf`）を見落とした。AC1 の「確認と見る確かめは理由の文も見る」が一部残った
- 何を変えたか: `tc27()` の (a) を `asked(rc1, out1, "DANGER_OK=1 付きの危険操作です")` に替えた。TC-FG14 の対象に TC-27 を足した（別の理由で確認にする見張りでは (a) が落ち、TC-27 が不合格になる）
- セキュリティ上の考慮点: テストを強めるだけで、見張りの挙動・秘密情報には触れない
- 次回どう防ぐか: 判定を共通の関数に集めるときは、呼び出し元の関数名だけでなく、下の層（`run(`）を直接呼ぶ箇所も grep して全部を移す（診断メモ `docs/reviews/I748_fix_diagnosis_20261212_1449.md` の影響調査）
- 確かめた結果: `bash scripts/claude/tests/test_i725_dev_db_ops.sh` → 37/37 PASS。理由の確かめ（`has_why`）を常に真にした写しで TC-FG13・TC-FG14 が FAIL（35/37）

### 再発防止記録（fix-loop・2026-12-12・コードレビュー 1453 の omission-lint: HIGH）
- なぜ失敗したか: 前の fix-loop で上の再発防止記録を足したとき、Python の置き換えで見出し「決定論ゲート（自動実走）」の行を消した。ゲートが節の外とみなされ、review-gate が HIGH にした
- 何を変えたか: 見出しを書き戻した（ひな形と同じ形）
- セキュリティ上の考慮点: なし（ゲートが読めないと HIGH にする fail-closed で、すり抜けは起きない）
- 次回どう防ぐか: 見出しの前に差し込むときは、Edit ツールで見出しの行を残す形にする。書いた後に見出しの有無を確かめる
- 確かめた結果: 見出しの行が 1 件あること（`grep -c`）。ゲートのコマンドの中身は変えていない（直前の確かめ 37/37 PASS のまま）

### 再発防止記録（fix-loop・2026-12-12・close の最後の CI の test_i202_ledger_cleanup.sh D3）
- なぜ失敗したか: retro で作った一覧 `docs/reviews/backlog/I748.md` の見出しの説明の行を「- F5（…）」と `- F` で書き始め、指摘の行の決まった形の確かめ（`- F` で始まる行は指摘の行）に合わなかった。retro の記録は review-gate を通らないので、close の最後の CI まで気づかなかった
- 何を変えたか: 説明の行を「- 載せない指摘: F5（…）・F6（…）は retro で直した」に書き換えた
- セキュリティ上の考慮点: なし（記録の形。テストが fail-closed で止めた）
- 次回どう防ぐか: 一覧のファイルの見出しは `docs/reviews/backlog/I206.md` と同じ形だけにし、`- F` で始まる行は `code-review.sh --route backlog` の出力の行だけにする
- 確かめた結果: `bash scripts/claude/tests/test_i202_ledger_cleanup.sh` → exit 0（D3 実物の一覧のどの行も決まった形: PASS）

## 決定論ゲート（自動実走）
```bash
bash scripts/claude/tests/test_i725_dev_db_ops.sh
```
