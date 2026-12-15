# I760 レビュー: 組織の管理者が組織を解約する（根幹）

## 変更概要
- 組織の管理者が設定の画面から組織を解約し、組織とその中のすべてを消せるようにする（`DELETE /api/organization/`・設定の画面の「組織の解約」の欄）
- 退会の欄の「ほかに管理者がいない」ときの理由の文を、解約できる組織とできない組織で分ける。退会のロックを 1 回にする（I759 の F1）

## 変更点
- （implement で書く）

## 影響範囲
- Backend/Frontend/DB/Config: Backend は accounts（views・account_deletion・registration_links）とスキーマ。Frontend は設定の画面・AuthContext・organization.service・新しいフック。DB・Config の変更なし

## テスト結果
- 自動: （test-gate で書く）
- 手動: （test-gate で書く）

## 計画との差分
- なし

## ロールバック
- PR を戻す（revert）。マイグレーションなし。開発の DB は控え `backup_I760_before_20261215_123813.sql` から戻せる

## 自律判断の記録
<!-- 各段階が、止めずに自分で決めたことを `- [段階] 決めたこと — 理由` で足す。段階の結線の行（STAGE_DONE:）はこのファイルの末尾に足す -->
- [plan] 確認のダイアログの本文・確定のボタンの言葉（「解約する」）・失敗の文を、委任（2026-12-15「UI/UX 的に最適なものにして」）の範囲で決めた — 退会の欄と同じ部品・同じ形にそろえる
- [plan] 退会のロックは同じ組織の管理者の行も 1 回で取る形にした（R3）— 2 回目のロックをやめるのがいちばん単純に F1 の行き詰まりを無くせる
- [plan] `git push -u` の上流の設定が `.git/config` のロック（`config.lock`）で書けなかった。push はブランチ名を書いて行う — 返事待ちの `config.lock` には触らない
- [plan-review] 計画レビューの Warning 2 件（運営のいる組織の退会の案内・TC-01 のログインの期待）を計画とテスト文書に反映し、再レビューはしない — 方式・範囲・受け入れ条件を変えない追記だけ
- [design-security-review] Blocker 0 件。CASCADE がほかの組織の行に及ぶ形（RESTRICT の 500 を含む）は Low とし、TC-01 の数で守る — 今の作りでそうした行は作られず、起きても全部戻る側に倒れる

STAGE_DONE: plan NEXT: plan-review
STAGE_DONE: plan-review NEXT: design-security-review
STAGE_DONE: design-security-review NEXT: implement
