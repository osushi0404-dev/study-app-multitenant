/**
 * 元に戻せない操作の欄（組織の解約・退会）の枠（I760）。赤の枠で、ほかの欄と見分けられるようにする
 */
export const dangerCardProps = {
  variant: 'outlined',
  sx: { borderColor: 'error.main' },
} as const;
