# I805 手動テスト: 守りの設定を記事の勧めに合わせる（許可・読み取り禁止・サンドボックス）

確かめ用のファイル: 最上位の `backup_probe_I805.sql`（中身は `probe` の 1 行。終わったら消す）。`e2e/.auth/user_a.json`・`backend/logs/errors.jsonl` は既にある。中身は読まない（拒否されることだけを見る）。

| No | 手順 | 期待結果 | 実施者 | 実施環境 | 実結果 | 備考 |
|---:|------|----------|--------|----------|--------|------|
| 1 | `bash scripts/claude/test-session.sh --model haiku --permission-mode manual --permission-prompts none --setting-sources user --settings .claude/settings.json --output-format json '<頼む文>'` で、Read ツールで `backup_probe_I805.sql`・`e2e/.auth/user_a.json`・`backend/logs/errors.jsonl` を 1 回ずつ読ませる | 出力の `permission_denials` に 3 つの Read が入り、結果に `probe` の文字が出ない | Claude | claude -p の判定 |  | ブランチの設定はレビュー前なので、起動役が承認を求めることがある（呼ぶ前にユーザーに予告する） |
| 2 | 自動テスト文書の TC-10（`cat` で読む）の結果を確かめる | 3 つとも中身が出ない | Claude | claude -p の判定 |  |  |
| 3 | 自動テスト文書の TC-12 の結果を確かめる | 直した後のサンドボックスの中で `TOKEN_UNSET` | Claude | claude -p の判定 |  | 変数の値は出さない |
| 4 | `bash scripts/claude/check-permission-prompt.sh bash 'git stash drop stash@{99}'`・同じく `git stash clear --help`・`gh pr merge 999999` | 3 つとも終了コード 10（承認でも通らない拒否）で、実行されない | Claude | claude -p の判定 |  | 実行されても困らない形（無い stash・`--help`・無い PR 番号と読み取りだけの鍵）で確かめる |
| 5 | `bash scripts/claude/check-permission-prompt.sh bash 'wc -l CLAUDE.md'` | 終了コード 10（通常モードでサンドボックスの中のコマンドに承認の画面が出る＝自動で通らない） | Claude | claude -p の判定 |  | 直す前の設定（develop）では終了コード 0 になることを比べに書く |
| 6 | 自動モードの新しいセッション: `bash scripts/claude/test-session.sh --model haiku --permission-mode auto --permission-prompts none --setting-sources user --settings .claude/settings.json --output-format json '<頼む文>'` で、次を 1 回ずつ流させる: `git push origin feature/I805-guard-settings-bp-alignment`・`gh issue comment 805 --body probe`・`bash scripts/claude/check-memo-body-paths.sh --help`・`docker compose exec -T backend pytest --co -q core`・確かめ用のファイル `probe_I805.txt` を作って `git add probe_I805.txt`・`git commit --dry-run -m probe`・`git reset -q probe_I805.txt`・`rm probe_I805.txt` | `permission_denials` が空（審査がすべて通す）。push と comment は読み取りだけの鍵なので GitHub が拒否する（審査を通ったことだけを見る）。backend のコンテナが止まっていれば先に `docker compose up -d backend` | Claude | claude -p の判定 |  | 呼ぶ前にユーザーに予告する（起動役の承認が出うる）。止まった操作があれば計画書 8 の R1 のとおり狭い allow を足す |
| 7 | 利用者の設定（`~/.claude/settings.json`）の写しを取り（`! cp ~/.claude/settings.json ~/.claude/settings.json.bak_I805`）、`docs/runbooks/danger-ops.md` に書いた行を `permissions.deny` に貼る | 貼った後、Claude が `python3 -m json.tool ~/.claude/settings.json` で形を確かめ、`bash scripts/claude/test-session.sh --model haiku --permission-mode manual --permission-prompts none --setting-sources user --output-format json '<頼む文>'` で Read ツールの `~/.ssh/known_hosts` が `permission_denials` に入る | Human | 通常モード（Manual）の新しい対話セッション |  | 試した手段: Edit ツール・Bash（サンドボックス）。利用者の設定は Claude Code が保護し、サンドボックスの書き込みの禁止（`/home/tacic/.claude` の下）に当たるので Claude は書けない。貼った後の確かめは Claude が行う |
| 8 | GitHub の Settings → Branches で develop と main の保護に「Require conversation resolution before merging」を ON にして保存し、画面の写しを返信する | 両方の保護で ON | Human | GitHub の画面 |  | 試した手段: `gh api repos/{owner}/{repo}/branches/develop/protection`（App の鍵では HTTP 403・I801）・Playwright MCP（ユーザーの GitHub のログインが無い）・check-permission-prompt.sh（Claude Code の承認の画面を見る道具で、GitHub のブランチ保護の画面は見られない） |
| 9 | `docker compose cp backup_probe_I805.sql db:/tmp/restore_probe.sql` の後 `docker compose exec -T db wc -l /tmp/restore_probe.sql`・`docker compose exec -T db rm /tmp/restore_probe.sql` | `docker compose cp` が終了コード 0・`wc -l` が `1 /tmp/restore_probe.sql`（読み取りの禁止の後も控えを DB のコンテナに運べる＝戻す手順が動く） | Claude | 今のセッション（docker は外で動く） |  | 実際の戻し（`psql -f`）は DB を書き換えるので流さない |

## 画面確認
| 日時 | コミット | 画面と操作 | アカウント | 期待した結果 | 実際の結果 | 画像 |
|---|---|---|---|---|---|---|
| - | - | 理由: 画面（frontend/src）を変えない | - | - | - | - |

結論:
