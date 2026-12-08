import { NextRequest, NextResponse } from "next/server";
import { API_UNREACHABLE_MESSAGE } from "@/lib/api/client";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

function withApiSuffix(baseUrl: string): string {
  const trimmed = baseUrl.trim().replace(/\/$/, "");
  return trimmed.endsWith("/api") ? trimmed : `${trimmed}/api`;
}

function getProxyTargetBase(): string {
  const explicitTarget = process.env.API_PROXY_TARGET?.trim();
  if (explicitTarget) {
    // Avoid Windows IPv6 ::1 lookup mismatches when proxying server-side to loopback Uvicorn.
    return explicitTarget.replace(/\/$/, "").replace("://localhost:", "://127.0.0.1:");
  }

  // Vercel internal service binding injected at runtime on the frontend service.
  const serviceBindingUrl = process.env.BACKEND_URL?.trim();
  if (serviceBindingUrl) {
    return withApiSuffix(serviceBindingUrl);
  }

  const publicApiUrl = process.env.NEXT_PUBLIC_API_URL?.trim();
  if (publicApiUrl && /^https?:\/\//i.test(publicApiUrl)) {
    return publicApiUrl.replace(/\/$/, "").replace("://localhost:", "://127.0.0.1:");
  }

  return "http://127.0.0.1:8000/api";
}

const HOP_BY_HOP_REQUEST_HEADERS = new Set([
  "host",
  "connection",
  "content-length",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "te",
  "trailer",
  "transfer-encoding",
  "upgrade",
]);

const HOP_BY_HOP_RESPONSE_HEADERS = new Set([
  "connection",
  "content-encoding",
  "content-length",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "set-cookie",
  "te",
  "trailer",
  "transfer-encoding",
  "upgrade",
]);

async function proxyApiRequest(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> },
): Promise<NextResponse> {
  const { path } = await context.params;
  const subPath = Array.isArray(path) ? path.join("/") : "";
  const base = getProxyTargetBase();
  const targetUrl = `${base}/${subPath}${request.nextUrl.search}`;

  const forwardHeaders = new Headers();
  request.headers.forEach((value, key) => {
    if (!HOP_BY_HOP_REQUEST_HEADERS.has(key.toLowerCase())) {
      forwardHeaders.append(key, value);
    }
  });

  const method = request.method.toUpperCase();
  const body = method === "GET" || method === "HEAD" ? undefined : await request.arrayBuffer();

  try {
    const upstream = await fetch(targetUrl, {
      method,
      headers: forwardHeaders,
      body: body && body.byteLength > 0 ? body : undefined,
      redirect: "manual",
      cache: "no-store",
    });

    const responseHeaders = new Headers();
    upstream.headers.forEach((value, key) => {
      if (!HOP_BY_HOP_RESPONSE_HEADERS.has(key.toLowerCase())) {
        responseHeaders.append(key, value);
      }
    });

    const setCookies =
      typeof upstream.headers.getSetCookie === "function" ? upstream.headers.getSetCookie() : [];
    for (const cookie of setCookies) {
      responseHeaders.append("set-cookie", cookie);
    }

    if (upstream.status === 204 || upstream.status === 304) {
      return new NextResponse(null, {
        status: upstream.status,
        headers: responseHeaders,
      });
    }

    const responseBuffer = await upstream.arrayBuffer();
    return new NextResponse(responseBuffer, {
      status: upstream.status,
      headers: responseHeaders,
    });
  } catch {
    return NextResponse.json(
      {
        detail: API_UNREACHABLE_MESSAGE,
        error: API_UNREACHABLE_MESSAGE,
      },
      { status: 503 },
    );
  }
}

export const GET = proxyApiRequest;
export const POST = proxyApiRequest;
export const PUT = proxyApiRequest;
export const PATCH = proxyApiRequest;
export const DELETE = proxyApiRequest;
export const OPTIONS = proxyApiRequest;
export const HEAD = proxyApiRequest;
