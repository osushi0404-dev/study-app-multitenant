/**
 * I678 TC-11: 組織の管理者の「はじめにすること」のカード
 */
import type { Mock } from 'vitest';
import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';

import GettingStartedCard from '../GettingStartedCard';
import apiClient from '../../../services/api';
import { GettingStarted } from '../../../types/api';

vi.mock('../../../services/api');

const URL = '/api/dashboard/getting-started/';
const mockGet = apiClient.get as Mock;

const NOTHING: GettingStarted = { has_subject: false, has_problem: false, has_other_member: false };

const respond = (data: GettingStarted) => {
  mockGet.mockImplementation((url: string) =>
    url === URL ? Promise.resolve({ data }) : Promise.reject(new Error(`unexpected ${url}`)));
};

const renderCard = () => {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <GettingStartedCard userId="admin-1" />
      </MemoryRouter>
    </QueryClientProvider>,
  );
};

const getCalls = () => mockGet.mock.calls.filter(([url]) => url === URL).length;

describe('GettingStartedCard', () => {
  beforeEach(() => {
    mockGet.mockReset();
  });

  it('TC-11a: 何も済んでいないとき、3 項目とリンク・準備中の表示が出る', async () => {
    respond(NOTHING);
    renderCard();

    expect(await screen.findByRole('heading', { name: 'はじめにすること' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: '科目を作る' })).toHaveAttribute('href', '/subject-management');
    expect(screen.getByRole('link', { name: 'メンバーを招く' })).toHaveAttribute('href', '/members');

    const importItem = screen.getByRole('link', { name: '問題を取り込む' });
    expect(importItem).toHaveAttribute('aria-disabled', 'true');
    expect(importItem).not.toHaveAttribute('href');
    expect(screen.getByText('準備中')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: '問題管理' })).toHaveAttribute('href', '/quiz-management');

    expect(screen.getAllByText('まだ')).toHaveLength(3);
    expect(screen.queryByText('済み')).not.toBeInTheDocument();
  });

  it('TC-11b: 済んだ項目には「済み」の文字が出る', async () => {
    respond({ ...NOTHING, has_subject: true });
    renderCard();

    await screen.findByRole('heading', { name: 'はじめにすること' });
    expect(screen.getAllByText('済み')).toHaveLength(1);
    expect(screen.getAllByText('まだ')).toHaveLength(2);
  });

  it('TC-11c: 3 つとも済んだら何も出ない', async () => {
    respond({ has_subject: true, has_problem: true, has_other_member: true });
    renderCard();

    await waitFor(() => expect(getCalls()).toBe(1));
    // 応答を受け取った後も見出しが出ない
    await waitFor(() => expect(screen.queryByRole('heading', { name: 'はじめにすること' })).not.toBeInTheDocument());
    expect(screen.queryByText('まだ')).not.toBeInTheDocument();
  });

  it('TC-11d: 取得に失敗したら知らせて、再読み込みで取り直す', async () => {
    mockGet.mockRejectedValue(new Error('network'));
    renderCard();

    expect(await screen.findByText('はじめにすることを読み込めませんでした')).toBeInTheDocument();
    const before = getCalls();
    await userEvent.setup().click(screen.getByRole('button', { name: '再読み込み' }));
    await waitFor(() => expect(getCalls()).toBe(before + 1));
  });
});
