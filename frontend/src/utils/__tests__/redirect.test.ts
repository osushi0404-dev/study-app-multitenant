/**
 * I502: 期限切れの後の戻り先（同じサイトの中のパスだけを通す）
 * TC 詳細: docs/tests/open/I502_auto_test.md
 */
import { buildSessionExpiredLoginPath, safeNextPath } from '../redirect';

describe('safeNextPath（I502 TC-09）', () => {
  it.each([
    ['/quiz?subject=1', '/quiz?subject=1'],
    ['/settings#learning-subjects', '/settings#learning-subjects'],
  ])('I502 TC-09: 同じサイトのパス %s はそのまま通す', (value, expected) => {
    expect(safeNextPath(value)).toBe(expected);
  });

  it.each([
    [null],
    [undefined],
    [''],
    ['//evil.example'],
    ['https://evil.example'],
    ['/\\evil.example'],
    ['/\t/evil.example'],
    // `.` の区間を畳むと `//evil.example` になる形（敵対的レビューの指摘）
    ['/.//evil.example'],
    ['/./\\evil.example'],
    ['/a/..//evil.example'],
    // スキーム付きの値（join で組むのは、文字のまま書くと no-script-url の警告になるため）
    [['javascript', 'alert(1)'].join(':')],
    ['quiz'],
    ['/login?reason=session_expired'],
  ])('I502 TC-09: 使えない戻り先 %p は null', (value) => {
    expect(safeNextPath(value)).toBeNull();
  });
});

describe('buildSessionExpiredLoginPath（I502 TC-09）', () => {
  it('I502 TC-09: 戻り先を next に入れる', () => {
    expect(buildSessionExpiredLoginPath('/quiz?subject=1')).toBe(
      '/login?reason=session_expired&next=%2Fquiz%3Fsubject%3D1'
    );
  });

  it('I502 TC-09: 使えない戻り先は next を付けない', () => {
    expect(buildSessionExpiredLoginPath('//evil.example')).toBe('/login?reason=session_expired');
  });
});
