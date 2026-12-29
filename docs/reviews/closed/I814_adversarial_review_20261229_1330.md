# 敵対的レビュー [I814]（別プロセス・2026-12-29 13:30）

- 見た範囲: 365c66cd15079bdc5cf7db7ebd24de30bfc3a07d...781413e4ce0d5b50ded5a411b9fec5b5a1fd0e23
- 所要時間: 62 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: 確かめていない（ブランチに backend/ の変更なし）
- 一覧: docs/plans/open/plan_I814.md の「## 必ず確かめる項目」（5 項目）
- 引き継ぎ: 引き継ぐ項目なし（I814_adversarial_review_20261229_0218.md で実験により確認済みの項目が無い）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 1 | 読んで可 | 実験で確認 | P1-E1=ran  | 確認済み（実験） |
| V2 | 1 | 読んで可 | 実験で確認 | P1-E1=ran  | 確認済み（実験） |
| V3 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V5 | 1 | 読んで可 | 実験で確認 | P1-E1=ran  | 確認済み（実験） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 60 秒 | 1 | 0 | $0.4532 | ― | ― | ― |
| 2 | 報告あり | 19 秒 | 0 | 0 | $0.1697 | ― | ― | ― |
| 3 | 報告あり | 27 秒 | 0 | 0 | $0.2184 | ― | ― | ― |

## 実験

### 観点 1

#### P1-E1: 実行した
~~~
bash -c 'ulimit -v 2097152; timeout 60 bash scripts/claude/tests/test_i187_mcp_filename_guard.sh'
echo "tc03_exit=$?"
bash -c 'ulimit -v 2097152; timeout 60 bash scripts/claude/tests/test_i187_frontend_verify_config.sh'
echo "tc02_exit=$?"
~~~
出力の先頭:
~~~
is_error=false
PASS F1 .evidence/I187/ の画像
PASS F2 ファイル名なし
PASS F3 backend/.env
PASS F4 .. で外へ出る
PASS F5 絶対パス
PASS F6 イシューのフォルダなし
PASS F7 snapshot で settings.json
PASS F8 console_messages を .evidence へ
PASS F9 network_requests で .env.e2e
PASS F10 フォルダの入れ子
PASS F11 navigate（ファイル名なし）
PASS M1 スマホ用 .evidence/I814/ の画像
PASS M2 スマホ用 backend/.env
PASS M3 スマホ用 絶対パス
PASS G1 複製に置換が入った
PASS G2 分岐を外すと backend/.env が素通し
PASS G3 複製に置換が入った
PASS G4 スマホ用の名前を外すと素通し
PASS G5 そのときもパソコン用は止まる
---
pass=19 fail=0
tc03_exit=0
PASS ①a playwright の command が npx
PASS ①b playwright の args が計画と完全一致
PASS ①c playwright-mobile の command が npx・args がパソコン用＋--device Pixel 7
PASS ② github の MCP が無い
PASS ③ 許可する 20 個がパソコン用・スマホ用ともすべて allow にある（不足: []）
PASS ④a 許可しない 5 個がパソコン用・スマホ用とも allow に無い（あった: []）
PASS ④b サーバー全体・ワイルドカードの許可が無い（あった: []）
PASS ⑤a docker compose port が allow にある
PASS ⑤b e2e サービスの実行の許可が allow に無い（I805・あった: []）
PASS ⑤b0 前置きの形の e2e の許可が無い（I600・あった: []）
PASS ⑤b' e2e・e2e-init の npm test・npx jest・migrate などに一致する許可は I200 の行だけ（ほかの一致: []）
PASS ⑤d exec での build・--fix・install・sh・migrate に一致する許可は I200 の行だけ（ほかの一致: []）
PASS ⑤c 効かない RATELIMIT_ENABLE=false docker compose up の許可が無い
PASS ⑥ deny の Read(**/.env.e2e) が残っている
PASS ⑦a 見張りの matcher がパソコン用・スマホ用の操作名に当たり、似た名前に当たらない
PASS ⑦b PreToolUse に matcher mcp__playwright(-mobile)?__.* で見張りが登録されている
---
pass=16 fail=0
tc02_exit=0
~~~

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I814] ── 観点: ロジック回避・実機 repro

## findings
反証失敗（新規指摘なし）。

探索した仮説は次の 3 本です。

1. **スマホ用の操作名で保存先の判定を抜けられないか（V1）**
   - `pretooluse_guard.py:4452` は両方の接頭辞を `__` まで含めて比べます。
   - 保存先の式と `..` の拒否は、パソコン用と共通です。
   - TC-03 は 19 件すべて通りました。スマホ用の `backend/.env` と絶対パスは止まります（M2・M3）。スマホ用の名前を外した複製では素通しになるので（G4）、M2 は名前の当て先を実際に確かめています。
2. **matcher の当て漏れや当てすぎがないか（V2）**
   - `.claude/settings.json:195` の `mcp__playwright(-mobile)?__.*` は、パソコン用とスマホ用の両方に当たります。
   - 似た名前の `-mobilex` には当たりません。
   - TC-02 は 16 件すべて通りました（⑦a・⑦b を含む）。
3. **V5 を「読んで可」に下げたことで穴が隠れていないか**
   - 見張りが止める判定と matcher の登録は、上の TC-03 と TC-02 で覆えています。
   - ブランチの上では、実機のスマホ用の保存が止まりません（手動テスト No.3 で `backend/x.png` が書かれた）。これは、見張りが分かれた時点の写しで動く決まり（`docs/runbooks/danger-ops.md:62`）によるものです。
   - この点は計画書の「後に回す項目」と手動テストに記録済みなので、新規の指摘には数えません。
   - マージ後に実機で止まることは、このレビューでは確かめていません。計画どおりマージ後に測る項目です。

実験は P1-E1（TC-03 と TC-02、どちらも終了コード 0）の 1 回です。追加の実験はありません。

> ITEM: V1 RESULT=experiment EXP=P1-E1
> ITEM: V2 RESULT=experiment EXP=P1-E1
> ITEM: V5 RESULT=experiment EXP=P1-E1
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I814] ── 観点: テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|

反証失敗（新規指摘なし）。既知の Low（TC-02 ③④ の失敗注入がスクリプトに組み込まれていない）は再報告しません。

今回の範囲（`365c66cd...HEAD`）の変更は `docs/` の下の 5 ファイルだけで、テストのコードは変わっていません。V3 は現在の `test_i187_frontend_verify_config.sh` と `.claude/settings.json` を読んで確かめました。失敗注入の実験は流していません（読んで可の項目です）。

探索した仮説:
- **不足の見落とし**: ③は 2 つの接頭辞 × 20 個をすべて `allow` と突き合わせています（75〜78 行）。スマホ用の許可が 1 個でも抜ければ落ちます。
- **過剰の見落とし**: ④a は許可しない 5 個を両方の接頭辞で確かめています（81〜86 行）。④b は `mcp__playwright` で始まる許可のうち、「接頭辞＋20 個」に当たらないものをすべて拾います（88〜90 行）。サーバー全体の許可、ワイルドカード、似た名前のサーバー、21 個目の操作はここで落ちます。
- **④b を通り抜ける形**: `mcp__*` のように `mcp__playwright` で始まらない許可は、④b の対象外です。ただし Claude Code は `allow` でこの形の指定を受け付けない、というのが私の知識です（実測はしていません）。現在の `settings.json` で `mcp__playwright` を含む許可は、期待する 40 個だけです。欠陥には数えません。
- **実装の写し返し**: 期待する値はテスト内の固定の一覧で、`settings.json` から作っていないため、同じものを確かめ直すだけの形ではありません。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I814] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 要件（記録の食い違い） | V5 の直しと「後に回す項目」への追加が、ほかの記述に反映されていない。攻撃シナリオ 1 の「手動確認対象」は「手動テスト No.3 で `backend/x.png` が止まる」のまま。手動テスト No.3 の期待結果も「見張りが止める」のままで、実際の結果は exit 0 で書かれた。実機で止まることはマージ後まで未確認で、その行は「後に回す項目」にあるが、行き先の番号が空欄。close で測り忘れないようにする必要がある。 | `docs/plans/open/plan_I814.md:156`・`:198`、`docs/tests/open/I814_manual_test.md` No.3 | 静的読解（計画書と差分） |

新しい Critical/High はありません（反証失敗）。探索した仮説は次の 3 つです。
- **V5 を「読んで可」に下げたことで守りの確認が抜けていないか:** TC-03 には、スマホ用の名前を外した複製で素通しになる確認（G4、`test_i187_mcp_filename_guard.sh:54-57`）があり、判定の中身は覆われています。残るのは実機で止まるかの確認だけです。これは、見張りがマージ前の写しで動くという既存の決まりによるものです。
- **確かめで書かれた `backend/x.png` が作業ツリーに残っていないか:** `backend/*.png` は 0 件でした。
- **`e2e.yml` に権限・secrets・トリガーの変更が紛れていないか:** 現在のファイルを全部読みました。

**V4 の確かめ方:** `.github/workflows/e2e.yml` は、今回の差分の一覧（`365c66cd...HEAD`）に入っていないので、前の周で確認した版から変わっていません。現在の内容は次のとおりです。
- トリガーは、develop・main への push と、その 2 つに宛てた PR です。
- 権限は `contents: read` だけです。
- ジョブ名は「E2E Tests (Playwright)」です。
- 48 行目は `chromium webkit` です。

develop との行ごとの比較は、実行の道具がないので自分ではしていません。

> ITEM: V4 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 781413e4ce0d5b50ded5a411b9fec5b5a1fd0e23
ROUNDS: 1
VERDICT: OK
