# I481 レビュー: アプリの「今日」を日本時間の日付にそろえ、書き方の誤りを機械で止める

## 変更概要
- 学習の分析・連続学習日数・復習の予定・監視の「今日」を `timezone.localdate()` にそろえる。ログの時刻と、ログを読む管理コマンドも時間帯のある日時にする
- ruff の `DTZ` を有効にし、ruff が見ない `.now(...).date()` を構文木のテストで止める。規約 §9・§15・§16 を直す

## 変更点
- （実装の後に書く）

## 影響範囲
- Backend/Frontend/DB/Config: Backend（`studylogs`・`accounts`・`core`）・Config（`backend/pyproject.toml`）。Frontend・DB の変更なし

## テスト結果
- 自動: CI（PR #782・コミット 6ca29e7b）の 13 件すべて pass。新しい再発防止のテスト 26 件（`studylogs`・`accounts`・`core` の `test_I481_*`）を含む。ruff の DTZ の失敗の注入（TC-14）は実装の段階で確かめた
- 手動: 人の分は無し。Claude の分（CI の結果の確かめ）は OK

## 計画との差分
- なし

## ロールバック
- PR を戻す（revert）。スキーマ・データの変更なし

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] `git push -u` の上流の設定が `.git/config` のロック（`config.lock` が残っている）で書けなかった。push はできたので、以後の push はブランチ名を明示する — ロックのファイルは別の作業のもので、消すかはユーザーの返事待ち（記憶の I734 の項）。手を出さない
- [plan] DB の控えを取った（`backup_I481_before_20261216_021250.sql`）— イシューの初めの保険（I725）。close で消す
- [plan-review] Info 3 件は直さない（TC-14 は常設にしない〔設定の写しのテストを作らない決まり〕・TC-05 の相対の時刻は実装で守る・後に回す表の行き先は retro が埋める）— 方式・範囲を変えない
- [implement] 再発防止のテストで、差し替えの時刻を本物と同じ UTC の時刻にした — 日本時間の時刻を返すと直す前のコードでも通ってしまう（false-green）と Red で分かったため
- [implement] `test_I492` の差し替え役に `target_date` の引数を足した — 2 時の集計が前の日を渡すようになったことに伴う自明な追随（計画変更記録）
- [implement] /simplify の指摘のうち、ログの時刻を記録の時刻に・`parse_timestamp` を 1 つの読み方に・監視の今日を 1 回だけ・既存の `make_problem` を使う、の 4 つを直した。サービスの `now=None` を外す案は見送った（計画で I452 の書き方に合わせると決めた）。`frozen()`・`MORNING` を共通にする案は見送った（3 ファイルの数行の重複で、アプリをまたぐ共通の部品を足すほどでない）。`views.py` の `except`／`if` をまとめる案は見送った（細かい好み）
- [test-gate] gate-check の前に、ユーザーのメモ `docs/proposals/simple_pattern_check_20261212.md`（このイシューの前からある未追跡のファイル）をいったんスクラッチパッドに移して確かめ、元に戻した — 前のイシューで決めた扱い（メモの DIRTY は移して戻す）

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement

STAGE_DONE: implement NEXT: review-gate

STAGE_DONE: review-gate NEXT: test-gate

STAGE_DONE: test-gate NEXT: retro
