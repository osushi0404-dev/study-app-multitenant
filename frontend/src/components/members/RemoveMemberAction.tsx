/**
 * 1 人分の［外す］と、その確認のダイアログ（I757）
 * 呼び出しと本人確認は画面の側（MemberManagement）が持ち、この部品は確認と押せる状態だけを持つ。
 * 運営の画面と共有している MemberCredentialActions には入れない（運営の画面に［外す］を出さない）
 */
import { PersonRemove } from '@mui/icons-material';

import ConfirmActionButton from './ConfirmActionButton';

type Props = {
  userId: string;
  removing: boolean;
  onRemove: () => void;
};

const REMOVE_BODY = 'この人のアカウントと学習の記録が消えます。元に戻せません。作った科目と問題は組織に残ります。';

function RemoveMemberAction({ userId, removing, onRemove }: Props) {
  return (
    <ConfirmActionButton
      label="外す"
      icon={<PersonRemove />}
      color="error"
      title={`${userId} さんを組織から外しますか？`}
      body={REMOVE_BODY}
      busy={removing}
      onConfirm={onRemove}
    />
  );
}

export default RemoveMemberAction;
