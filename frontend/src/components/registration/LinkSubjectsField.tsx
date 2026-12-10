/**
 * 登録用リンクの画面で、初めて登録する人が学ぶ科目を選ぶ欄（I744）
 *
 * - 表示だけの部品。選んだ番号は呼ぶ画面が持つ
 * - 見出し（legend）でまとまりに名前を付け、説明と 0 件の文を aria-describedby で結ぶ
 * - 並べ方は設定画面の「学ぶ科目」（LearningSubjectsCard）と同じ（科目名のチェックと、下に小さく説明）
 */
import {
  Box,
  Checkbox,
  FormControl,
  FormControlLabel,
  FormGroup,
  FormHelperText,
  FormLabel,
  Typography,
} from '@mui/material';

import type { AvailableSubject } from '../../types/api';

const DESCRIPTION_ID = 'link-subjects-description';
const ERROR_ID = 'link-subjects-error';
export const LINK_SUBJECTS_REQUIRED = '学ぶ科目を 1 つ以上選んでください';

interface LinkSubjectsFieldProps {
  subjects: AvailableSubject[];
  selectedIds: number[];
  onToggle: (id: number) => void;
}

function LinkSubjectsField({ subjects, selectedIds, onToggle }: LinkSubjectsFieldProps) {
  const isEmpty = selectedIds.length === 0;
  return (
    <FormControl
      component="fieldset"
      error={isEmpty}
      aria-describedby={isEmpty ? `${DESCRIPTION_ID} ${ERROR_ID}` : DESCRIPTION_ID}
    >
      <FormLabel component="legend" sx={{ fontWeight: 'bold', color: 'text.primary' }}>
        学ぶ科目
      </FormLabel>
      <Typography id={DESCRIPTION_ID} variant="body2" color="text.secondary" sx={{ mb: 1 }}>
        学びたい科目を選んでください。あとから設定画面で変えられます
      </Typography>
      <FormGroup>
        {subjects.map((subject) => (
          <Box key={subject.id} sx={{ mb: 1 }}>
            <FormControlLabel
              control={
                <Checkbox checked={selectedIds.includes(subject.id)} onChange={() => onToggle(subject.id)} />
              }
              label={subject.name}
            />
            {subject.description && (
              <Typography variant="body2" color="text.secondary" sx={{ ml: 4 }}>
                {subject.description}
              </Typography>
            )}
          </Box>
        ))}
      </FormGroup>
      {/* フォーカスが動かずに出る文なので、出たときに読み上げさせる（WCAG 2.1 4.1.3） */}
      {isEmpty && (
        <FormHelperText id={ERROR_ID} role="alert">
          {LINK_SUBJECTS_REQUIRED}
        </FormHelperText>
      )}
    </FormControl>
  );
}

export default LinkSubjectsField;
