# 敵対的レビュー [I783]（別プロセス・2026-12-16 09:36）

- 見た範囲: origin/develop...db1bff61d0d2aad3ca045efab371b839b94940c4
- 所要時間: 42 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: backend を起こして確かめた（44 秒・締め切りの外）
- 一覧: docs/plans/open/plan_I783.md の「## 必ず確かめる項目」（3 項目）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 22 秒 | 0 | 0 | $0.1793 | ― | ― | ― |
| 2 | 報告あり | 27 秒 | 0 | 0 | $0.1858 | ― | ― | ― |
| 3 | 報告あり | 32 秒 | 0 | 0 | $0.2011 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

V3 は差分を読んで確かめた。`requirements-dev.txt` で変わっているのは ruff の行とそのハッシュ 18 行、`# via -r requirements-dev.in` の行だけだ。ruff 以外の行は差分に出ていない。

ただし `ruff` を外したことで孤立する推移的依存が出る可能性は残る。ruff には依存パッケージが無いので、その心配は無い。`.in` の差分も ruff の行の削除とコメントの追加だけだった。

# 敵対的レビュー [I783] ── 観点: ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | - | 反証失敗（新規指摘なし） | - | 静的読解（差分の全行を確認） |

反証失敗（新規指摘なし）。探索した仮説:
- `requirements-dev.txt` の差分に ruff 以外の行（他パッケージの版・ハッシュ）が混ざっていないか。差分は ruff の 1 ブロックの削除だけだった。
- ruff が持ち込んでいた推移的依存が、外したことで孤立して残る、または他の `# via` の注記がずれないか。ruff は純粋な単体バイナリで、固定の中に ruff 由来の `# via` 注記は他に無い。
- `.pre-commit-config.yaml` の差分が ruff のブロック以外（`detect-secrets` など）に及んでいないか。及んでいない。

> ITEM: V3 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I783] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | false-green | TC-03 の期待値は、止まったのが v0.17.6 の `ruff-check` だとは確かめていない。出力に ruff の版は出ず、`ruff-check` は 0.15.12 にも存在する。版の根拠は、`[INFO] Initializing environment` の行と、`rev: v0.17.6` が config に書かれていることだけ。pre-commit の環境の控えが残っていれば、この行は出ないこともある。ただし `rev` はタグ単位で環境を作るので、実害は小さい。 | docs/tests/open/I783_auto_test.md TC-03 | 静的読解 |

V1 の判定は「確かめている」。理由は次のとおり。
- 注入した F821（`undefined_name_i783`）は、`--fix` でも直せない違反。
- 期待値は、`ruff check` の行が `Failed` になること、`hook id: ruff-check` と `F821` が出ること、非 0 で終わること、コミットが作られないことの 4 つ。ほかのフックの失敗や環境作りのエラーとは区別できる。ほかのフックが Passed であることも実行記録に書いてある。
- `files: ^backend/` に `backend/core/__init__.py` が当たる。`exclude` の migrations にも当たらない。

注入が「ほかのフックの失敗を合格と読む」形にはなっていない。止まったフックの id と、違反の規則・名前の 3 点を見ている。実行記録は実装者の自己申告で、私は実験で再現していない。ただし、記録された出力の形は、フックが実際に止めた場合と整合している。

探索した仮説:
- ほかのフックや環境作りの失敗を合格と読んでいないか。
- `files`・`exclude` の指定で、注入した違反が検査の対象から外れていないか。
- 版の識別を、出力の `rev` と環境作りの行だけに頼っていないか。

> ITEM: V1 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I783] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | V2 | ruff を `requirements-dev` から外して動かなくなる手順・スクリプト・CI の段は見つからなかった | — | 静的読解（下の探索範囲） |

反証失敗（新規指摘なし）。探索した仮説:
- **隠しディレクトリの見落とし**: 調査結果 2 の探し方に、隠しディレクトリの検索漏れがないかを疑った。
  - `.github/` を grep し直した。ruff を指すのは `ci.yml:26` のステップ名「pre-commit (Ruff + bandit)」だけだった。`pip install ruff` や `ruff` の直接実行は無い。
  - `.claude/`（worktrees を除く）には ruff の出現が 0 件だった。
  - `scripts/claude/hooks/` で ruff の出現は `pretooluse_guard.py:3995` だけだった。これはコマンドの判定表で、ruff が入っていることには頼らない。
- **docs 以外の全リポジトリ**: 次の 3 つを疑ったが、いずれも該当しなかった。
  - Dockerfile・compose・Makefile・シェルスクリプトが `ruff` を実行する箇所
  - `backend/pyproject.toml` の `[tool.ruff]` の設定。設定だけで、版を読むものではない。
  - `test_I703_lock_pins.py:44` の `ruff==0.17.6`。作りのデータで、本物の `requirements-dev.txt` を読まない。
- **見張りのテスト**: `scripts/claude/tests` の `docker compose exec backend ruff …` を疑った。これは見張りの判定用の文字列で、コンテナに ruff が入っていることには頼らない。
- **手順書**: `docs/runbooks/` の ruff の出現は、pre-commit.md・dependency-audit.md（今回の変更分）と branch-protection-setup.md:174 だけだった。branch-protection-setup.md:174 は CI を失敗させる例で、ruff を直接呼ばない。
- **pip-audit の監査対象**: ruff が外れることは、計画書 8 の R2 で受け入れ済み。ruff はアプリの実行に入らない道具なので、Low 扱いにして件数には数えない。

> ITEM: V2 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: db1bff61d0d2aad3ca045efab371b839b94940c4
ROUNDS: 1
VERDICT: OK
