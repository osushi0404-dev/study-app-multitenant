# I698 レビュー: I499 のレビューの残り（celery のテストの待ちの上限・開発用の依存の監査・入力と固定のずれの確かめ）

## 変更概要
- I499 のレビューの残り: celery のブローカーに 5 秒の待ちの上限・開発用の依存の監査・依存の入力と固定のずれの確かめ（CI）。healthcheck は実測で変えない。Dependabot の初回は成功（#701）

## 変更点
- `backend/core/settings.py`・`backend/core/tests/test_I698_broker_socket_timeout.py`（新規・再発防止のテスト）・`backend/scripts/compile-requirements.sh`（新規）・`backend/requirements-dev.in`／`.txt`・`.github/workflows/ci.yml`・`.github/workflows/dependency-audit.yml`・`scripts/claude/tests/test_i109_dependency_audit.sh`・`docs/runbooks/dependency-audit.md`・`.secrets.baseline`（行番号だけ）

## 影響範囲
- Backend/Frontend/DB/Config: Backend（Celery のブローカーの設定・開発用の依存）／Frontend なし／DB なし／Config（CI の 2 つのワークフロー）

## テスト結果
- 自動: TC-01〜TC-06 OK（TC-01・03・04・05 は implement で 1 回・TC-02・06 は PR #702 の CI）
- 手動: No.1〜No.3 OK（Claude・2026-12-07 test-gate）
- 2 回目（再発防止のテスト TC-07 の追加後）: CI 全部合格（Backend Tests 964 passed・TC-07 を含む）。手元でも TC-07 は今の設定で `1 passed in 5.21s`、上限を外した写しで `1 failed in 30.05s`

## 計画との差分
- あり: スクリプトの 2 行を繰り返しにまとめた・`.secrets.baseline` の行番号の更新（計画変更記録と自律判断の記録）

## ロールバック
- PR を revert し、手元の backend・celery・celery-beat のイメージを作り直す

## 振り返り

### かんたんなまとめ
**良かった点**
- 直す前に測ったので、本当の原因が分かりました。イシューでは「つなぎ直しの設定」が原因だと見ていましたが、測ると「返事を待つ時間に上限が無いこと」が原因でした。テストだけでなく本番のワーカーにも同じ穴があったので、設定 1 か所で両方を直せました。
- 新しい CI の確かめが、Dependabot が出す版上げの PR（#701）を誤って落とさないことを、入れる前に本物のファイルで確かめました。後から CI が急に赤くなる事故を防げます。
- grill-me の段階で、開発用の部品の検査を実際に流しました（0 件）。「CI に足したら落ちる」という見込み違いが起きませんでした。

**今回の問題への直接の対処**
- 新しい「ずれの確かめ」には、まだ穴が 1 つあります。PyPI で、すでにある版に後から配布ファイルが足されると、依存を触っていない PR でも落ちる可能性があります（コードレビューが見つけました。まだ起きてはいません）。キャッシュと結果の保存先の Redis にも、待ちの上限がまだありません。→ どちらも I703（#703）にまとめて起票しました。CI の変え方とキャッシュが失敗したときの振る舞いは、ユーザーの判断が要るので grill-me から始めます。

**同じ問題を次回から防ぐ改善**
- 新しく足す決まりはありません。今回つまずきかけた点（原因の見立て違い）は、受け入れ条件の「実測してから直し方を決める」で、その場で捕まりました。

### 詳細
#### 良かった点
- 実測（返事をしない待ち受けを立てて再現）で根本原因をソケットの上限の無さと特定し、本番の設定 1 か所で直した（規約 §14 にも合う）
- ずれの確かめを develop と Dependabot の PR #701 の写しで事前に実証した（誤って落とさない・失敗の注入で落ちる）
- grill-me でツール（pip-audit）を実際に流して受け入れ条件の達成可能性を確定した

#### 是正処置（Corrective）
| # | カテゴリ | 根本原因 | 対処内容 |
|---|---------|---------|---------|
| C1 | 技術選択 | ずれの確かめがハッシュの行まで比べており、固定した版に PyPI で後から配布ファイルが足されると誤検知しうる（台帳 F1） | #703 に起票（比べ方は grill-me で決める） |
| C2 | ベストプラクティス | Redis のほかの接続（結果の保存先・django-redis のキャッシュ）に待ちの上限が無い（計画の後に回した項目・台帳 F3・規約 §14） | #703 に起票 |
| C3 | 技術選択 | 作り直しのスクリプトが空の引数で既定のフォルダに切り替わる（台帳 F2）・ペアの確かめが段の中を見ていない（敵対的レビューの Low） | #703 に同じく起票 |

#### 予防処置（Preventive）
| # | カテゴリ | 根本原因 | 予防策 | 対象ファイル |
|---|---------|---------|--------|------------|
| - | - | 該当なし（見立て違いは受け入れ条件の「実測してから決める」でその場で捕まり、手戻りが無かった） | - | - |

#### 見送り
- イシューの根本原因の見立て違い: 既存の決まりで捕まり実害なし
- 試しの作業フォルダが残った件: 実害は軽く、見張りが正しく止めた
- 敵対的レビューの Low（PR の中身のスクリプトを CI で動かす）: 既存のジョブと同じ権限で増える危険が無い

### 2 回目（close の後に再発防止のテストを足した分）
かんたんなまとめ:
- 良かった点: ユーザーの確認で見つかった漏れを、直す前の状態で落ちることまで確かめてから足せた（設定を外すと 30 秒で落ち、ある状態では 5 秒で通る）。直しと守りが同じ PR に入った
- 今回の問題への直接の対処: 直したバグを確かめるテストを常設していなかった。計画で「設定の値を写すだけのテスト」と見なし、作らない側に当てたため。→ TC-07 を足した
- 同じ問題を次回から防ぐ改善: 直し方が設定 1 つだと、その再発防止のテストが「値を写すテスト」に見えて作らない側に寄る。テストの選び方の手順書には、両方に当たりそうなときの見分け方が無く、計画レビュー役にもその観点が無い。→ #594 に、手順書の例の書き足し・計画レビュー役の観点・問題集の 1 問として同梱した

詳細版:
| # | カテゴリ | 根本原因 | 対処内容 / 予防策 | 対象ファイル |
|---|---------|---------|------------------|------------|
| C1 | 是正 | 再発防止のテストの常設漏れ | TC-07 `backend/core/tests/test_I698_broker_socket_timeout.py` を足した（失敗の注入つき） | backend/core/tests/ |
| P1 | 予防（#594 に同梱） | 「決定論テストの対象の選び方」で「作らない（設定の値の照合）」と「作る（再発防止）」の両方に当たりそうなときの見分け方が無い・計画レビュー役の観点にも無い | 手順書の「作らない」の例に「壊れる条件を作って振る舞いを確かめるものは作る」を足す・plan-reviewer にバグ修正で再発防止テストを作らない理由の確認を足す・問題集の 1 問にする | docs/runbooks/plan-writing-rules.md・.claude/agents/plan-reviewer.md |

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] F1 をテストでなく本番の設定（`CELERY_BROKER_TRANSPORT_OPTIONS` の `socket_timeout`・`socket_connect_timeout` 5 秒）で直す — 実測で原因が再試行でなくソケットの上限の無さと分かり、本番の送り手・ワーカーにも同じ穴がある（規約 §14）
- [plan] 作り直しのコマンドを `backend/scripts/compile-requirements.sh` の 1 か所にし、pip-tools 7.7.0 を開発用の依存に固定する — 手順書と CI の食い違いを無くし、CI で固定していない道具を入れない
- [plan] 監査は `pip-audit -r requirements.txt -r requirements-dev.txt` の 1 つのコマンドにする — 開発用を本番用の版と一緒に解決して監査でき、ペアの確かめも 1 つの文字列で済む
- [plan] F3（healthcheck）は変えない — 実測 0.6〜0.8 秒で上限 20 秒に十分の余裕がある
- [plan-review] 計画レビューの Warning 2 件を直して再レビューはしない — 範囲の広がりを計画変更記録に明記・手動 No.2（5 分以上の無音の後のログ）を足しただけで、方式・範囲・受け入れ条件は変えない。Info の TC-01 のコマンドは実装のときに結果欄に書く
- [design-security-review] Blocker・High なし（Low 7 件）で実装へ進む — API・権限・データの変更が無く、ワークフローは `contents: read`・secrets なしのまま。守る条件は V4 と TC-01・03・04・05 で確かめる
- [implement] `/simplify` の指摘のうち、スクリプトの 2 行の繰り返し化と手順書の `--upgrade` の案内だけを直した — 結果のファイルは同じ。見送り: `pip-audit --disable-pip`・CI のキャッシュの鍵・ずれの確かめをパスで絞る・`pip install` の 1 本化（効率の観点）は、監査のコマンドと CI の動きを計画から変えるため（ずれの確かめは Python の版のずれも拾うので毎回流す）。結果の保存先とキャッシュの Redis の上限（直す深さの観点）は計画の「後に回す項目」へ
- [implement] `.secrets.baseline` の行番号の更新を一緒にコミットした — `ci.yml` に段を足して既存の行（CI のテスト用 DB のパスワード）が 50 行目から 58 行目に動き、detect-secrets のフックが控えを書き直したため（新しい秘密は足していない）
- [review-gate] 基本レビュー OK（CI 緑・止める指摘なし。台帳の F1 Medium〔固定済みの版に後から wheel が増えるとハッシュ行が増え、ずれの確かめが関係の無い PR を落としうる〕・F2・F3 Low は再現なしで止めない → retro）。敵対的レビュー 1 周目 OK（V1〜V4 確認済み・Low 2 件は retro）
- [retro] 台帳の残り 3 件: F1（Medium・guard）・F2（Low・アプリ本体）・F3（Low・アプリ本体）→ #703（「I698 のレビューの残り」にまとめて起票）。一覧（backlog）に回る行は 0 件。判定の仕組みのファイル・`SECURITY=yes` の行は無いので「最優先」の注記はしない
- [retro] 計画の後に回した項目 1 件（Redis のほかの接続の上限）→ #703（台帳 F3 と同じ中身なので同じイシューに入れた）
- [retro] 敵対的レビューの Low 2 件: TC-05 のペアの確かめが段の中を見ていない → #703 に入れた（直すかは #703 の grill-me）。PR の中身のスクリプトを CI で動かす → 見送り（同じジョブがもう PR の中身を動かしていて、トークンは読み取りだけ。設計レビューで Low と判断済み）
- [retro] 改善案「イシューの根本原因の見立て（再試行の既定）が外れていた」→ 見送り（受け入れ条件の「実測してから直し方を決める」でその場で捕まり、手戻りが無かった。今の決まりが効いた例）
- [retro] 改善案「試し用のフォルダに `cd` したまま作業フォルダが移り、空のフォルダが残って消すのに手間がかかった」→ 見送り（実害は数回の手戻りだけで、ハーネスの見張りが正しく止めた。試しは `$TMPDIR` かコンテナの `/tmp` で行えば起きない）
- [retro] 残余リスク処遇（design-security-review の Low 7 件）: すべて受け入れ（High 以上なし。守る条件は V4 と TC-01・03・04・05 で確かめた）
- [close] develop（I693 の画面の変更・別のファイル）を取り込んだ後も gate-check は OK（取り込みはこのブランチの変えたファイルに触れていない）。記録を closed へ移し、計画書のレビューのリンクを closed 向きに直した
- [close の後] マージ依頼の後、ユーザーの BP の確認で、再発防止のテストを常設していない判断の誤りを見つけた。ユーザーの「BP の観点でベストなやり方で進めて」で、この PR に `backend/core/tests/test_I698_broker_socket_timeout.py`（TC-07）を足す。PR を下書きに戻し、記録を open へ戻して fix-loop → review-gate からやり直す
- [fix-loop] 案 A（テストの中で返事をしない待ち受けを立て、`app.connection_for_write` の `default_channel` が 30 秒以内に `OperationalError` で終わることを確かめる）で直した — 差し替えが要らず、本物の Redis・DB も要らない。案 B（app の設定の差し替え）・案 C（pytest-timeout の追加）は採らない。診断レビュー PASS（`docs/reviews/I698_fix_diagnosis_review_20261207_0219.md`）
- [review-gate] 2 回目: 差分のコードレビュー OK（CI 緑・止める指摘なし。台帳 F4・F5 は Low → retro）。敵対的レビュー 2 周目 OK（通算 2 周を使い切った。この後にコードを変えると上限到達で止まる）
- [test-gate] 2 回目: 手動テスト（No.1〜No.3）はやり直さない — 足したのはテスト 1 本だけで、アプリ・CI の設定・依存は 1 回目の確認の後に変えていない。TC-07 は CI のログで流れて合格したことを確かめた
- [retro] 2 回目・台帳の残り: F1〜F3 は #703（1 回目で起票済み）、F4・F5（2 回目のレビュー・Low・テストの後始末と待つ時間の上限の文）は #703 にコメントで同梱。一覧（backlog）は 0 件
- [retro] 2 回目・計画の後に回した項目: check-plan-followups OK（#703）
- [retro] 2 回目・改善案「再発防止のテストを『設定の値を写すテスト』と見誤って作らなかった」: 既存イシューに同梱（#594 にコメント）— 実害あり（マージ依頼の後にユーザーが気づき、やり直しに約 1 時間）・流れの中では捕まらなかった・決定論のチェックでは見分けにくい（値の照合か振る舞いかは読んで決める）ので、手順書の例の書き足しと計画レビュー役の観点、問題集の 1 問として #594 に入れる
- [close] 2 回目: develop への追従は不要（BLOCKED＝承認待ち）・gate-check OK。記録を closed へ移した。PR の説明に TC-07 を足した

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
STAGE_DONE: retro NEXT: close
STAGE_DONE: close NEXT: merge
STAGE_DONE: close NEXT: fix-loop
STAGE_DONE: fix-loop NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
STAGE_DONE: retro NEXT: close
STAGE_DONE: close NEXT: merge
