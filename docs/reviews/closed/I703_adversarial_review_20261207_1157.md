# 敵対的レビュー [I703]（別プロセス・2026-12-07 11:57）

- 見た範囲: origin/develop...5eead1af6fd83e7fdb7ebac22a6c34fe6b4116c3
- 所要時間: 36 秒（上限 600）
- 人の応答待ち: 0（レビュー役・実験役はすべて --permission-prompts none で起動。拒否 0 件は下の表）
- コンテナ: backend を起こして確かめた（54 秒・締め切りの外）
- 一覧: docs/plans/open/plan_I703.md の「## 必ず確かめる項目」（5 項目）

## 確かめる項目の結果
| 項目 | 観点 | 確かめ方 | 報告 | 実験 | 判定 |
|---|---|---|---|---|---|
| V1 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V2 | 1 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V3 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V4 | 2 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |
| V5 | 3 | 読んで可 | 読んで確認 | ― | 確認済み（読んで） |

## 観点ごとの実行
| 観点 | 終わり方 | 所要 | 実験の往復 | 拒否 | 費用 | 最後のツール呼び出し | その結果（先頭） | 最後の出来事からの経過 |
|---|---|---|---|---|---|---|---|---|
| 1 | 報告あり | 20 秒 | 0 | 0 | $0.2486 | ― | ― | ― |
| 2 | 報告あり | 33 秒 | 0 | 0 | $0.2619 | ― | ― | ― |
| 3 | 報告あり | 23 秒 | 0 | 0 | $0.2501 | ― | ― | ― |

## 実験

## 各観点の報告（本文。機械が読む行は無害化した）

### 観点 1: ロジック回避・実機 repro（ガード・判定・分岐の抜け道を実験で確かめる）

# 敵対的レビュー [I703] ── 観点: 1. ロジック回避・実機 repro

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| なし | ロジック回避 | 反証失敗（新規指摘なし） | - | 静的読解（下の探索した仮説を参照） |

反証失敗（新規指摘なし）。探索した仮説:

1. **作り直しを飛ばす、または本物の固定どうしを比べる**
   - `ci.yml` の段は `cp` で 4 ファイルを `$work` に写し、`compile-requirements.sh "$work"` で `$work` を作り直す。
   - その後 `check-lock-pins.sh . "$work"` が、本物（`.`＝backend）と作り直した結果（`$work`）を比べる。
   - `compile-requirements.sh` は `cd "$dir"` して相対パスの `--output-file` を書く。そのため、作り直しの書き込み先は `$work` だけになる。
   - 比べる対象が作り直した結果になっていることは、この読解で確かめた。
2. **失敗を無視する形**
   - `|| true` は無い。GitHub Actions の既定の `bash -e` では、`work="$(mktemp -d)"` が失敗すると、代入の終了コードも失敗になり、そこで止まる。
   - `compile-requirements.sh` は `set -eu` で動く。`check-lock-pins.sh` の終了コード（1 か 2）は、段の最後のコマンドなので、そのまま段の結果になる。
3. **空の引数で本物のフォルダに切り替わる**
   - 新しい形は `${1-…}` なので、空の文字列は既定値に置き換わらない。その後 `[ -z "$dir" ]` で exit 2 になる。
   - `$work` が空のまま渡ると、`cp … "$work"/` は `/` への書き込みになり、権限エラーで止まる。
   - 「本物のフォルダに切り替わる」経路は見つからなかった。
4. **`check-lock-pins.sh` が何も比べずに合格する**
   - 部品の行（英数字で始まる行）が 0 行なら exit 2。
   - `diff` の終了コードは `case` で 0・1・その他に分けられ、`diff` が失敗した場合も exit 2 になる。
   - 引数が空、またはフォルダでない場合は exit 2。ファイルが無い場合も exit 2。
   - `set -e` は無いが、各分岐で終了コードを明示している。

> ITEM: V2 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 2: テストの false-green・tautology（失敗条件で本当に落ちるか・実装の再確認になっていないか）

# 敵対的レビュー [I703] ── 観点: 2. テストの false-green・tautology

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | テストの false-green | `test_lock_without_pin_lines_is_error` は作り直した側だけを部品なしにする。今の固定だけが部品なしのケースはない。`check-lock-pins.sh` の `\|\|` が `&&` に壊れても、このテストは落ちるが、今の固定側だけが空のときの exit 2 を守るテストはない。検知する経路は diff の exit 1 に残るので影響は小さい。 | backend/core/tests/test_I703_lock_pins.py（`test_lock_without_pin_lines_is_error`）、backend/scripts/check-lock-pins.sh:37 | 静的読解（実験なし） |

反証失敗（Critical/High は新規指摘なし）。

探索した攻め筋:
- **V1（TC-04）**
  - 本物の `check-lock-pins.sh` を `subprocess` で流している。
  - 版の違い・追加・環境条件・オプション行が exit 1 になることを確かめている。
  - ハッシュの行の増加と見出しの Python 版の違いは exit 0 になる。
  - ファイル欠落・部品 0 行・空の引数は exit 2 になる。
  - `pins()` が空を返す形に壊れると、0 行チェックで exit 2 になる。部品の行が取れず比較が空になっても、version などの exit 1 を要求するテストが落ちる。
  - 削除だけのケースは直接はない。`diff` が対称なので問題ない。
- **V4（TC-01〜TC-03）**
  - 上限の値はテストの中で差し替えていない。
  - TC-01 は `app` の設定で `RedisBackend` を作る。
  - TC-02・TC-03 は `settings.CACHES` の写しで `LOCATION` だけを待ち受けに替え、`OPTIONS` は本物のままにしている。
  - 今の設定（上限なし・`IGNORE_EXCEPTIONS` は `default` だけ）では落ちる。
    - TC-01 は結果の保存先が 120 秒の既定で待ち続け、30 秒で未完了になる。
    - TC-02 の `problems`・`analytics` は例外になる。
    - TC-02 の `default` は 4 秒の上限を超える。ただしこれは redis-py の既定 5 秒に頼る分の推測で、実測はしていない。
    - TC-03 は例外か 10 秒超過になる。
  - TC-02 の `sessions` は、`IGNORE_EXCEPTIONS` を足されると例外が出なくなって落ちる。
  - `caplog` が拾えないほうに倒れても、偽の赤になるだけで false-green にはならない。
- **TC-05（`silent_redis`）**
  - 出るときに止めの印を立て、スレッドを `join` してから、待ち受けと受け付けた接続を全部閉じている。
  - テストはスレッドの終了と再接続の拒否を確かめている。
  - ポート再利用による不安定さは Low で、コードレビューの F4 と同じ内容なので件数に数えない。

> ITEM: V1 RESULT=read
> ITEM: V4 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

### 観点 3: 要件・脅威モデルの網羅漏れ（受け入れ条件の抜け・想定攻撃・エッジケース）

# 敵対的レビュー [I703] ── 観点: 3. 要件・脅威モデルの網羅漏れ

## findings
| 重大度 | 観点 | 指摘内容 | 該当箇所 | 再現証跡 |
|--------|------|---------|---------|---------|
| Low | 脅威モデル | `pins()` の行末の ` \` を外す `sed` は CRLF の固定ファイルに合わない。Windows/WSL で `autocrlf` が効いた checkout では全行が違うと判定され、誤検知で落ちる。CI は Linux なので影響しない。コードレビューの F3 と同一なので件数に数えない。 | backend/scripts/check-lock-pins.sh:22-24 | 静的読解（CI は Linux で、安全側に落ちるだけ） |

反証失敗（新規の Critical/High なし）。探索した仮説は次の 3 つ。

1. **ワークフローの変更範囲（V3）**
   - `ci.yml` の差分は、`Lock files match inputs` の段のコメントと `run` だけだった。
   - `permissions`・`on:`・secrets・`pull_request_target` に差分は無い。
   - `mktemp -d` と `cp` は、段の `working-directory: backend` の中の一時フォルダだけを触る。
   - 新しい外部入力や secrets の参照は無い。
   - `.secrets.baseline` の変更は行番号が 58 から 61 に動いただけで、既存の誤検知の登録をずらした分に当たる。
   - GitHub Actions の `run` は既定で `bash -e` で動く。そのため、`compile-requirements.sh` や `check-lock-pins.sh` の失敗は段の失敗として伝わる。`|| true` による無視は無い。
2. **セッションとスロットリングの扱い（V5）**
   - `sessions` の `OPTIONS` は `_REDIS_CACHE_TIMEOUT_OPTIONS` の展開と `CLIENT_CLASS` だけで、`IGNORE_EXCEPTIONS` は足されていない。
   - 管理画面のログインの失敗を無視しない振る舞いは保たれている。
   - `default` は元から `IGNORE_EXCEPTIONS: True` で、スロットリングと django-ratelimit は `default` を使う。
   - 変わったのは上限が 0.5 秒になったことと、無視した失敗がログに残ることだけ。
   - 失敗したら制限をかけずに通す振る舞いは変わらない。
   - ratelimit の設定やスロットリングの設定に差分は無い。
3. **脅威モデルとエッジケース**
   - 依存の取り違えの入口になりうるオプション行（`--extra-index-url` など）は、字下げ・`#`・空行を除いた全部を比べるので、見逃さない。TC-04 の `test_option_line_difference_fails` が確かめている。
   - 部品の行が 0 行のときは exit 2 になり、何も比べずに合格する形を防いでいる。
   - 空の引数は、`compile-requirements.sh` では `${1-…}` と `-z` の検査で、`check-lock-pins.sh` では `-d` の検査で拒む。
   - `DJANGO_REDIS_LOG_IGNORED_EXCEPTIONS` は、redis-py の例外の文に URL のパスワードが入らないので、機密の漏れにならない。

> ITEM: V3 RESULT=read
> ITEM: V5 RESULT=read
> NEW_CRITICAL: 0
> NEW_HIGH: 0

NEW_CRITICAL_TOTAL: 0
NEW_HIGH_TOTAL: 0
UNVERIFIED: 0
REVIEWED_COMMIT: 5eead1af6fd83e7fdb7ebac22a6c34fe6b4116c3
ROUNDS: 1
VERDICT: OK
