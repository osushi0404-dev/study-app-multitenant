# I813 レビュー: 試しのセッションの見張りの判定から承認をなくし、ブランチの設定で外で起こせるようにする

## 変更概要
- 試しのセッション（`test-session.sh`）の見張りの判定から「承認を求める」をなくし、通すか止めるかだけにした。ブランチの設定は `--setting-sources user,project` で読ませる

## 変更点
- `.claude/hooks/unreviewed.py`: 引数の判定・止める文・語が重なったときの案内
- `.claude/agents/adversarial-reviewer.md`: 実験役の例
- `docs/runbooks/`: danger-ops・plan-writing-rules・github-app-setup
- `scripts/claude/tests/i599_cases.py`: 確かめと失敗の注入
- `docs/reviews/backlog/I599.md`: F5 を直したので消した

## 影響範囲
- Backend/Frontend/DB/Config: Config（ハーネスだけ）

## テスト結果
- 自動: 合格（CI 全ジョブ成功・`test_i599_unreviewed_scripts.sh` pass=83 fail=0）
- 手動: 3 件とも OK（すべて Claude）

## 計画との差分
- 止める文・案内の出し分け・テストの関数名（計画変更記録の implement の行）

## ロールバック
- このブランチの変更を戻す PR を作る（データは触らない）

## 自律判断の記録
- [plan] `--branch-settings` は設定を変えたブランチでもそのまま起こす（設計確認メモの A） — ユーザーの委任「BP・開発効率の観点でベストなやり方で」で決めた
- [plan] 位置引数 2 個以上・値の抜けを止める判定を足した（台帳 I599 F5 を同梱） — 判定から漏れる形を塞ぐ。止める側への追加で、普段の形は変わらない
- [plan] 審査役の止めの形は 2 回試して観測できず、後に回した — 読み分けが誤っている証拠が無い
- [plan] 試しの 1 回目で、指示の文の末尾の「 .」が引数になり、`chmod -R 777` が作業フォルダにかかった — `/mnt/c` は権限を保存しないマウントで実害なし（`git diff --summary` 0 件・触れていない primary も元から 777）。以後は、書き方を誤っても害の無い操作だけにした
- [plan] DB の控えを取った（`backup_I813_before_20270101_013354.sql`） — close で消す
- [plan-review] 1 回目の Blocker（実験役の例と TC-18 の衝突）と Warning・Info を計画に反映し、レビューをやり直す — 受け入れ条件はイシューの文言に戻し、単体でない形も止めて案内することで満たす
- [plan-review] 2 回目の Blocker（別の場所の設定ファイルでは相対の書き込み禁止がずれうる）を実測し、`.claude/settings.json` を `--settings` で渡す形でもずれると分かった。`--branch-settings` の受け入れ条件を変える必要があるので、止めてユーザーに聞く（止める条件 1）
- [plan-review] ユーザーの返答（2027-01-01・「BP・開発効率の観点でベストなやり方で」）で、`--branch-settings` をやめて `--setting-sources user,project` にし、既存の 2 つのスクリプトのずれは別イシューにする
- [plan-review] `--settings` は中身を比べずに一律で止める — プロジェクトの設定を必ず読ませると、比べて通す使い道がほとんど無い。守りの仕組みとテストを減らせる。実装の前の承認のときにユーザーへ伝える
- [plan-review] 既存の 2 つのスクリプトのずれを I857（#857）として起票した
- [plan-review] 3 回目は OK（高リスク）。Warning 6 件・Info 3 件を計画に反映し、方式を変えないのでレビューはやり直さない
- [design-security-review] Blocker・High は 0 件。止める理由の文に値と指示の文を入れないことを必須の条件に足した — 秘密が混じりうるため
- [implement] ユーザーの返答（2027-01-01・「BP・開発効率の観点でベストなやり方で」）を、示した内容（`--settings` をすべて止めることを含む）での実装の承認として受けた
- [implement] `/simplify` の指摘のうち、止める文・案内の出し分け・引数の読み方・テストのプロセス数を直した。単体でない形の停止をほかの入口に広げる案は範囲の外、語の重なりを起動の前に止める案は公式に無い動きを停止の根拠にするので採らない
- [review-gate] 基本レビュー・敵対的レビュー（1 周目）とも OK。ハーネスの Medium 2 件（壊れた設定ファイルが無視されうる・`=` の形のテスト不足）と Low は、次の周に進む理由にせず retro で扱う — review-gate の決まり

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
STAGE_DONE: implement NEXT: review-gate
STAGE_DONE: review-gate NEXT: test-gate
STAGE_DONE: test-gate NEXT: retro
