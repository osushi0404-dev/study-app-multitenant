/**
 * メニューの「メンバー管理」の出し分け（I620・TC-20）
 * 人を迎えられる組織の管理者だけに出す。判定は裏側の can_manage_members（API の権限と同じ・I636 TC-10）
 */
import React from 'react';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import Layout from '../Layout';

let mockUser: Record<string, unknown> = {};
vi.mock('../../contexts/AuthContext', () => ({
  useAuth: () => ({ user: mockUser, logout: vi.fn() }),
}));

vi.mock('../../contexts/ThemeContext', () => ({
  useTheme: () => ({ darkMode: false, toggleDarkMode: vi.fn() }),
}));

vi.mock('../AccessibilityProvider', () => ({
  AccessibilityToggleButton: () => null,
}));

const mountLayout = (user: Record<string, unknown>) => {
  mockUser = user;
  render(
    <MemoryRouter>
      <Layout />
    </MemoryRouter>
  );
};

describe('Layout のメンバー管理', () => {
  it('TC-20: 招待で人を迎えられる組織の管理者には出す（科目管理の後）', () => {
    mountLayout({ id: 'a', role: 'admin', can_manage_members: true, can_view_members: true });
    const labels = screen.getAllByText(/管理$/).map((element) => element.textContent);
    expect(labels).toEqual(expect.arrayContaining(['科目管理', 'メンバー管理']));
    expect(labels.indexOf('メンバー管理')).toBe(labels.indexOf('科目管理') + 1);
    expect(screen.queryByText('メンバー一覧')).not.toBeInTheDocument();  // I737 TC-11 (b)
  });

  it('I636 TC-10: メンバー管理を使えない管理者（無効・共有の personal の組織）には出さない', () => {
    mountLayout({ id: 'b', role: 'admin', can_manage_members: false, can_view_members: false });
    expect(screen.queryByText('メンバー管理')).not.toBeInTheDocument();
    expect(screen.getAllByText('科目管理').length).toBeGreaterThan(0);
  });

  it('I734 TC-23・I737 TC-11 (a): 一覧を見るだけの管理者（公式の組織）には「メンバー一覧」で出す', () => {
    mountLayout({ id: 'op', role: 'admin', can_manage_members: false, can_view_members: true });
    expect(screen.getAllByText('メンバー一覧').length).toBeGreaterThan(0);
    expect(screen.queryByText('メンバー管理')).not.toBeInTheDocument();
  });

  it('TC-20: 一般の利用者には出さない', () => {
    mountLayout({ id: 'c', role: 'user', can_manage_members: false });
    expect(screen.queryByText('メンバー管理')).not.toBeInTheDocument();
  });
});
