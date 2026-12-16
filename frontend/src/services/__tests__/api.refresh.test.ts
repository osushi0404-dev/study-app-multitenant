/**
 * I502: 401 のときのトークンの延長（宛先・新しい refresh の保存・1 回にまとめる・別タブ・期限切れの移動）
 *
 * axios-mock-adapter を付けたインスタンスと、移動を受ける関数を ApiClient に渡し、
 * インターセプタの流れを実際の経路で通して確かめる（window.location は書き換えない）。
 * TC 詳細: docs/tests/open/I502_auto_test.md
 */
import type { Mock } from 'vitest';
import axios from 'axios';
import MockAdapter from 'axios-mock-adapter';

import { ApiClient, TOKEN_REFRESH_URL } from '../api';

vi.mock('react-hot-toast', () => ({
  toast: { error: vi.fn() },
}));

const refreshCalls = (mock: MockAdapter) =>
  mock.history.post.filter((request) => request.url === TOKEN_REFRESH_URL);

const bodyOf = (request: { data?: unknown }) => JSON.parse(request.data as string);

describe('api client の延長（I502）', () => {
  let mock: MockAdapter;
  let redirect: Mock;
  let client: ApiClient;

  beforeEach(() => {
    const instance = axios.create();
    mock = new MockAdapter(instance);
    redirect = vi.fn();
    client = new ApiClient(instance, redirect);
    localStorage.clear();
    localStorage.setItem('accessToken', 'old-access');
    localStorage.setItem('refreshToken', 'old-refresh');
    localStorage.setItem('user', '{"id":"u-1"}');
    window.history.pushState({}, '', '/quiz?subject=1');
  });

  afterEach(() => {
    mock.restore();
    window.history.pushState({}, '', '/');
  });

  it('I502 TC-01: 401 のとき /api/auth/refresh/ で延長し、元の操作が成功する', async () => {
    mock.onGet('/api/subjects/').replyOnce(401);
    mock.onGet('/api/subjects/').replyOnce(200, [{ id: 1 }]);
    mock.onPost('/api/auth/refresh/').replyOnce(200, { access: 'new-access', refresh: 'new-refresh' });

    const response = await client.get('/api/subjects/');

    expect(response.status).toBe(200);
    expect(response.data).toEqual([{ id: 1 }]);
    expect(refreshCalls(mock)).toHaveLength(1);
    expect(bodyOf(refreshCalls(mock)[0])).toEqual({ refresh: 'old-refresh' });
    expect(mock.history.get[1].headers?.Authorization).toBe('Bearer new-access');
    expect(localStorage.getItem('accessToken')).toBe('new-access');
    expect(redirect).not.toHaveBeenCalled();
  });

  it('I502 TC-02: 延長で返った新しい refresh を保存し、次の延長で送る', async () => {
    mock.onGet('/api/subjects/').replyOnce(401);
    mock.onGet('/api/subjects/').replyOnce(200, []);
    mock.onPost('/api/auth/refresh/').replyOnce(200, { access: 'new-access', refresh: 'new-refresh' });
    await client.get('/api/subjects/');

    mock.onGet('/api/subjects/').replyOnce(401);
    mock.onGet('/api/subjects/').replyOnce(200, []);
    mock.onPost('/api/auth/refresh/').replyOnce(200, { access: 'newer-access', refresh: 'newer-refresh' });
    await client.get('/api/subjects/');

    expect(bodyOf(refreshCalls(mock)[1])).toEqual({ refresh: 'new-refresh' });
    expect(localStorage.getItem('refreshToken')).toBe('newer-refresh');
  });

  it('I502 TC-03: 同時に 3 つの 401 が来ても延長は 1 回で、3 つとも成功する', async () => {
    ['/a/', '/b/', '/c/'].forEach((url) => {
      mock.onGet(url).replyOnce(401);
      mock.onGet(url).replyOnce(200, { url });
    });
    mock.onPost('/api/auth/refresh/').reply(200, { access: 'new-access', refresh: 'new-refresh' });

    const responses = await Promise.all([client.get('/a/'), client.get('/b/'), client.get('/c/')]);

    expect(responses.map((response) => response.status)).toEqual([200, 200, 200]);
    expect(refreshCalls(mock)).toHaveLength(1);
  });

  it('I502 TC-16: 延長の後のやり直しがまた 401 なら、延長を繰り返さずに失敗する', async () => {
    mock.onGet('/api/subjects/').reply(401);
    mock.onPost('/api/auth/refresh/').reply(200, { access: 'new-access', refresh: 'new-refresh' });

    await expect(client.get('/api/subjects/')).rejects.toMatchObject({ response: { status: 401 } });

    expect(refreshCalls(mock)).toHaveLength(1);
    expect(mock.history.get).toHaveLength(2);
    expect(redirect).not.toHaveBeenCalled();
  });

  it('I502 TC-04: 延長も 401 なら延長をやり直さず、トークンを消してログイン画面へ 1 回移る', async () => {
    mock.onGet('/api/subjects/').reply(401);
    mock.onPost('/api/auth/refresh/').reply(401);
    vi.spyOn(console, 'error').mockImplementation(() => undefined);

    await expect(client.get('/api/subjects/')).rejects.toMatchObject({ response: { status: 401 } });

    expect(refreshCalls(mock)).toHaveLength(1);
    expect(localStorage.getItem('accessToken')).toBeNull();
    expect(localStorage.getItem('refreshToken')).toBeNull();
    expect(localStorage.getItem('user')).toBeNull();
    expect(redirect).toHaveBeenCalledTimes(1);
    expect(redirect).toHaveBeenCalledWith('/login?reason=session_expired&next=%2Fquiz%3Fsubject%3D1');
  });

  it('I502 TC-05: 別のタブが先に延長していたら、そのタブの access で元の操作を続ける', async () => {
    mock.onGet('/api/subjects/').replyOnce(401);
    mock.onGet('/api/subjects/').replyOnce(200, []);
    mock.onPost('/api/auth/refresh/').reply(() => {
      localStorage.setItem('refreshToken', 'other-tab-refresh');
      localStorage.setItem('accessToken', 'other-tab-access');
      return [401];
    });

    const response = await client.get('/api/subjects/');

    expect(response.status).toBe(200);
    expect(mock.history.get[1].headers?.Authorization).toBe('Bearer other-tab-access');
    expect(redirect).not.toHaveBeenCalled();
    expect(localStorage.getItem('refreshToken')).toBe('other-tab-refresh');
  });

  it('I502 TC-06: 延長の失敗の記録にトークンを出さない', async () => {
    mock.onGet('/api/subjects/').reply(401);
    mock.onPost('/api/auth/refresh/').reply(401);
    const consoleError = vi.spyOn(console, 'error').mockImplementation(() => undefined);

    await expect(client.get('/api/subjects/')).rejects.toBeTruthy();

    expect(consoleError).toHaveBeenCalledWith('Token refresh failed:', 401);
    const logged = consoleError.mock.calls.map((args) => args.map(String).join(' ')).join('\n');
    expect(logged).not.toContain('old-refresh');
    expect(logged).not.toContain('old-access');
  });

  it('I502 TC-07: ログイン画面にいるときは移らない（トークンは消す）', async () => {
    window.history.pushState({}, '', '/login');
    mock.onGet('/api/settings/').reply(401);
    mock.onPost('/api/auth/refresh/').reply(401);
    vi.spyOn(console, 'error').mockImplementation(() => undefined);

    await expect(client.get('/api/settings/')).rejects.toBeTruthy();

    expect(redirect).not.toHaveBeenCalled();
    expect(localStorage.getItem('accessToken')).toBeNull();
  });

  it('I666 TC-23d: 新しく使い始める登録の画面（/signup）にいるときも移らない', async () => {
    window.history.pushState({}, '', '/signup');
    mock.onGet('/api/settings/').reply(401);
    mock.onPost('/api/auth/refresh/').reply(401);
    vi.spyOn(console, 'error').mockImplementation(() => undefined);

    await expect(client.get('/api/settings/')).rejects.toBeTruthy();

    expect(redirect).not.toHaveBeenCalled();
  });
});
