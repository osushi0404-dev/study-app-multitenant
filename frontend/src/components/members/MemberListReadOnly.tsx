/**
 * メンバーの一覧（見るだけ・I734）
 * - 「公式」の組織の運営の管理者が、ひとりで使う人の一覧（ユーザー ID・メールアドレス・役割）を見る
 * - 追加・登録用リンク・パスキーの操作は出さない（API も断る）。学習の記録は出さない
 * - 見出しは「メンバー一覧」で、見るだけであることを見出しの下に書く（I737 F9）
 */
import { useState } from 'react';
import { Box, TableCell, TableRow, Typography } from '@mui/material';

import { useMembers } from '../../hooks/useMembers';
import { Member } from '../../types/api';
import MemberListBody, { memberRoleLabel } from './MemberListBody';

const HEADERS = ['ユーザーID', 'メールアドレス', '役割'];
const READ_ONLY_NOTE = 'このページは見るだけです。メンバーの学習の記録は表示されません。';

function MemberListReadOnly({ viewerId }: { viewerId: string }) {
  const [page, setPage] = useState(1);
  const { list } = useMembers(viewerId, page);

  const renderRow = (member: Member) => (
    <TableRow key={member.id}>
      <TableCell sx={{ whiteSpace: 'normal' }}>
        <Box sx={{ minWidth: 120, overflowWrap: 'anywhere' }}>{member.user_id}</Box>
      </TableCell>
      <TableCell sx={{ whiteSpace: 'normal' }}>
        <Box sx={{ minWidth: 160, overflowWrap: 'anywhere' }}>{member.email || '—'}</Box>
      </TableCell>
      <TableCell>{memberRoleLabel(member)}</TableCell>
    </TableRow>
  );

  return (
    <Box sx={{ p: { xs: 1, sm: 3 } }}>
      <Typography variant="h4" component="h1" sx={{ mb: 1 }}>メンバー一覧</Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>{READ_ONLY_NOTE}</Typography>
      <MemberListBody
        list={list}
        page={page}
        onPageChange={setPage}
        headers={HEADERS}
        renderRow={renderRow}
        minWidth={480}
      />
    </Box>
  );
}

export default MemberListReadOnly;
