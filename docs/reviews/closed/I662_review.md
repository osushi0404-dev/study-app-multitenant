# I662 レビュー: 画面の依存の致命的な脆弱性を 0 件にする（npm audit）

## 変更概要
- 画面（`frontend/`）の依存の監査で致命的（critical）を 0 件にし、PR ゲートと定期の依存監査を通る状態に戻す

## 変更点
- `frontend/package.json`: `overrides` に `"websocket-driver": ">=0.8.1"` を足した
- `frontend/package-lock.json`: `npm audit fix --package-lock-only --omit=dev` と `npm install --package-lock-only` の結果。版が変わったのは計画書の調査結果 3 の 12 個。ほかに、sucrase 3.35.1 が glob を使わなくなったため、その下の 22 個（glob 10・minimatch 9・foreground-child・jackspeak・path-scurry ほか）がロックファイルから消えた

## 影響範囲
- Backend/Frontend/DB/Config: Frontend の依存のファイル（`frontend/package.json`・`frontend/package-lock.json`）だけ

## テスト結果
- 自動: TC-01（監査の判定 exit 0・手元と CI）・TC-02（CI の型チェック・ESLint・Jest・E2E）とも OK
- 手動: 1（Node.js 18 で本番の組み立て）OK。本番の Dockerfile が前から落ちる不具合を見つけた（後に回す表）

## 計画との差分
- あり: 手動テスト 1 の手順を、本番の Dockerfile から「同じ Node.js 18 のイメージで `npm ci && npm run build`」に替えた（本番の Dockerfile が前から落ちるため。計画変更記録）

## ロールバック
- この PR の revert（DB・データに触れない）

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] React Router の版上げと CRA → Vite は新しく起票せず、すでにある #562・#551 で扱う — 規約 §16 の表に両イシューが載っていた（grill-me の回答の「別イシューとして起票」をイシュー本文で訂正した）
- [plan] 本番の組み立ては CI にジョブが無いので test-gate で Claude が確かめる（手動テスト 1） — terser の更新が CI を通らないため。CI にジョブを足すのはイシューの範囲の外
- [plan-review] 計画レビュー 1 回目の Blocker（CI に本番の組み立てを足す項目が後に回す表に無い）に、行き先 #551 の行を足して対応。Warning には R5 を足した。Info（イシュー本文の「本番ビルドが CI で通る」との食い違い）は計画書 9 に理由があるので直さない — 写しは同期しない決まりで、計画書が正
- [plan-review] 2 回目は OK。Warning（0.x のマイナー上げの扱い）は計画書の言い直しと R3 の追記で直し、再レビューはしない — 方式・範囲・受け入れ条件を変えないため
STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: implement
- [implement] TC-01 を手元で 1 回流した: `npm audit --audit-level=critical --omit=dev` が exit 0 — 計画のステップ 3
- [implement] `/simplify` の 4 つの整理役は起こさず、4 つの観点を自分で確かめた（直すところ無し） — 差分は package.json の 1 行と npm が作ったロックファイルだけで、整理役を起こす手間に見合わないため
- [implement] 手元での本番の組み立て（react-scripts build）はここで流さず、test-gate の手動テスト 1（Node.js 18 の本番のイメージ）で確かめる — ロックファイルだけを変えて手元の node_modules は古いままなので、手元の組み立ては新しい依存を確かめにならないため
- [implement] ロックファイルから消えた 22 個は計画書の 12 個の一覧の外だが、sucrase の上げに伴う依存の削除だけで、新しく入る部品ではないので計画の範囲内とした
STAGE_DONE: implement NEXT: review-gate
- [review-gate] CI は全部通り、コードレビューは OK（高リスクでないので敵対的レビューは無し）。Low 3 件（F1 E2E が websocket-driver の道を通らない可能性・F2 overrides の上限なし・F3 TC-01 の結果欄）は台帳に残し retro に回す — 止める指摘ではないため
STAGE_DONE: review-gate NEXT: test-gate
- [test-gate] 手動テスト 1 の手順を替えた（本番の Dockerfile は develop でも devDependencies の欠けで落ちる・I013 から）。同じ指紋の Node.js 18 で全部の依存を入れて組み立て、Compiled successfully を確かめた — 確かめる中身は変えずに、前からの不具合を切り離すため。不具合は後に回す表に足し、retro で行き先を決める
STAGE_DONE: test-gate NEXT: retro
- [retro] 台帳の残り: F1（E2E が websocket-driver の道を通らない）→ このイシューで計画書の記述を訂正／F2（overrides の上限なし・KIND=app）→ #551 に同梱（コメント 2）／F3（TC-01 の結果欄）→ test-gate で記入済み。直したので docs/reviews/backlog/I662.md は作らない
- [retro] 計画の後に回した項目: react-router の指摘 → #562（コメント）／CI に本番の組み立てのジョブ → #551／本番の Dockerfile の組み立ての失敗 → #551／react-scripts の下の指摘 → #551（4 件を #551 の 1 つのコメントにまとめた）
- [retro] 見送り: grill-me で「別イシューとして起票」と答えた後、計画の段階で既存の #551・#562 を見つけた件 — 計画の段階で捕まり、手戻りはイシュー本文の書き換え 1 回だけ。規約 §16 を読む手順はすでに plan-issue の必読にあるので、手順は足さない
- [retro] 見送り: 手動テスト 1 が前から壊れていた本番の Dockerfile に頼った件 — test-gate で見つけ、develop と比べて切り分けた。原因の CI の穴は #551 に同梱したので、手順は足さない
- [retro] 見送り: サンドボックスの中で `issue-source.sh` の書き出し・docker が失敗した件 — 決まり（I599）どおり単体の形で流せば通った。新しい穴ではない

## 振り返り

### かんたんなまとめ
**良かった点**
- 実際に監査を流して数を確かめてから範囲を決めた（理由: 起票のときは致命的が 1 件だったのに、2 日で 38 件に増えていた。古い数で計画していたら直し方を間違えていた）
- 直す前に写しで試し、上がる部品が 12 個だけで、どれも今の Node.js 18 で動くことを確かめた（理由: 変える範囲が小さいことを先につかめたので、レビューと確かめがすぐ終わった）
- 本番の組み立てが落ちたとき、変更の前でも落ちるかを確かめて、今回の変更のせいではないと切り分けた

**今回の問題への直接の対処**
- 本番の画面のイメージは、ずっと前から組み立てられない状態だった。本番用の作り方が開発用の部品を入れないのに、組み立ての途中でその部品を使うため。本番の環境がまだ無く、CI にもその組み立てが無いので気づかれなかった。→ 画面の道具を入れ替える #551 で組み立ての仕組みが変わるので、そこで直し、CI に本番の組み立ても足すよう引き継いだ
- 残った脆弱性（深刻さ「高」）は、本番の画面に入るもの（画面の移動の部品）を #562 に、開発用の道具のものを #551 に、それぞれ一覧にして渡した

**同じ問題を次回から防ぐ改善**
- 新しい決まりは足さない。今回の手戻りは、どれもその段階の中で見つかって小さく済んだ。原因の穴（CI に本番の組み立てが無い）は #551 で塞ぐ

### 詳細版
#### 良かった点
- grill-me で監査を実走して全件を分類し、完了の基準（critical 0）を達成できると確かめてから AC にした
- 写しでの試しで変わる部品・engines を確かめ、計画の調査結果に書いた
- test-gate の失敗を develop の版で再現して、前からの不具合として切り離した

#### 是正処置（Corrective）
| # | カテゴリ | 根本原因 | 対処内容 |
|---|---------|---------|---------|
| C1 | 予期しない問題 | 本番の Dockerfile が `npm ci --only=production` で devDependencies を入れないのに、組み立ての中の ESLint が devDependencies の `eslint-plugin-security` を読む（I013 から） | #551 に同梱（コメント 3）。移行のときに本番の Dockerfile の依存を確かめる |
| C2 | 成果 | 版の大きさを変えずには直せない high・moderate・low が 24 件残る | react-router の指摘を #562、react-scripts の下の指摘と overrides の見直し（F2）を #551 に同梱 |

#### 予防処置（Preventive）
| # | カテゴリ | 根本原因 | 予防策 | 対象ファイル |
|---|---------|---------|--------|------------|
| P1 | プロセス | CI が本番の組み立て（本番の Dockerfile）を通らず、組み立ての壊れが長く見つからない | #551 に同梱: 組み立ての道具を替えるときに、本番の Dockerfile を組み立てる CI のジョブを足す | `.github/workflows/ci.yml` |

#### なぜを繰り返す原因分析: 本番の組み立ての壊れが長く見つからなかった
- 理想の状態: 依存か組み立ての設定を変える PR では、CI が本番の Dockerfile を組み立てて、壊れれば止まる
- Why 1: 本番の Dockerfile が devDependencies の欠けで落ちていたのに、誰も気づかなかった
- Why 2: CI にも手元の手順にも、本番の Dockerfile を組み立てる確かめが無い（開発の起動と E2E は Dockerfile.dev を使う）
- Why 3: 本番の環境がまだ無く、本番の組み立てを使う人がいないため、壊れても困る場面が無かった
- 根本原因: 「使われていない成果物（本番のイメージ）を、CI が組み立てて確かめる工程が無い」。今回のイシューに限らず、使われるまで壊れたまま残る → 予防処置（P1）。同梱先は、組み立てを作り直す #551
STAGE_DONE: retro NEXT: close
- [close] develop への追従は不要（BLOCKED＝承認待ち）・gate-check OK。記録を closed へ移し、PR の説明を書き換えた
STAGE_DONE: close NEXT: merge
