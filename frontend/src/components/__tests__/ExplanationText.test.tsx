/**
 * 解説の文の出し方（I652 TC-01〜TC-03）
 * 改行の位置で行を分け、長い英数字は折り返し、文は HTML として読み込まない
 */
import { getDefaultNormalizer, render, screen } from '@testing-library/react';
import ExplanationText from '../ExplanationText';

// 既定の文字の詰め方は改行を空白に変えるので、空白を詰めずに比べる
const keepWhitespace = { normalizer: getDefaultNormalizer({ collapseWhitespace: false }) };

describe('ExplanationText（I652）', () => {
  it('TC-01: 改行を残し、改行の位置で行を分ける指定を持つ', () => {
    render(<ExplanationText text={'1行目\n2行目'} />);

    const el = screen.getByText('1行目\n2行目', keepWhitespace);
    expect(el).toHaveStyle({ whiteSpace: 'pre-line' });
  });

  it('TC-02: HTML の形の文も文字のまま出し、要素を作らない', () => {
    render(<ExplanationText text={'<b>太字</b>の解説'} />);

    // 守りはこの getByText: 読み込まれると <b> が要素になり、文の要素の文字は「の解説」だけになって見つからない
    expect(screen.getByText('<b>太字</b>の解説')).toBeInTheDocument();
  });

  it('TC-03: 区切りの無い長い英数字も枠の中で折り返す指定を持つ', () => {
    const longWord = 'A'.repeat(200);
    render(<ExplanationText text={longWord} />);

    expect(screen.getByText(longWord)).toHaveStyle({ overflowWrap: 'anywhere' });
  });
});
