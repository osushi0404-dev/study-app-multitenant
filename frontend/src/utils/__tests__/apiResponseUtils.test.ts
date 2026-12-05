import { ApiResponseUtils } from '../apiResponseUtils';

// 開発だけの出力は、開発のサーバー（mode が development）でだけ出す。
// テストの実行中（mode が test）には出さない（I693）
describe('ApiResponseUtils.debugLog', () => {
  beforeEach(() => {
    vi.spyOn(console, 'group').mockImplementation(() => {});
    vi.spyOn(console, 'log').mockImplementation(() => {});
    vi.spyOn(console, 'groupEnd').mockImplementation(() => {});
  });

  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it('TC-05: テストの実行中は出さない', () => {
    ApiResponseUtils.debugLog('x', { a: 1 });

    expect(console.group).toHaveBeenCalledTimes(0);
  });

  it('TC-06: 開発のサーバーでは出す', () => {
    vi.stubEnv('MODE', 'development');

    ApiResponseUtils.debugLog('x', { a: 1 });

    expect(console.group).toHaveBeenCalledTimes(1);
    expect(console.group).toHaveBeenCalledWith('🔍 x');
  });
});
