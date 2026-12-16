import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import RouteErrorBoundary from '../RouteErrorBoundary';

const FAILURE_MESSAGE = '画面を表示できませんでした。再読み込みしてください。';

function Broken(): never {
  throw new Error('chunk');
}

function Working() {
  return <p>表示できた画面</p>;
}

// 画面の読み込みの失敗・描画の例外を、その場所で受けて、やり直しの操作を出す（I693）
describe('RouteErrorBoundary', () => {
  // jsdom が描画の例外を window の error として出力するのを止める（受け止めた例外の確かめなので）
  const silenceWindowError = (event: ErrorEvent) => event.preventDefault();

  beforeEach(() => {
    // React と部品が出す失敗のログを黙らせる（restoreMocks で毎回戻る）
    vi.spyOn(console, 'error').mockImplementation(() => {});
    window.addEventListener('error', silenceWindowError);
  });

  afterEach(() => {
    window.removeEventListener('error', silenceWindowError);
  });

  it('TC-03: 失敗の文と「再読み込み」を出し、押すとやり直しを呼ぶ', async () => {
    const onRetry = vi.fn();
    const user = userEvent.setup();
    render(
      <RouteErrorBoundary resetKey="/a" onRetry={onRetry}>
        <Broken />
      </RouteErrorBoundary>,
    );

    expect(screen.getByRole('alert')).toHaveTextContent(FAILURE_MESSAGE);
    await user.click(screen.getByRole('button', { name: '再読み込み' }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it('TC-04: 道筋が変わったら失敗の表示を消し、同じ道筋のままなら残す', () => {
    const { rerender } = render(
      <RouteErrorBoundary resetKey="/a" onRetry={vi.fn()}>
        <Broken />
      </RouteErrorBoundary>,
    );
    expect(screen.getByRole('alert')).toBeInTheDocument();

    rerender(
      <RouteErrorBoundary resetKey="/a" onRetry={vi.fn()}>
        <Working />
      </RouteErrorBoundary>,
    );
    expect(screen.getByRole('alert')).toBeInTheDocument();

    rerender(
      <RouteErrorBoundary resetKey="/b" onRetry={vi.fn()}>
        <Working />
      </RouteErrorBoundary>,
    );
    expect(screen.queryByRole('alert')).toBeNull();
    expect(screen.getByText('表示できた画面')).toBeInTheDocument();
  });
});
