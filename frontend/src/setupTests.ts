// jest-dom adds custom jest matchers for asserting on DOM nodes.
// allows you to do things like:
// expect(element).toHaveTextContent(/react/i)
// learn more: https://github.com/testing-library/jest-dom
import '@testing-library/jest-dom';
import { webcrypto } from 'crypto';
import { TextDecoder, TextEncoder } from 'util';

// jsdom 16（react-scripts 5 の Jest 環境）には Web Crypto が無いため Node の実装で補う
if (typeof globalThis.crypto?.randomUUID !== 'function') {
  Object.defineProperty(globalThis, 'crypto', { value: webcrypto, configurable: true });
}

// I683: React Router 7 は TextEncoder を使うが、jsdom 16 には無いため Node の実装で補う。
// Jest 27 のつなぎ。#551 で Vitest に移すときに見直す
if (typeof globalThis.TextEncoder === 'undefined') {
  Object.assign(globalThis, { TextDecoder, TextEncoder });
}
