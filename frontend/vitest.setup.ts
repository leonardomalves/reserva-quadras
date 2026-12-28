/**
 * @author      Leonardo Lima (KREV)
 * @github      https://github.com/leonardomalves
 *
 * @project     embarca-quadras
 * @file        vitest.setup.ts
 * @description Test setup: jest-dom matchers and per-test cleanup of the DOM and sessionStorage.
 *
 * Copyright (c) 2026 Leonardo Lima
 */

import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterEach } from 'vitest';

afterEach(() => {
  if (typeof document === 'undefined') return;
  cleanup();
  window.sessionStorage.clear();
});
