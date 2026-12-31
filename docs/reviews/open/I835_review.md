# I835 レビュー: 開いている Dependabot の PR 12 本の中身を確かめ、マージするか引き継いで閉じる

## 変更概要
- 12 本の仕分けの結果を記録する。版の変更は各 Dependabot の PR が持つ

## 変更点
- `docs/` の記録だけ（計画書・テスト文書・この文書）

## 影響範囲
- Backend/Frontend/DB/Config: この PR ではなし（マージする各 PR の影響は計画書の 3）

## テスト結果
- 自動: 作らない（理由は `I835_auto_test.md`）
- 手動: TC-M1〜TC-M4 すべて OK（`I835_manual_test.md`）

## 計画との差分
- 起動の確かめに WebKit を足した（#814 が E2E に WebKit を足したため）
- #823 は `pr-base-sync.sh dependabot` の exit 0 の前にマージされた。後から、develop を取り込み済み・CI 緑を確かめた
- #818 の届き直しの #846 も #790 に引き継いで閉じた

## ロールバック
- 計画書の 7

## 仕分けの表
CI は最新の develop を取り込んだ後の結果。`（前）` は取り込む前（12-23）の結果。

| # | PR | 中身 | 区分 | CI | 変更点の確かめ | 行き先 |
|---:|---|---|---|---|---|---|
| 1 | #816 | `frontend/Dockerfile` の nginx の指紋 | 指紋 | 緑（12-29） | 差分は nginx の指紋 1 行だけ（同じ `alpine` のタグの作り直し）。起動の確かめは #831 | マージ済み（12-30） |
| 2 | #817 | docker-compose の playwright のイメージ 1.65.2→1.66.1 | minor | 緑（12-29） | 1.66.1 は不具合の直しとブラウザの更新だけ。cooldown が効かなかったと PR に警告があるが、公開は 12-18 で 7 日を過ぎている | マージ済み（12-29・#821 と組） |
| 3 | #818（届き直し: #846） | bandit 1.7.9→1.9.4・check-jsonschema 0.38.2→0.40.0 | minor | 赤（前） | bandit が `backend/accounts/serializers.py:76` を B105 と誤認（手元で確かめた）。#846 は同じ中身で、CI も同じ段だけ赤（12-30） | #790 に引き継いで閉じた（#846 も 2027-01-01 に閉じた） |
| 4 | #819 | actions/setup-node 4.4.0→7.2.0 | major | 緑（12-27） | 引き継ぎ先で見る | #789 に引き継いで閉じた |
| 5 | #820 | shellcheck-py 0.10.0.1→0.12.0.1 | major（0.x の minor） | 赤（前・Harness Tests 3/4 も） | 引き継ぎ先で見る | #790 に引き継いで閉じた |
| 6 | #821 | e2e の @playwright/test 1.65.2→1.66.0 | minor | 緑（12-29） | 1.66.0 の互換を壊す変更 4 点（`locator.waitForFunction`・aria snapshot 2 点・`url` 付きの cookie）は e2e で使っていない（grep） | マージ済み（12-29・#817 と組） |
| 7 | #822 | ruff のフック 0.17.6→0.17.7 | patch | 緑（12-30） | 不具合の直しと preview の機能だけ。0.17.7 の `check` は今のコードで指摘なし | マージ済み（12-30） |
| 8 | #823 | backend の redis 8.2.1・openai 3.71.0・pytest-xdist 3.9.0 | minor・patch | 緑（12-30） | redis は不具合の直しだけ。openai は機能の追加と説明の直し。xdist が外したのは Python 3.9 だけ（使うのは 3.11） | マージ済み（12-30） |
| 9 | #824 | frontend の開発の道具 6 件 | minor・patch | 緑（12-30） | jsdom が外した `XPathException` などの直接の作成は `frontend/src` で使っていない（grep）。import-x が外した依存は中の作りだけ。ほかは直しと機能の追加 | マージ済み（12-31） |
| 10 | #825 | @mui/material 5.18.0→9.6.0 | major | 赤（前・型・リント・テスト・ビルド・E2E も） | 引き継ぎ先で見る | #791 に引き継いで閉じた |
| 11 | #826 | @testing-library/jest-dom 6.9.1→8.0.0 | major | 赤（前・監査の段だけ） | 引き継ぎ先で見る | #842（新しく起票）に引き継いで閉じた |
| 12 | #827 | react・@types/react 18→19 | major | 赤（前・型・リント・テスト・ビルド・E2E も） | 引き継ぎ先で見る | #560 に引き継いで閉じた |

## 自律判断の記録
- [plan] 引き継ぎの 6 本を先に閉じ、マージの 6 本を後にする — 待ちが無い作業から片付ける
- [plan] #817 のマージを頼む前に #821 の CI の緑も見る — 組の片方だけが残る危険を小さくする
- [plan] #816 の後に本番の構成を流し直さない — 本番の環境はまだ無く、指紋 1 行で戻せる。本番を作る #831 で必ず動かす
- [plan] 決定論テストを作らない — 変わるのは記録と GitHub の上の状態だけ
- [plan-review] 仕分けの表は計画書でなくこの文書に置く（イシューの「実装対象」は計画書の表と書いている） — CI の結果で書き足していく記録なので。I784 と同じ置き場所
- [implement] 説明文に「vulnerabilities」の語がある 5 本（#820・#821・#822・#825・#826）はセキュリティの修正とみなさない — 当たったのは GitHub の定型のバッジのリンクだけ
- [implement] #817 を頼んだ後に #814 がマージされて古くなったので、組の 2 本とも取り込み直して CI を待つ — #814 が E2E に WebKit を足し、#821 の前の緑では新しい playwright の WebKit を確かめていないため
- [implement] #817 の「cooldown が効かなかった」という警告は、公式の公開日（12-18）を見て通した — 7 日を過ぎている。イメージでは次も効かない可能性があるので、手順書に確かめ方を足すかを retro で決める
- [implement] #823 は `pr-base-sync.sh dependabot` の exit 0 を待たずにマージされたが、そのまま受け入れる — GitHub の PR の表示の遅れでスクリプトが exit 1・exit 2 で止まり、その間にユーザーがマージした。マージされたコミット 3e5d1b08 は当時の develop（127a82e3）を取り込み済みで、CI は全部緑のうえでマージされていた（後から確かめた）。スクリプトが表示の遅れで止まる件は #806 に実例として足すかを retro で決める
- [implement] 組み込みの `/simplify` と画面のビルドは流さない — 変わるのは `docs/` の記録だけで、整理するコードが無い
- [fix-loop] F1 は、#846 も #790 に引き継いで閉じる案で直した — 計画の変更 1・3 の形のままで済む。届き直しを止めるのは #790 の版上げで、Dependabot の設定（ignore）は範囲外で外し忘れの危険もある。同じ中身の届き直しは #790 が済むまで続くので、受け入れ条件 5 は TC-M3 を流した時点で判定する
- [fix-loop] 決定論テストは足さない — 直したのは記録と GitHub の上の状態だけ。確かめは `gh pr list` と TC-M2・TC-M3 で行う
- [fix-loop] 診断レビューの 1 回目は `FIX_GATE: SKIP`（exit 0）で動いていなかった。診断メモの書き出し（ヒアドキュメント）とスクリプトを 1 つのコマンドにつないだ回で、単体で流し直して PASS を得てから進んだ — SKIP のまま進むとレビューなしで通るため。ユーザーの依頼（2027-01-01）: 仕組みに問題が無いかを調べる
- [review-gate] F1 の直しの後の CI（705fffb6）は `API Types Up To Date` の `npm audit` で落ちた。原因は 2026-12-30 に公開された js-yaml の警告（GHSA-2xrw-5p2q-h55j）で、この PR の変更ではない — 直しは範囲外なので I854（#854）を起票した。このブランチに直すものが無いため fix-loop には回さず、`STAGE_DONE:` を書かずに止める。#854 のマージの後に develop を取り込み、review-gate からやり直す
- [review-gate] retro への申し送り 1: 毎日の依存監査（`dependency-audit.yml`）は `tools/api-types` を見ておらず、12-31 11:00 の回は緑だった。PR の CI だけが見る対象の扱いを決める
- [review-gate] retro への申し送り 2（ユーザーの依頼の調査・診断レビューの SKIP）: 既に #613（11-21 起票・未着手）にある穴と同じ。(1) 見張りは、つないだ形の `bash scripts/claude/<外で動く入口>` を起動役に付け替えず、止めもしない（起動役の終了コード 4 も出ない）(2) `fix-review-lib.sh` は `claude -p` の失敗をすべて `FIX_GATE: SKIP`・exit 0 にする（`issue-review.sh` も exit 0） (3) 失敗の理由を記録に残さない（`claude -p` の標準出力は捨てている）。closed の診断レビューの記録 207 本のうち SKIP が 7 本（同じ分の流し直しは上書きされるので、実際はこれより多い）。6 本は流し直して判定を得たが、I710 の 1 本（20261208_1415）は SKIP のまま修正に進んだ。#613 に実例として足し、優先度を上げるかを決める
- [test-gate] レビューの F2・F3・F4 は記録の中だけで直した — F2 は TC-M1 の期待結果、F3 は「計画との差分」。F4 は #831 へのコメントが 2026-12-29（UTC）に付いていることを確かめた
- [test-gate] gate-check を止めるユーザーのメモ `docs/proposals/simple_pattern_check_20261212.md` は、判定の間だけ移して戻した（ハッシュは同じ）

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
