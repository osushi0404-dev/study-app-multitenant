// DOM を確かめる matcher（toBeInTheDocument など）を Vitest の expect に足す。
// jsdom 31 は Web Crypto・TextEncoder を持つので、Jest 27（jsdom 16）のときの補いは要らない（I551）
import '@testing-library/jest-dom/vitest';
