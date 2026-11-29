# I653 レビュー: 勉強用の 25 問の選択肢の記号の二重を直す

## 変更概要
-

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config:

## テスト結果
- 自動: CI 成功・決定論ゲート TC-01〜TC-04 とも exit 0（review-gate・2026-11-29）
- 手動: 6 は OK。1（人・勉強用のセッション）は依頼中。2〜5 は 1 の記録を読んで行う

## 計画との差分
- なし / あり（理由）

## ロールバック
-

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] 解答の履歴の比べ方を `QuizAnswer` の本人の行数と `selected_choices` のつながりの数にした — イシューの `ProblemAttempt` は無いモデルのため
- [plan] 記号を外すのは位置どおりの記号＋全角の「．」のときだけにし、合わないものは例外として承認の資料に出す — 記号の付け間違いを外して隠さないため
- [plan] 一覧 I586 F9 を同梱し、F2・F3 と `FILE=-` の行は残した — F9 だけが同じ行の直しで済むため
- [plan-review] Warning P7 を直し（4-2 に引数なしで呼べると添えた）、P4・P1 の Warning（対応は任意）は直さなかった — TC-03・TC-04 は消しただけの変更を止めるのに要り、例外の扱いは手順 4 でユーザーに聞くと書いてあるため
- [implement] /simplify の指摘（269 行と 270 行で `invalidate_problems_cache` の呼び方が食い違う）を直した。269 行の例を引数なしにし、270 行の括弧書きを消した（計画変更記録に記載）— 2 役が同じ箇所を指摘し、根の 269 行を直すほうが簡潔なため
- [implement] /simplify の指摘「#652 の一時の状態を手順書に書かない」は採らなかった — 受け入れ条件と TC-04 が「解説の改行は #652 で直る」と書くことを求めるため。#652 のマージでその文を直す
- [implement] /simplify は差分が文書の 3 行だけなので、4 観点を 2 つの点検役にまとめ、効率の観点は対象外にした — 文書には計算の無駄が無いため
- [test-gate] 手動テスト 2〜5（Claude）は、人の手動テスト 1 の記録（勉強用の `.evidence/I653/`）ができるまで行えないので未実施のまま人の分を出し、返信を受けてから行う — 2〜5 は 1 の結果を読むだけの確かめのため

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: human-test
