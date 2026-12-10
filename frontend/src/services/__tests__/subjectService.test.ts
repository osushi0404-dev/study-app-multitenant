/**
 * 科目のサービス層（I753・TC-F12）
 * 削除の失敗の知らせはダイアログが出すので、共通の通知を止めて送る
 */
import type { Mocked } from 'vitest';
import { apiClient } from '../api';
import SubjectService from '../subjectService';

vi.mock('../api', () => ({
  apiClient: { delete: vi.fn() },
}));

const api = apiClient as Mocked<typeof apiClient>;

describe('SubjectService.deleteSubject', () => {
  it('TC-F12: 共通の通知を出さない指定（skipErrorToast）を付けて DELETE を送る', async () => {
    api.delete.mockResolvedValue({ data: undefined } as never);

    await SubjectService.deleteSubject(7);

    expect(api.delete).toHaveBeenCalledWith('/api/subjects/7/', { skipErrorToast: true });
  });
});
