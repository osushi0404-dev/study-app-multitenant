# 診断レビュー [I766]
## 指摘一覧
| 重大度 | 観点 | 指摘内容 | 該当箇所 |
|--------|------|---------|---------|
| Info | 根本原因 | 前の fix-loop が git を表から丸ごと外したことで、`git status` まで語の `git` で確認になった、という因果は成立している。コードで確かめたところ、`_CTR_PLAIN_HEADS` に `git` が入り、`_CTR_GIT_CODE_OPTS` の分岐が `head in _CTR_PLAIN_HEADS` より前にあるため、推奨案Aは実装済みの形と整合する。 | pretooluse_guard.py:3833-3857 |
| Info | 影響調査 | `-c`・`--config-env`・`--exec-path` 以外に、サブコマンド経由でコマンドを動かす git の書き方が残っている。例は `rebase -x/--exec`、`submodule foreach`、`bisect run`、`filter-branch`、`difftool`、`mergetool`、`fetch/clone --upload-pack` だ。これらは語の判定を外れる。ただし動かすコマンド自体は引数に見える。取り消せない形は git の層が止める。復旧できる範囲なので、残余リスクとして計画書の処遇の表に記録するとよい。ブロックする理由にはならない。 | `_CTR_GIT_CODE_OPTS` |
| Info | 対応方針 | `startswith("-c")` は `git commit -c <commit>` のような無害な形でも確認に倒れる。これは安全側で、`--color` は一致しない。 | pretooluse_guard.py:3856 |

## 影響調査の網羅性評価
- 同型の調査は、表の他の道具（`pip`、`tee`、`sort`、`cp`）について実施されている。
- テストでは 01n を元に戻し、02za と TC-FG9 を足した。TC-FG9 は、git の段を消すと 02za が通ってしまうことを確かめる。78 件が pass している。
- 前の fix-loop が AC1 を変えずにテストを差し替えたことは、元の形に戻して直っている。
- git 内でコードを動かす書き方（サブコマンド経由）への波及は上の Info のとおり。重大な欠落とは言えない。

VERDICT: OK
