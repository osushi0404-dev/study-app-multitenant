import { Typography } from '@mui/material';

type Props = {
  text: string;
};

/**
 * 解説の文を、改行の位置で行を分けて出す（I652）。
 * pre-line は改行だけを残し、連続した空白は今までどおり詰める（改行の無い解説の見た目は変わらない）。
 * 文は子として渡すだけで、HTML として読み込まない
 */
function ExplanationText({ text }: Props) {
  return (
    <Typography variant="body2" sx={{ whiteSpace: 'pre-line', overflowWrap: 'anywhere' }}>
      {text}
    </Typography>
  );
}

export default ExplanationText;
