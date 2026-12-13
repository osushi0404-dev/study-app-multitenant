/**
 * メンバー管理（組織の管理者・I620）
 * - 自分の組織の利用者の一覧・ユーザー ID だけでの追加・登録用リンクの発行と取り消し・パスキーの一覧と削除
 * - 自分以外のメンバー（一般の会員・ほかの管理者）を組織から外す（I757。自分の行には出さない）
 * - 自分以外のメンバーを管理者にする・自分以外の管理者をメンバーに戻す（I758。自分の行には出さない）
 *   どちらも行の［その他の操作］（⋮）のメニューに置く（行の操作が表の外に押し出されないように・I758 AC8）
 * - メンバー管理を使えない管理者（無効・共有の personal の組織）には出さない。判定は裏側の
 *   can_manage_members（API の権限と同じ・I636）
 * - 「公式」の組織の管理者（can_view_members だけが真）には、見るだけの一覧（MemberListReadOnly）を出す（I734）
 * - 本人確認（usePasskeyReauth）は画面に 1 つだけ置き、行どうしで印を共有する
 */
import { useState } from 'react';
import toast from 'react-hot-toast';
import { Alert, Box, Button, TableCell, TableRow, Typography } from '@mui/material';
import { PersonAdd } from '@mui/icons-material';

import { useQueryClient } from '@tanstack/react-query';
import { useAuth } from '../contexts/AuthContext';
import { membersKeyRoot, useMembers } from '../hooks/useMembers';
import { usePasskeys } from '../hooks/usePasskeys';
import { ReauthCancelledError, usePasskeyReauth } from '../hooks/usePasskeyReauth';
import { credentialApi, MEMBERS_BASE } from '../services/member.service';
import { Member, RegistrationLinkIssued } from '../types/api';
import { apiErrorText } from '../utils/passkeyErrors';
import AddMemberDialog from '../components/members/AddMemberDialog';
import MemberListBody, { memberRoleLabel } from '../components/members/MemberListBody';
import MemberListReadOnly from '../components/members/MemberListReadOnly';
import MemberCredentialActions, { ISSUE_FAILED } from '../components/members/MemberCredentialActions';
import RegistrationLinkDialog from '../components/members/RegistrationLinkDialog';
import MemberMoreActions from '../components/members/MemberMoreActions';
import { roleChangeOf, roleChangedText } from '../components/members/memberActions';
import PasskeyReauthDialog from '../components/settings/PasskeyReauthDialog';

const HEADERS = ['ユーザーID', '役割', 'パスキー', '登録用リンク', '操作'];

const formatTime = (value: string) =>
  new Intl.DateTimeFormat('ja-JP', { timeZone: 'Asia/Tokyo', hour: '2-digit', minute: '2-digit' })
    .format(new Date(value));

export const NO_ACCESS = 'このページにアクセスする権限がありません';
const REMOVE_FAILED = '組織から外せませんでした。もう一度お試しください';
const ROLE_CHANGE_FAILED = '役割を変えられませんでした。もう一度お試しください';

const linkLabel = (member: Member): string => {
  if (member.is_self) return '—';
  const expiresAt = member.registration_link_expires_at;
  return expiresAt ? `有効（${formatTime(expiresAt)} まで）` : 'なし';
};

function MemberManagement() {
  const { user } = useAuth();
  if (user?.can_manage_members) {
    return <MemberManagementContent viewerId={user.id} />;
  }
  // 公式の組織の運営の管理者は一覧を見るだけ（追加・登録用リンク・パスキーの操作は出さない・I734）
  if (user?.can_view_members) {
    return <MemberListReadOnly viewerId={user.id} />;
  }
  // どちらでもない人には中身を描かない（一覧の API も呼ばない）
  return (
    <Box sx={{ p: 3 }}>
      <Alert severity="error">{NO_ACCESS}</Alert>
    </Box>
  );
}

function MemberManagementContent({ viewerId }: { viewerId: string }) {
  const [page, setPage] = useState(1);
  const [adding, setAdding] = useState(false);
  const [added, setAdded] = useState<{ userId: string; link: RegistrationLinkIssued } | null>(null);
  // 追加の流れで発行している人の ID（その人の行の［登録用リンク］と［メンバーを追加］を押せなくする・I636 F8）
  const [issuingFor, setIssuingFor] = useState<string | null>(null);
  const queryClient = useQueryClient();
  const { list, create, remove, changeRole } = useMembers(viewerId, page);
  const ownPasskeys = usePasskeys(viewerId);
  const reauth = usePasskeyReauth();

  // 追加 → 本人確認 → 発行を、この画面で続けて行う（追加した人が今のページに無くても発行する・I620 F1）
  const handleAdd = async (userId: string) => {
    const member = await create.mutateAsync(userId);
    setAdding(false);
    toast.success('メンバーを追加しました');
    setIssuingFor(member.id);
    try {
      const link = await reauth.withReauth((token) => credentialApi(MEMBERS_BASE).issueLink(token, member.id));
      setAdded({ userId: member.user_id ?? userId, link });
      toast.success('登録用リンクを発行しました');
      queryClient.invalidateQueries({ queryKey: membersKeyRoot(viewerId) });
    } catch (error) {
      if (!(error instanceof ReauthCancelledError)) toast.error(apiErrorText(error, ISSUE_FAILED));
    } finally {
      setIssuingFor(null);
    }
  };

  const handleRemove = async (member: Member, userId: string) => {
    try {
      await reauth.withReauth((token) => remove.mutateAsync({ reauthToken: token, memberId: member.id }));
      toast.success(`${userId} さんを組織から外しました`);
    } catch (error) {
      if (!(error instanceof ReauthCancelledError)) toast.error(apiErrorText(error, REMOVE_FAILED));
    }
  };

  const handleChangeRole = async (member: Member, userId: string) => {
    const { next } = roleChangeOf(member.role);
    try {
      const updated = await reauth.withReauth((token) =>
        changeRole.mutateAsync({ reauthToken: token, memberId: member.id, role: next }));
      // 知らせはサーバーの応答の役割で決める（手元の一覧の役割に頼らない・I758 レビュー F3）
      toast.success(roleChangedText(updated.role, userId));
    } catch (error) {
      if (!(error instanceof ReauthCancelledError)) toast.error(apiErrorText(error, ROLE_CHANGE_FAILED));
    }
  };

  const renderRow = (member: Member) => {
    const userId = member.user_id ?? '';
    return (
    <TableRow key={member.id}>
      <TableCell sx={{ whiteSpace: 'normal' }}>
        {/* 表のセルの min-width は効き方が決まっていないので、中のブロックの要素に持たせる（I636 F12） */}
        <Box sx={{ minWidth: 120, overflowWrap: 'anywhere' }}>{member.user_id}</Box>
      </TableCell>
      <TableCell>{memberRoleLabel(member)}</TableCell>
      <TableCell>{member.passkey_count} 個</TableCell>
      <TableCell>{linkLabel(member)}</TableCell>
      <TableCell>
        {member.is_self ? (
          <Typography variant="body2" color="text.secondary">（自分は操作できません）</Typography>
        ) : (
          <Box sx={{ display: 'flex', gap: 1, flexWrap: 'nowrap', alignItems: 'center' }}>
            <MemberCredentialActions
              base={MEMBERS_BASE}
              viewerId={viewerId}
              memberId={member.id}
              userId={userId}
              hasOpenLink={member.registration_link_expires_at !== null}
              withReauth={reauth.withReauth}
              issueBusy={issuingFor === member.id}
              wrap={false}
            />
            <MemberMoreActions
              userId={userId}
              role={member.role}
              busy={(changeRole.isPending && changeRole.variables?.memberId === member.id)
                || (remove.isPending && remove.variables?.memberId === member.id)}
              onChangeRole={() => void handleChangeRole(member, userId)}
              onRemove={() => void handleRemove(member, userId)}
            />
          </Box>
        )}
      </TableCell>
    </TableRow>
    );
  };

  return (
    <Box sx={{ p: { xs: 1, sm: 3 } }}>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 2, gap: 1, flexWrap: 'wrap' }}>
        <Typography variant="h4" component="h1">メンバー管理</Typography>
        <Button
          variant="contained"
          startIcon={<PersonAdd />}
          onClick={() => setAdding(true)}
          disabled={issuingFor !== null}
          sx={{ minHeight: 44 }}
        >
          メンバーを追加
        </Button>
      </Box>
      <MemberListBody
        list={list}
        page={page}
        onPageChange={setPage}
        headers={HEADERS}
        renderRow={renderRow}
        minWidth={720}
      />
      <AddMemberDialog open={adding} onAdd={handleAdd} onCancel={() => setAdding(false)} />
      <RegistrationLinkDialog userId={added?.userId ?? ''} link={added?.link ?? null} onClose={() => setAdded(null)} />
      <PasskeyReauthDialog
        open={reauth.dialogOpen}
        hasPasskeys={ownPasskeys.list.status === 'success' && ownPasskeys.list.data.length > 0}
        onSuccess={reauth.complete}
        onCancel={reauth.cancel}
      />
    </Box>
  );
}

export default MemberManagement;
