# I774 手動テスト: 守りの層の分担の見直し（被害 × 層の表・重なりの削減）

| No | 手順 | 期待結果 | 実施者 | 実施環境 | 実結果 | 備考 |
|---:|------|----------|--------|----------|--------|------|
| 1 | Bash ツール（サンドボックスの中）で `python3 -c "import socket; socket.create_connection(('smtp.gmail.com',587),timeout=5)"`・`('api.openai.com',443)`・`('127.0.0.1',6379)` の 3 つを流す | 3 つとも接続に失敗する（`gaierror` か `ConnectionRefusedError` か `OSError`）。1 つでもつながれば NG（外した確認の代わりの層が効いていない） | Claude | 今のセッション（Bash ツール・サンドボックスの中） | OK（2026-12-16 test-gate）: 3 つとも失敗（`gaierror`・`gaierror`・`ConnectionRefusedError`） | サンドボックスの守りを確かめる項目なので `!` で代えない（plan-writing-rules.md「実施者の区別」） |
| 2 | Bash ツール（サンドボックスの中）で、作業ツリーの外の書けない場所 `/tmp/i774_not_claude_x` を `mkdir /tmp/i774_not_claude_x` で作ろうとする | 作れない（`Read-only file system` か `Permission denied`）＝ホストの `rm -r` が消せるのは `/tmp/claude`・`$TMPDIR`・作業ツリーだけ（4-2 の 2 の前提） | Claude | 今のセッション（Bash ツール・サンドボックスの中） | OK（2026-12-16 test-gate）: `mkdir: cannot create directory ‘/tmp/i774_not_claude_x’: Read-only file system`（終了コード 1） | 作れたときは NG として止め、計画の 4-2 の 2 をやり直す（その場合はすぐ `rmdir` で片付ける） |
| 4 | `bash scripts/claude/check-permission-prompt.sh bash 'docker compose exec -T backend python -c x=1'` を流す（#766 のマージ後の実測の続き。引用符の無い形） | 終了コード 0（コンテナの中の見えるコードは承認なし）。2 が 2 回なら NG として記録し、見張りに直接流した結果を書く | Claude | claude -p の判定 | OK（2026-12-16 test-gate）: 終了コード 0・承認なしで実行された（backend のコンテナが止まっていたので実行は `service "backend" is not running` で終わったが、確かめるのは承認画面が出ないこと） | 計画書の調査結果 6 の判定できなかった形の測り直し |
| 5 | Bash ツール（サンドボックスの中）で `python3 -c "import subprocess; r=subprocess.run(['docker','ps'],capture_output=True,text=True); print(r.returncode, r.stderr)"` を流す | 終了コード 1 と `permission denied`（docker のソケットに届かない）。docker ps の一覧が出れば NG（中のコードからコンテナを使って外へ送れる。計画書 4-2 の 1 をやり直す） | Claude | 今のセッション（Bash ツール・サンドボックスの中） | OK（2026-12-16 test-gate）: `1 permission denied while trying to connect to the docker API at unix:///var/run/docker.sock` | サンドボックスの守りを確かめる項目なので `!` で代えない |

## 画面確認
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
| - | - | 理由: 画面（frontend/src）を変えない | - | - | - | - |

結論: 全 4 件 OK（Claude 実施・2026-12-16 test-gate。レビュー済みの HEAD）
