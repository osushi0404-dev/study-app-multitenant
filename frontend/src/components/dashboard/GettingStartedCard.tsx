/**
 * 組織の管理者のダッシュボードの「はじめにすること」（I678・設計書 4.2 の手順 7）
 *
 * - 項目は「科目を作る」「問題を取り込む」「メンバーを招く」。済んだかはサーバーが組織のデータから判定する
 * - 済み／まだは印の形・色だけでなく文字でも出す（C3）
 * - 「問題を取り込む」は画面からの取り込みの機能（#729）ができるまで押せない。「準備中」を文字で常に出し、
 *   今できる問題管理（1 問ずつ作る）へのリンクを添える
 * - 3 つとも済んだら何も出さない。読み込み中も出さない（済んだ組織で枠が一瞬出て消えないように）
 */
import type { ReactNode } from 'react';
import { Link as RouterLink } from 'react-router-dom';
import {
  Alert, Box, Button, Card, CardContent, Chip, Link, List, ListItem, ListItemIcon, Typography,
} from '@mui/material';
import { CheckCircle, RadioButtonUnchecked, Replay } from '@mui/icons-material';

import { useGettingStarted } from '../../hooks/useGettingStarted';
import { MEMBER_MANAGEMENT_PATH, QUIZ_MANAGEMENT_PATH, SUBJECT_MANAGEMENT_PATH } from '../../constants/routes';

const HEADING_ID = 'getting-started-heading';

type StepProps = {
  done: boolean;
  title: ReactNode;
  /** 済み／まだの後ろに並べる印（準備中など） */
  badge?: ReactNode;
  /** 項目の下の 1 行 */
  note?: ReactNode;
};

function Step({ done, title, badge, note }: StepProps) {
  return (
    <ListItem disableGutters alignItems="flex-start">
      <ListItemIcon sx={{ minWidth: 36, mt: 0.25 }}>
        {done ? <CheckCircle color="success" /> : <RadioButtonUnchecked color="action" />}
      </ListItemIcon>
      <Box>
        <Box sx={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap', columnGap: 1 }}>
          {title}
          <Typography variant="body2" color="text.secondary" component="span">
            {done ? '済み' : 'まだ'}
          </Typography>
          {badge}
        </Box>
        {note && (
          <Typography variant="body2" color="text.secondary">
            {note}
          </Typography>
        )}
      </Box>
    </ListItem>
  );
}

type Props = { userId: string };

function GettingStartedCard({ userId }: Props) {
  const state = useGettingStarted(userId);

  if (state.status === 'loading') return null;
  if (state.status === 'error') {
    return (
      <Alert
        severity="error"
        sx={{ mb: 3 }}
        action={
          <Button color="inherit" size="small" startIcon={<Replay />} onClick={state.retry}>
            再読み込み
          </Button>
        }
      >
        はじめにすることを読み込めませんでした
      </Alert>
    );
  }

  const { has_subject: hasSubject, has_problem: hasProblem, has_other_member: hasOtherMember } = state.data;
  if (hasSubject && hasProblem && hasOtherMember) return null;

  return (
    <Card component="section" aria-labelledby={HEADING_ID} sx={{ mb: 3 }}>
      <CardContent>
        <Typography variant="h6" component="h2" id={HEADING_ID} gutterBottom>
          はじめにすること
        </Typography>
        <List disablePadding>
          <Step
            done={hasSubject}
            title={<Link component={RouterLink} to={SUBJECT_MANAGEMENT_PATH}>科目を作る</Link>}
          />
          <Step
            done={hasProblem}
            title={
              // 押せない項目: href を持たず、フォーカスにも入らない。読み上げには使えないことを伝える
              <Typography
                component="span"
                role="link"
                aria-disabled="true"
                sx={{ color: 'text.disabled', cursor: 'not-allowed' }}
              >
                問題を取り込む
              </Typography>
            }
            badge={<Chip label="準備中" size="small" variant="outlined" />}
            note={
              <>
                今は「<Link component={RouterLink} to={QUIZ_MANAGEMENT_PATH}>問題管理</Link>」で 1 問ずつ作れます
              </>
            }
          />
          <Step
            done={hasOtherMember}
            title={<Link component={RouterLink} to={MEMBER_MANAGEMENT_PATH}>メンバーを招く</Link>}
          />
        </List>
      </CardContent>
    </Card>
  );
}

export default GettingStartedCard;
