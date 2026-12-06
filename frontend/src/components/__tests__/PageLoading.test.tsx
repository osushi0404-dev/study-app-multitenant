import { act, render, screen } from '@testing-library/react';

import PageLoading, { PAGE_LOADING_DELAY_MS } from '../PageLoading';

// 画面のファイルを読み込む間の印は、一瞬で読み終わるときのちらつきを防ぐため、
// 決めた時間がたってから出す（I693）
describe('PageLoading', () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('TC-01・TC-02: 決めた時間の前は印を出さず、たったら名前つきの印を出す', () => {
    render(<PageLoading />);

    act(() => {
      vi.advanceTimersByTime(PAGE_LOADING_DELAY_MS - 1);
    });
    expect(screen.queryByRole('progressbar')).toBeNull();

    act(() => {
      vi.advanceTimersByTime(1);
    });
    expect(screen.getByRole('progressbar', { name: '画面を読み込んでいます' })).toBeInTheDocument();
  });
});
