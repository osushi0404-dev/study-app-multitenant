/**
 * 1 人分の［その他の操作］（⋮）のメニューと確認のダイアログ（I757 の［組織から外す］・I758 の役割の変更）
 * よく使う［登録用リンク］［パスキー］は行に見えるまま残し、たまに使う役割の変更と、取り消せない［組織から外す］を
 * ここにまとめる（行の操作が表の外に押し出されないように・I758 AC8）。
 * 呼び出しと本人確認は画面の側（MemberManagement）が持ち、この部品は確認と押せる状態だけを持つ。
 * 処理の間はメニューの項目を押せなくする（［その他の操作］のボタンは押せるまま残し、確定の後もフォーカスを戻せるようにする）。
 * 運営の画面と共有している MemberCredentialActions には入れない（運営の画面に出さない）
 */
import { useId, useState } from 'react';
import { Divider, IconButton, ListItemIcon, ListItemText, Menu, MenuItem } from '@mui/material';
import { MoreVert, PersonRemove } from '@mui/icons-material';

import { Member } from '../../types/api';
import ConfirmActionDialog from './ConfirmActionDialog';
import { REMOVE_WORDS, roleChangeOf } from './memberActions';

type Props = {
  userId: string;
  role: Member['role'];
  busy: boolean;
  onChangeRole: () => void;
  onRemove: () => void;
};

type Pending = 'role' | 'remove' | null;

function MemberMoreActions({ userId, role, busy, onChangeRole, onRemove }: Props) {
  const [anchorEl, setAnchorEl] = useState<HTMLElement | null>(null);
  const menuOpen = anchorEl !== null;
  const [pending, setPending] = useState<Pending>(null);
  const buttonId = useId();
  const menuId = useId();
  const change = roleChangeOf(role);

  const choose = (kind: Exclude<Pending, null>) => {
    setAnchorEl(null);
    setPending(kind);
  };

  const confirm = () => {
    const kind = pending;
    setPending(null);
    if (kind === 'role') onChangeRole();
    else if (kind === 'remove') onRemove();
  };

  return (
    <>
      <IconButton
        id={buttonId}
        aria-label={`${userId} さんのその他の操作`}
        aria-haspopup="menu"
        aria-expanded={menuOpen ? 'true' : undefined}
        aria-controls={menuOpen ? menuId : undefined}
        onClick={(event) => setAnchorEl(event.currentTarget)}
        // 右端にそろえ、行ごとに位置を変えない
        sx={{ width: 44, height: 44, ml: 'auto' }}
      >
        <MoreVert />
      </IconButton>
      <Menu
        id={menuId}
        anchorEl={anchorEl}
        open={menuOpen}
        onClose={() => setAnchorEl(null)}
        MenuListProps={{ 'aria-labelledby': buttonId }}
      >
        <MenuItem onClick={() => choose('role')} disabled={busy} sx={{ minHeight: 44 }}>
          <ListItemIcon>{change.icon}</ListItemIcon>
          <ListItemText>{change.label}</ListItemText>
        </MenuItem>
        <Divider />
        <MenuItem onClick={() => choose('remove')} disabled={busy} sx={{ minHeight: 44, color: 'error.main' }}>
          <ListItemIcon sx={{ color: 'error.main' }}><PersonRemove fontSize="small" /></ListItemIcon>
          <ListItemText>{REMOVE_WORDS.label}</ListItemText>
        </MenuItem>
      </Menu>
      <ConfirmActionDialog
        open={pending === 'role'}
        title={change.title(userId)}
        body={change.body}
        confirmLabel={change.label}
        onCancel={() => setPending(null)}
        onConfirm={confirm}
      />
      <ConfirmActionDialog
        open={pending === 'remove'}
        color="error"
        title={REMOVE_WORDS.title(userId)}
        body={REMOVE_WORDS.body}
        confirmLabel={REMOVE_WORDS.confirmLabel}
        onCancel={() => setPending(null)}
        onConfirm={confirm}
      />
    </>
  );
}

export default MemberMoreActions;
