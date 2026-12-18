# I784 レビュー: 溜まった Dependabot の PR を仕分けて、気づける仕組みを入れる

## 変更概要
-

## 変更点
-

## 影響範囲
- Backend/Frontend/DB/Config:

## テスト結果
- 自動: `test_sessionstart_context.sh` が手元・CI で通る（TC-12a・TC-12b・失敗の注入 2 つで落ちることも確かめた）。CI は全部緑（review-gate）
- 手動: TC-M1（代わりの方法で OK）・TC-M2〜M4 OK（Claude）。人の分は無し

## 計画との差分
-

## ロールバック
-

## 仕分けの表
2026-12-17 の仕分け（I784 の始めに開いていた 24 本・#384 を除く）。CI は `gh pr update-branch` で今の develop を取り込んで流し直した結果（マージ依頼の行）。

| # | PR | 中身 | 区分 | CI | 行き先 |
|---:|---|---|---|---|---|
| 1 | #741 | backend pip minor・patch（openai 3.66.0） | minor | 緑 | マージ依頼 |
| 2 | #740 | e2e npm minor・patch（@playwright/test 1.65.2） | patch | 緑（流し直し） | マージ依頼（#685 と一緒に・I432 F2） |
| 3 | #685 | docker-compose の playwright イメージ 1.65.2 | patch | 緑（流し直し） | マージ依頼（#740 と一緒に） |
| 4 | #687 | docker-compose の nginx 指紋 | 指紋 | 緑（流し直し） | マージ依頼 |
| 5 | #686 | frontend/Dockerfile の nginx 指紋 | 指紋 | 赤（E2E の TC-30 だけ） | マージ依頼（先に落ちた段の流し直しを頼む。E2E は `frontend/Dockerfile.dev` で動き、この PR が変えた nginx を使わないので、変更と関係しない不安定さ。Bot には流し直しの権限が無い） |
| 6 | #628 | docker-compose の redis 指紋 | 指紋 | 緑（流し直し） | マージ依頼 |
| 7 | #627 | GitHub Actions minor・patch（setup-uv 10.4.2） | minor | 緑（流し直し） | マージ依頼 |
| 8 | #584 | backend/Dockerfile の python 指紋 | 指紋 | 緑（流し直し） | マージ依頼 |
| 9 | #406 | frontend npm minor・patch 4 件 | minor | 緑（流し直し） | Dependabot が #796（同じ系統の 8 件のまとめ・CI 緑）に置き換えて閉じた → #796 をマージ依頼 |
| 10 | #405 | pre-commit minor・patch（bandit・check-jsonschema） | minor | 赤（Backend Lint & Security。流し直しても赤。新しい bandit が `backend/accounts/serializers.py:76` の文言を B105 と見なす） | #790 に同梱のコメントを付けて閉じた（同じ pre-commit の系統） |
| 11 | #380 | actions/checkout 4→7 | major | 緑 | #789 に置き換えて閉じた |
| 12 | #383 | actions/setup-python 5→7 | major | 緑 | #789 に置き換えて閉じた |
| 13 | #385 | actions/setup-node 4→7 | major | 緑 | #789 に置き換えて閉じた |
| 14 | #386 | actions/upload-artifact 4→7 | major | 緑 | #789 に置き換えて閉じた |
| 15 | #381 | pre-commit-hooks 4→6 | major | 緑 | #790 に置き換えて閉じた |
| 16 | #382 | shellcheck-py 0.10→0.11 | major（0.x の minor） | 赤 | #790 に置き換えて閉じた |
| 17 | #365 | @mui/material 5→9 | major | 赤 | #791 に置き換えて閉じた |
| 18 | #389 | @mui/icons-material 5→9 | major | 赤 | #791 に置き換えて閉じた |
| 19 | #743 | gunicorn 22→27 | major | 緑 | #792 に置き換えて閉じた |
| 20 | #408 | psutil 5→7 | major | 緑 | #792 に置き換えて閉じた |
| 21 | #503 | tools/api-types の typescript 5→7 | major | 赤 | #793 に置き換えて閉じた |
| 22 | #626 | e2e の dotenv 16→18 | major | 緑 | #794 に置き換えて閉じた |
| 23 | #372 | @testing-library/user-event 13→14 | major | 赤 | 理由をコメントして閉じた（develop はすでに ^14.6.14・古い設定で作られた PR） |
| 24 | #373 | @types/node 16→26 | major | 赤 | 理由をコメントして閉じた（develop はすでに ^24.19.4 で元の版と食い違う・古い設定で作られた PR） |

- 数: マージ依頼 9 本（#741・#740・#685・#687・#686・#628・#627・#584・#796〔#406 の置き換え〕）／イシューに置き換えて閉じた 13 本（#789〜#794・#790 には #405 を同梱）／理由をコメントして閉じた 2 本（#372・#373）。計 24 本
- セキュリティの修正: 題・本文・ラベルにセキュリティの印のある PR は無かった。脆弱性の通知の API は App の権限で読めない（403）ので、毎日の依存監査の最新 3 回（12-14〜12-16）が緑なことで、pip・npm に既知の穴が無いとみなした（手順書の見分け方のとおり）

## 振り返り

### I784 振り返り（かんたんなまとめ）

#### 良かった点
- 溜まっていた 24 本の行き先を全部決め切った（理由: マージをお願いする 9 本・イシューに置き換えて閉じた 13 本・理由を書いて閉じた 2 本に分け、表で数が合うことを確かめた）
- 「Bot の名義のコメントで Dependabot が動くか」を、実装の最初に 10 分待って確かめた（理由: 計画で先に確かめると決めていたので、動かないと分かってすぐ別の方法に切り替えられた）
- 古い PR は、今の develop を取り込んで CI を流し直してからマージをお願いすることにした（理由: 7 週間前の CI の結果のままお願いすると、develop を壊すおそれがあった。実際、#405 は流し直しても赤で、イシューに回せた）

#### 今回の問題への直接の対処
- 作業の始めの表示の待ち時間の見積もりを数え違えていた。外のコマンドは 6 本あって最悪 30 秒になり、表示の上限と並ぶ。計画では「3 本で 15 秒」と数えていた。→ 後続の #797 で、全体の締め切りか並べて流す形に直す
- 「セキュリティの修正かどうか」の代わりの見分け方が pip・npm しか見ていない。GitHub の脆弱性の通知を Bot の権限で読めず、代わりに毎日の依存監査を使ったが、その監査は pip・npm だけが対象だった。→ #797 で、それ以外（GitHub Actions・Docker・pre-commit）の確かめ方を手順書に足す。セキュリティに関わるので、ハーネスの次の作業で最優先にする
- 本数の表示の確かめで、新しい行が出なかった。フックはマージされるまで develop の版で動く作りで、計画を立てるときそれを知らなかった。→ テストの段階で、試し用のセッションにブランチのフックを足して確かめ直した。マージの後に本物の起動でも確かめる

#### 同じ問題を次回から防ぐ改善
- フックを変えるイシューの確かめ方が手順書に無かった。計画を書く前の下調べに「変える部品がマージ前にどの版で動くか」を見る項目が無いため。→ #797 で、計画の書き方の手順書の「Claude が観測できる手段」の節に、フックを変えるときの確かめ方を足す

### I784 振り返り

#### 良かった点
- 24 本の仕分けを表にし、数（9＋13＋2＝24）を突き合わせた
- 未知の挙動（App の名義の `@dependabot` コメント）を実装ステップ 1 で先に確かめ、計画の分岐どおり `gh pr update-branch` に切り替えた
- マージ依頼の前に CI を今の develop で流し直した（#405 の赤・#686 の変更と関係しない赤を見分けられた）

#### 是正処置（Corrective）
| # | カテゴリ | 根本原因 | 対処内容 |
|---|---------|---------|---------|
| C1 | 技術選択 | 外のコマンドの打ち切りを 1 本ずつにしか決めておらず、フック全体の時間の上限を保つ仕組みが無い（足すたびに合計が伸びる） | #797 で全体の締め切りか並べて流す形にし、上限の時間内に出ることを試験にする |
| C2 | セキュリティ | 代わりの見分け方を決めたとき、毎日の依存監査の対象（pip・npm）と Dependabot の対象（pip・npm・Docker・GitHub Actions・pre-commit）の違いを照らさなかった | #797 で、major の PR を閉じる前に必ず確かめる項目に、pip・npm 以外のセキュリティの修正の確かめ方を入れる（ハーネスの次の作業で最優先） |

#### 予防処置（Preventive）
| # | カテゴリ | 根本原因 | 予防策 | 対象ファイル |
|---|---------|---------|--------|------------|
| P1 | スキル・規約 | 計画を書く前の事前調査に「変えるハーネスの部品が、マージ前にどの版で動くか」を確かめる項目が無い | 「Claude が観測できる手段」に、写しの版で動くフックを変えるイシューは `claude -p --settings <ブランチのフックを足した設定のファイル>` で確かめる、と足す（#797） | docs/runbooks/plan-writing-rules.md |

#### 5 Whys: 本数の表示の確かめで新しい行が出なかった
- Why 1: 試し用のセッションでは develop の版のフックが動いた
- Why 2: フックの起動役（reviewed-hook.sh）はマージ前は写しの版で動かす作りで、計画はそれを前提にしていなかった
- Why 3: 計画を書く前の事前調査に、変えるハーネスの部品がマージ前にどの版で動くかを確かめる項目が無い
- 抽象化: 「マージ前は守りのために古い版で動く部品」を変えるイシュー全般に起こる → 予防処置 P1

#### 見送り
- `gh pr update-branch` を 8 本まとめて出した（計画は 1 件ずつ）: 実害なし（App は止められていない）。手順書に「1 件ずつ」はすでに書いてあり、守りを足すほどの損が無い
- Dependabot の PR に気づく仕組みの効き目: マージの後に本物の起動で行が出るかを close の後のセッションで見る（記録だけで済み、イシューにしない）

### 追記（fix-loop の後の振り返り・2026-12-17）
- 是正処置 C1（待ち時間）は #797 に回す予定だったが、マージ依頼の後のユーザーの確認で「この PR が持ち込んだ後退」と見直し、この PR の中で直した（gh を同時に流す・TC-12c）。#797 にコメントして範囲を絞った
- 学び: 振り返りで、自分の PR が持ち込んだ後退（前より悪くなるもの）を後続イシューに回してしまった。後続に回してよいのは前からある穴と、この PR の範囲の外の改善だけ。台帳の振り分けは「再現のある Medium 以上は後続」で機械的に決まるが、それが自分の後退かどうかは見ていなかった。→ 見送り（今回のユーザーの確認で捕まり、手戻りは小さかった。同じことが続いたら、retro の台帳の振り分けに「この PR が悪くした値か」を足す案を #798 の測定に入れる）

## 自律判断の記録
- [plan-issue] `.git/config.lock` が残っていて `git push -u` の上流の設定だけ書けなかった。push は成功したので、以後は上流を付けず `git push origin feature/I784-triage-dependabot-prs` で送る — `.git/config.lock` は前からある返事待ちのもので触らない
- [plan-issue] `.github/dependabot.yml`・`.pre-commit-config.yaml` を変えない計画にした — 変えずに受け入れ条件を満たせる（計画書 9）。安全装置を変えないので止めて聞く条件 2 に当たらない

STAGE_DONE: plan NEXT: plan-review
- [implement] GitHub App の名義の `@dependabot rebase`・`recreate` は Dependabot が受け付けなかったので、`gh pr update-branch` で今の develop を取り込んで CI を流し直した — 計画のステップ 1 の分岐のとおり（TC-M1）
- [implement] `gh pr update-branch` を 8 本、1 回の応答で並べて出してしまった（計画は「1 件ずつ順に」）。以後の閉じ・起票は 1 件ずつ流した — 害は出ていない（App は止められていない）。振り返りの材料にする
- [implement] major のイシューは 6 本（#789〜#794）。#372・#373 は develop で済んでいる古い PR なので理由をコメントして閉じ、gunicorn と psutil は 1 本にまとめた — 計画変更記録
- [implement] #686 は E2E が赤だが変更と関係しないので、流し直しの後のマージを頼む — 計画変更記録
- [implement] `/simplify` は差分のコード 40 行のため、4 体の整理役を起こさず 4 観点を自分で見た。直すところなし（gh を順に流す遅さは計画の R1 で受け入れ済み）
- [plan-review] Warning 4 件は計画書に反映し、再レビューはしない — 方式・範囲・受け入れ条件を変えない追記だけ（計画変更記録）

STAGE_DONE: plan-review NEXT: implement

STAGE_DONE: implement NEXT: review-gate
- [review-gate] FINAL_VERDICT OK・敵対的レビューは対象外。台帳の F1（フックの最悪の時間）・F2（代わりの見分け方が pip・npm だけ）は止める指摘でないので retro に回す

STAGE_DONE: review-gate NEXT: test-gate
- [test-gate] gate-check は、前からあるユーザーのメモ docs/proposals/simple_pattern_check_20261212.md を一時的に移して流し、元に戻した — 決まりどおり（記録の場所の外のコミットしない変更）
- [test-gate] TC-M4 は、本物の起動がマージ前は develop の版のフックを動かすため、`--settings` でブランチのフックを足した試し用のセッションで確かめた — マージ後の本物の起動での確かめは retro・close で行う
- [test-gate] #406 は Dependabot が #796 に置き換えたので、#796（CI 緑）をマージ依頼に入れた — 手順書の「新しい PR が届いたとき」のとおり

STAGE_DONE: test-gate NEXT: retro
- [retro] 台帳の残り: F1・F2 → #797（F2 は SECURITY=yes なので「ハーネスの次の作業で最優先」と本文に書いた）・F3 → docs/reviews/backlog/I784.md
- [retro] 計画の後に回した項目: major・赤の版上げ → #789（#789〜#794 の代表）・pre-commit の SHA 固定の見直し → #790 に同梱のコメント・E2E の TC-30 の不安定さ → #643 に同梱のコメント
- [retro] 改善案: C1・C2・P1 → 起票 I797（#797）／`update-branch` をまとめて出したこと → 見送り（実害なし・手順書に既にある）

STAGE_DONE: retro NEXT: close
- [close] base 追従は不要（BLOCKED＝承認待ち）。gate-check はユーザーのメモを一時的に移して流し、元に戻した

STAGE_DONE: close NEXT: merge
- [close] マージ依頼の後、ユーザーの確認（BP の観点で問題ないか）に、F1（作業の始めの表示の最悪の待ちがこの PR で 25 秒→30 秒になり、フックの上限 30 秒と並ぶ）はこの PR が持ち込んだ後退なので直すべきと答えた。ユーザーの指示（BP・開発の効率で最善のやり方で）で、この PR の中で直す。記録を open へ戻した — 自分で入れた後退を残してマージしない

STAGE_DONE: close NEXT: fix-loop
- [fix-loop] F1 は案 A（gh の 3 本を同時に流す）で直した — 診断レビュー PASS。根本の「順に流す」を直し、粗く確実。診断レビューの Info を受けて、同時に流した 1 本の想定外の例外でほかの行を失わないようにした

STAGE_DONE: fix-loop NEXT: review-gate

STAGE_DONE: review-gate NEXT: test-gate
- [test-gate] fix-loop の後、TC-M4 を直した版のフックで確かめ直した（9 本・番号一致）。ほかの手動テストは直した箇所（gh の流し方）に関係しないので流し直さない

STAGE_DONE: test-gate NEXT: retro
- [retro] fix-loop の後の台帳の残り: F1 → この PR で直した・F2 → #797（最優先は本文に記載済み）・F3 → docs/reviews/backlog/I784.md（変わらず）。#797 に F1 を直したことをコメントした

STAGE_DONE: retro NEXT: close
- [close] 2 回目の close: I773 のマージ分の develop を取り込んだ（重なるファイルなし・gate-check OK）。PR の説明に F1 の直しと TC-12c を足した

STAGE_DONE: close NEXT: merge
