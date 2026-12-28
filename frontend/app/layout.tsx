/**
 * @author      Leonardo Lima (KREV)
 * @github      https://github.com/leonardomalves
 *
 * @project     embarca-quadras
 * @file        app/layout.tsx
 * @description Root layout: pt-BR document language, metadata and global styles.
 *
 * Copyright (c) 2026 Leonardo Lima
 */

import type { Metadata } from 'next';
import type { ReactNode } from 'react';

import './globals.css';

export const metadata: Metadata = {
  title: 'Reserva de quadras',
  description: 'Reserve um horário de amanhã nas quadras.',
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="pt-BR">
      <body>{children}</body>
    </html>
  );
}
