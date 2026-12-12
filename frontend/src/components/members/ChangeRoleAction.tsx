/**
 * 1 人分の［管理者にする］／［メンバーに戻す］と、その確認のダイアログ（I758）
 * 呼び出しと本人確認は画面の側（MemberManagement）が持ち、この部品は確認と押せる状態だけを持つ。
 * 運営の画面と共有している MemberCredentialActions には入れない（運営の画面に出さない）。
 * 取り消せる操作なので、取り消せない［外す］の赤は使わない
 */
import { AdminPanelSettings, RemoveModerator } from '@mui/icons-material';

import { Member } from '../../types/api';
import ConfirmActionButton from './ConfirmActionButton';

type Role = Member['role'];

/** 今の役割ごとの、変えた後の役割と文言（画面の知らせも roleChangeOf で読む） */
const ROLE_CHANGE = {
  user: {
    next: 'admin',
    label: '管理者にする',
    icon: <AdminPanelSettings />,
    title: (userId: string) => `${userId} さんを管理者にしますか？`,
    body: '管理者は、問題・科目・メンバーを管理できます。ほかの人を組織から外すこともできます。',
    done: (userId: string) => `${userId} さんを管理者にしました`,
  },
  admin: {
    next: 'user',
    label: 'メンバーに戻す',
    icon: <RemoveModerator />,
    title: (userId: string) => `${userId} さんをメンバーに戻しますか？`,
    body: '問題・科目・メンバーの管理ができなくなります。アカウントと学習の記録はそのまま残ります。',
    done: (userId: string) => `${userId} さんをメンバーに戻しました`,
  },
} as const satisfies Record<Role, { next: Role } & Record<string, unknown>>;

// 役割は 2 つだけ。添字で引かず、決まった 2 つの枝で選ぶ
export const roleChangeOf = (role: Role) => (role === 'admin' ? ROLE_CHANGE.admin : ROLE_CHANGE.user);

type Props = {
  userId: string;
  role: Role;
  changing: boolean;
  onChange: () => void;
};

function ChangeRoleAction({ userId, role, changing, onChange }: Props) {
  const words = roleChangeOf(role);
  return (
    <ConfirmActionButton
      label={words.label}
      icon={words.icon}
      title={words.title(userId)}
      body={words.body}
      busy={changing}
      onConfirm={onChange}
    />
  );
}

export default ChangeRoleAction;
