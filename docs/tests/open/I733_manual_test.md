# I733 手動テスト: Backend Tests を速くする（pytest の並列化とハーネスの組の重さの直し）

比べ方（計画書 9）: 同じコミットの CI を 3 回（最初の 1 回＋ユーザーが GitHub の画面で流し直す 2 回）流し、**3 回の最大値**で比べる。ジョブの時間は `gh run view <run> --json jobs` の `startedAt`〜`completedAt`。変える前の値は計画書の調査結果 1・6 と、イシューの表（3 回）。

| No | 手順 | 期待結果 | 実施者 | 実結果 | 備考 |
|---:|------|----------|--------|--------|------|
| 1 | review-gate を通った HEAD の CI を 3 回流し（最初の 1 回の後、ユーザーに PR の画面の「Re-run all jobs」を 1 回ずつ 2 回頼む。`gh run rerun` は GitHub App の権限不足で使えない・2026-12-09 ユーザー判断）、各回の Backend Tests のジョブの時間を `gh run view <run> --attempt <n> --json jobs` で読む | 3 回とも成功し、3 回とも **3 分 30 秒以下**（今の 4 分 32 秒〜7 分 37 秒より短い） | Claude |  | AC 2・6。ユーザーが流し直せないとき（返信が無い・画面で流せない）は、取れた回の結果だけを書いて止めて聞く（3 回が揃わないまま AC 2・6 を満たしたことにしない） |
| 2 | 1 と同じ 3 回で、CI の全部のジョブのうち一番遅いジョブの時間を読む | 3 回とも **4 分 30 秒以下**（今の約 4.5〜7.6 分。変える前の 3 回の最大 7 分 37 秒） | Claude |  | AC 3 |
| 3 | 1 と同じ 3 回で、Harness Tests 1/4〜4/4 の 4 つのジョブの時間の最大と最小の差を読む | 3 回とも差が **90 秒以下**（今は 2 分 40 秒・run 48270815841 の 5 分 04 秒 − 2 分 24 秒） | Claude |  | AC 4 |
| 4 | 1 の 3 回の Backend Tests のログの最後の集計の行（`N passed`）を読み、変える前（run 48270815841 の `1058 passed`）と比べる | 3 回とも `1060 passed`（1058＋TC-01・TC-02）・`failed`・`skipped`・`error` が 0（変える前の集計にも skipped は無い） | Claude |  | AC 5 |
| 5 | 1 の 3 回のジョブの `runs-on` と料金を確かめる: `.github/workflows/ci.yml` の全部のジョブの `runs-on` を読む | 全部 `ubuntu-latest`（有料の実行環境の名前が無い） | Claude | OK: `ci.yml` の `runs-on` 12 か所すべて `ubuntu-latest` | AC 7 |
| 6 | 1 件が落ちるときに Backend Tests の手順が失敗することを確かめる: 一時のテストのファイル `backend/core/tests/test_i733_tmp_fail.py`（`def test_fail(): assert False`）を置き、CI と同じ形（`pytest -n 4`）で手元のコンテナで流して終了コードを読み、ファイルを消す | 終了コードが 1（0 でない）で、集計に `1 failed` が出る。消した後に `git status` にファイルが残らない | Claude | OK: 手元のコンテナで `pytest -n 4` → exit 1・`1 failed, 1060 passed`。一時ファイルは消し、`git status --short` は空 | AC 8。CI でわざと落とすコミットは作らない（develop に入れない形で手元で確かめる） |
| 7 | 手元の使い方が壊れていないことを確かめる: `docker compose exec backend pytest core/tests/test_I733_test_settings.py`（`-n` なし） | 終了コード 0（1 プロセスで流れ、TC-01 の「並列でないとき」の側が通る） | Claude | OK: exit 0・`2 passed in 0.13s` | イシューの制約「手元の開発環境で pytest を流す使い方も壊さない」 |
| 8 | `git diff origin/develop --stat` で変えたファイルを読む | `backend/` の下で変えたのは `backend/core/settings_test.py`・`backend/pytest.ini`・`backend/requirements-dev.in`・`backend/requirements-dev.txt`・`backend/core/tests/test_I733_test_settings.py` だけ（アプリのコードは変えていない） | Claude | OK: `backend/` の変更は `core/settings_test.py`・`core/tests/test_I733_test_settings.py`・`pytest.ini`・`requirements-dev.in`・`requirements-dev.txt` だけ | AC 9 |
