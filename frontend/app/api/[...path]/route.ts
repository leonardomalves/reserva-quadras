/**
 * @author      Leonardo Lima (KREV)
 * @github      https://github.com/leonardomalves
 *
 * @project     embarca-quadras
 * @file        app/api/[...path]/route.ts
 * @description Proxy from /api/* to the internal API without the /api prefix. Keeps method, body, status, Authorization, Cookie and Set-Cookie.
 *
 * Copyright (c) 2026 Leonardo Lima
 */

import type { NextRequest } from 'next/server';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

type RouteContext = { params: Promise<{ path: string[] }> };

/** Request headers forwarded to the API. Hop-by-hop headers are never copied. */
const FORWARDED_REQUEST_HEADERS = ['authorization', 'cookie', 'content-type', 'accept'] as const;

const DEFAULT_API_URL = 'http://127.0.0.1:8000';

function apiBaseUrl(): string {
  return process.env.API_INTERNAL_URL ?? DEFAULT_API_URL;
}

async function proxy(request: NextRequest, context: RouteContext): Promise<Response> {
  const { path } = await context.params;
  const target = new URL(`/${path.map(encodeURIComponent).join('/')}${request.nextUrl.search}`, apiBaseUrl());

  const headers = new Headers();
  for (const name of FORWARDED_REQUEST_HEADERS) {
    const value = request.headers.get(name);
    if (value !== null) headers.set(name, value);
  }

  const hasBody = request.method !== 'GET' && request.method !== 'HEAD';

  let upstream: Response;
  try {
    upstream = await fetch(target, {
      method: request.method,
      headers,
      body: hasBody ? await request.arrayBuffer() : undefined,
      redirect: 'manual',
      cache: 'no-store',
    });
  } catch {
    return Response.json(
      { error: { code: 'upstream_unavailable', message: 'O servidor da reserva está indisponível.', details: {} } },
      { status: 502, headers: { 'Cache-Control': 'no-store' } },
    );
  }

  const responseHeaders = new Headers({ 'Cache-Control': 'no-store' });
  const contentType = upstream.headers.get('content-type');
  if (contentType !== null) responseHeaders.set('Content-Type', contentType);
  for (const cookie of upstream.headers.getSetCookie()) {
    responseHeaders.append('Set-Cookie', cookie);
  }

  return new Response(upstream.body, { status: upstream.status, headers: responseHeaders });
}

export function GET(request: NextRequest, context: RouteContext): Promise<Response> {
  return proxy(request, context);
}

export function POST(request: NextRequest, context: RouteContext): Promise<Response> {
  return proxy(request, context);
}

export function PATCH(request: NextRequest, context: RouteContext): Promise<Response> {
  return proxy(request, context);
}

export function PUT(request: NextRequest, context: RouteContext): Promise<Response> {
  return proxy(request, context);
}

export function DELETE(request: NextRequest, context: RouteContext): Promise<Response> {
  return proxy(request, context);
}
