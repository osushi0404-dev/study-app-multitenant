/**
 * メンバーの一覧の外枠（I620・I734）: 読み込み中・失敗（［再読み込み］）・0 件・表・ページ送りを出し分ける
 * メンバー管理（操作つき）と見るだけの一覧（MemberListReadOnly）が、列の見出しと行だけを渡して使う
 */
import { ReactNode } from 'react';
import {
  Alert,
  Button,
  Pagination,
  Paper,
  Skeleton,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Typography,
} from '@mui/material';

import { LoadState } from '../../hooks/queryLoadState';
import { Member, PaginatedMemberList } from '../../types/api';

export const MEMBERS_PAGE_SIZE = 20;  // 裏側の REST_FRAMEWORK['PAGE_SIZE'] と同じ（ページ数を count から出すため）

export const memberRoleLabel = (member: Member): string =>
  `${member.role === 'admin' ? '管理者' : 'メンバー'}${member.is_active ? '' : '（無効）'}`;

type Props = {
  list: LoadState<PaginatedMemberList> & { retry: () => void };
  page: number;
  onPageChange: (page: number) => void;
  headers: string[];
  renderRow: (member: Member) => ReactNode;
  minWidth: number;
};

function MemberListBody({ list, page, onPageChange, headers, renderRow, minWidth }: Props) {
  if (list.status === 'loading') {
    return <Skeleton variant="rounded" height={160} aria-label="メンバーを読み込み中" />;
  }
  if (list.status === 'error') {
    return (
      <Alert severity="error" action={<Button color="inherit" onClick={list.retry}>再読み込み</Button>}>
        メンバーを読み込めませんでした
      </Alert>
    );
  }
  if (list.data.results.length === 0) {
    return <Typography color="text.secondary">メンバーはまだいません</Typography>;
  }
  const pages = Math.ceil(list.data.count / MEMBERS_PAGE_SIZE);
  return (
    <>
      {/* 狭い画面では列を縮めず、表の中で横に流す（I620 test-gate No.12）。
          横に流れる枠はキーボードでも動かせるよう、名前を付けて Tab で入れるようにする（I636 F10） */}
      <TableContainer
        component={Paper}
        role="region"
        aria-label="メンバーの一覧の表（横に動かせます）"
        tabIndex={0}
        sx={{ overflowX: 'auto' }}
      >
        <Table size="small" aria-label="メンバーの一覧" sx={{ minWidth, '& th, & td': { whiteSpace: 'nowrap' } }}>
          <TableHead>
            <TableRow>
              {headers.map((header) => <TableCell key={header} component="th">{header}</TableCell>)}
            </TableRow>
          </TableHead>
          <TableBody>{list.data.results.map(renderRow)}</TableBody>
        </Table>
      </TableContainer>
      {pages > 1 && (
        <Pagination count={pages} page={page} onChange={(_, value) => onPageChange(value)} sx={{ mt: 2 }} />
      )}
    </>
  );
}

export default MemberListBody;
