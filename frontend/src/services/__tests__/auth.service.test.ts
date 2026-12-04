/**
 * I502: ログアウトの API の失敗の扱いと、期限切れのアクセストークンでのログアウト
 * TC 詳細: docs/tests/open/I502_auto_test.md
 */
import axios from 'axios';
import MockAdapter from 'axios-mock-adapter';

import { ApiClient, TOKEN_REFRESH_URL } from '../api';
import { AuthService } from '../auth.service';

jest.mock('react-hot-toast', () => ({
  toast: { error: jest.fn() },
}));

describe('AuthService.logout（I502）', () => {
  let mock: MockAdapter;
  let client: ApiClient;
  let service: AuthService;

  beforeEach(() => {
    const instance = axios.create();
    mock = new MockAdapter(instance);
    client = new ApiClient(instance, jest.fn());
    service = new AuthService(client);
    localStorage.clear();
    localStorage.setItem('user', '{"id":"u-1"}');
  });

  afterEach(() => {
    mock.restore();
    jest.restoreAllMocks();
  });

  it('I502 TC-08: ログアウトの API が失敗しても手元のトークンを消し、記録にトークンを出さない', async () => {
    localStorage.setItem('accessToken', 'old-access');
    localStorage.setItem('refreshToken', 'old-refresh');
    mock.onPost('/api/auth/logout/').reply(400);
    const consoleError = jest.spyOn(console, 'error').mockImplementation(() => undefined);

    await expect(service.logout()).resolves.toBeUndefined();

    expect(localStorage.getItem('accessToken')).toBeNull();
    expect(localStorage.getItem('refreshToken')).toBeNull();
    expect(localStorage.getItem('user')).toBeNull();
    expect(consoleError).toHaveBeenCalledWith('Logout API call failed:', 400);
    const logged = consoleError.mock.calls.map((args) => args.map(String).join(' ')).join('\n');
    expect(logged).not.toContain('old-refresh');
    expect(logged).not.toContain('old-access');
  });

  it('I502 TC-15: 期限切れのアクセストークンでも延長せず、ヘッダー無しで今の refresh を送る', async () => {
    client.setAuthToken('expired-access');
    localStorage.setItem('accessToken', 'expired-access');
    localStorage.setItem('refreshToken', 'current-refresh');
    mock.onPost('/api/auth/logout/').reply(401);
    mock.onPost(TOKEN_REFRESH_URL).reply(200, { access: 'a2', refresh: 'r2' });
    jest.spyOn(console, 'error').mockImplementation(() => undefined);

    await service.logout();

    const logoutCalls = mock.history.post.filter((request) => request.url === '/api/auth/logout/');
    expect(logoutCalls).toHaveLength(1);
    expect(JSON.parse(logoutCalls[0].data as string)).toEqual({ refresh: 'current-refresh' });
    expect(logoutCalls[0].headers?.Authorization).toBeUndefined();
    expect(mock.history.post.filter((request) => request.url === TOKEN_REFRESH_URL)).toHaveLength(0);
    expect(localStorage.getItem('accessToken')).toBeNull();
    expect(localStorage.getItem('refreshToken')).toBeNull();
    expect(localStorage.getItem('user')).toBeNull();
  });
});
