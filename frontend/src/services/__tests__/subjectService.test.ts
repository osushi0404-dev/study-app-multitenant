/**
 * 科目のサービス層（I753・TC-F12）
 * 削除の失敗の知らせはダイアログが出すので、共通の通知を止めて送る
 */
import type { Mocked } from 'vitest';
import { apiClient } from '../api';
import SubjectService from '../subjectService';

vi.mock('../api', () => ({
  apiClient: { delete: vi.fn(), get: vi.fn() },
}));

const api = apiClient as Mocked<typeof apiClient>;

describe('SubjectService.deleteSubject', () => {
  it('TC-F12: 共通の通知を出さない指定（skipErrorToast）を付けて DELETE を送る', async () => {
    api.delete.mockResolvedValue({ data: undefined } as never);

    await SubjectService.deleteSubject(7);

    expect(api.delete).toHaveBeenCalledWith('/api/subjects/7/', { skipErrorToast: true });
  });
});

describe('SubjectService の科目管理の取得（I753・TC-F15）', () => {
  it('一覧の取得は共通の通知を止めて送る（失敗は画面の中に出す）', async () => {
    api.get.mockResolvedValue({ data: [] } as never);

    await SubjectService.getOrgSubjects();

    expect(api.get).toHaveBeenCalledWith('/api/organizations/subjects/', { skipErrorToast: true });
  });

  it('詳細の取得は共通の通知を止めて送る（失敗・見つからないは画面の中に出す）', async () => {
    api.get.mockResolvedValue({ data: { id: 7 } } as never);

    await SubjectService.getSubject(7);

    expect(api.get).toHaveBeenCalledWith('/api/subjects/7/', { skipErrorToast: true });
  });
});
