/**
 * メンバー管理の行の［その他の操作］の文言（I757 の［組織から外す］・I758 の［管理者にする］［メンバーに戻す］）
 * 文言の正は計画書 plan_I758.md の「9. 確定事項と自律判断」の表
 */
import { AdminPanelSettings, RemoveModerator } from '@mui/icons-material';

import { Member } from '../../types/api';

type Role = Member['role'];

/** 今の役割ごとの、変えた後の役割と文言 */
const ROLE_CHANGE = {
  user: {
    next: 'admin',
    label: '管理者にする',
    icon: <AdminPanelSettings fontSize="small" />,
    title: (userId: string) => `${userId} さんを管理者にしますか？`,
    body: '管理者は、問題・科目・メンバーを管理できます。ほかの人を組織から外すこともできます。',
    done: (userId: string) => `${userId} さんを管理者にしました`,
  },
  admin: {
    next: 'user',
    label: 'メンバーに戻す',
    icon: <RemoveModerator fontSize="small" />,
    title: (userId: string) => `${userId} さんをメンバーに戻しますか？`,
    body: '問題・科目・メンバーの管理ができなくなります。アカウントと学習の記録はそのまま残ります。',
    done: (userId: string) => `${userId} さんをメンバーに戻しました`,
  },
} as const satisfies Record<Role, { next: Role } & Record<string, unknown>>;

// 役割は 2 つだけ。添字で引かず、決まった 2 つの枝で選ぶ
export const roleChangeOf = (role: Role) => (role === 'admin' ? ROLE_CHANGE.admin : ROLE_CHANGE.user);

/**
 * 変えた後の役割（サーバーの応答）から成功の知らせを決める（手元の一覧の役割に頼らない・レビュー F3）。
 * 変えた後が admin なら、user から変えた組（「管理者にする」）の文言
 */
export const roleChangedText = (role: Role, userId: string) =>
  (role === 'admin' ? ROLE_CHANGE.user : ROLE_CHANGE.admin).done(userId);

export const REMOVE_WORDS = {
  label: '組織から外す',
  confirmLabel: '外す',
  title: (userId: string) => `${userId} さんを組織から外しますか？`,
  body: 'この人のアカウントと学習の記録が消えます。元に戻せません。作った科目と問題は組織に残ります。',
} as const;
