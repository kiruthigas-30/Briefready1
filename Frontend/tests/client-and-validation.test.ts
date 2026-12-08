import assert from "node:assert/strict";
import test from "node:test";
import {
  HERO_FRAME_COUNT,
  HERO_FRAME_FILENAMES,
  HERO_FRAME_FILENAME_SET,
  HERO_FRAME_URLS,
} from "../lib/hero-frames.ts";
import {
  getDashboardPathForRole,
  isClientRole,
  isFreelancerRole,
  isUserRole,
  loginApiSchema,
  loginSchema,
  registerSchema,
  ROLE_OPTIONS,
} from "../lib/auth-validation.ts";
import {
  API_UNREACHABLE_MESSAGE,
  ApiRequestError,
  apiDownloadBlob,
  apiRequest,
  clearAccessToken,
  setAccessToken,
  setUnauthorizedHandler,
} from "../lib/api/client.ts";

test("hero-frames manifest exposes all 39 tracked _000 through _038 assets", () => {
  assert.equal(HERO_FRAME_COUNT, 39);
  assert.equal(HERO_FRAME_FILENAMES.length, 39);
  assert.equal(HERO_FRAME_FILENAME_SET.size, 39);
  assert.ok(HERO_FRAME_FILENAMES[0]?.endsWith("_000.jpg"));
  assert.ok(HERO_FRAME_FILENAMES[38]?.endsWith("_038.jpg"));
  assert.ok(HERO_FRAME_URLS[1]?.startsWith("/background/"));
  assert.ok(HERO_FRAME_URLS[1]?.endsWith("_001.jpg"));
});

test("auth-validation schemas validate role bounds, login, and registration rules", () => {
  assert.equal(isUserRole("Freelancer"), true);
  assert.equal(isUserRole("Client"), true);
  assert.equal(isUserRole("Project Manager"), false);
  assert.equal(isUserRole("SuperAdmin"), false);
  assert.equal(isFreelancerRole("Freelancer"), true);
  assert.equal(isFreelancerRole("Project Manager"), true);
  assert.equal(isClientRole("Client"), true);
  assert.equal(isClientRole("Client / Reviewer"), true);
  assert.equal(getDashboardPathForRole("Freelancer"), "/freelancer/dashboard");
  assert.equal(getDashboardPathForRole("Client"), "/client/dashboard");
  assert.equal(ROLE_OPTIONS.length, 2);

  assert.equal(loginSchema.safeParse({ email: "bad", password: "short", remember: false }).success, false);
  assert.equal(
    loginSchema.safeParse({ email: "user@studio.com", password: "StrongPassword123!", remember: true })
      .success,
    true,
  );
  assert.equal(
    loginApiSchema.safeParse({
      email: "user@studio.com",
      password: "StrongPassword123!",
      expectedRole: "Freelancer",
    }).success,
    true,
  );

  const mismatched = registerSchema.safeParse({
    fullName: "Ada Lovelace",
    workEmail: "ada@studio.com",
    password: "StrongPassword123!",
    confirmPassword: "DifferentPassword123!",
    workspaceName: "Ada Studio",
    role: "Freelancer",
    terms: true,
  });
  assert.equal(mismatched.success, false);

  const valid = registerSchema.safeParse({
    fullName: "Ada Lovelace",
    workEmail: "ada@studio.com",
    password: "StrongPassword123!",
    confirmPassword: "StrongPassword123!",
    workspaceName: "Ada Studio",
    role: "Client",
    terms: true,
  });
  assert.equal(valid.success, true);

  const legacyRejected = registerSchema.safeParse({
    fullName: "Ada Lovelace",
    workEmail: "ada@studio.com",
    password: "StrongPassword123!",
    confirmPassword: "StrongPassword123!",
    workspaceName: "Ada Studio",
    role: "Project Manager",
    terms: true,
  });
  assert.equal(legacyRejected.success, false);
});

test("api client maps array detail errors, timeout errors, blob errors, and single-flight refresh cleanly", async () => {
  const originalFetch = globalThis.fetch;

  try {
    // 1. Array FastAPI validation detail never renders [object Object]
    globalThis.fetch = (async () =>
      new Response(JSON.stringify({ detail: [{ msg: "Field value is invalid." }] }), {
        status: 422,
        headers: { "Content-Type": "application/json" },
      })) as typeof fetch;

    await assert.rejects(
      () => apiRequest("/projects"),
      (err: unknown) =>
        err instanceof ApiRequestError &&
        err.status === 422 &&
        err.message === "Field value is invalid.",
    );

    // 2. Network outage maps cleanly to API_UNREACHABLE_MESSAGE
    globalThis.fetch = (async () => {
      throw new TypeError("fetch failed");
    }) as typeof fetch;

    await assert.rejects(
      () => apiRequest("/projects"),
      (err: unknown) =>
        err instanceof ApiRequestError &&
        err.status === 0 &&
        err.message === API_UNREACHABLE_MESSAGE,
    );

    // 3. Timeout aborts return status 408 rather than unreachable
    globalThis.fetch = (async () => {
      throw new DOMException("Timed out", "TimeoutError");
    }) as typeof fetch;

    await assert.rejects(
      () => apiRequest("/projects", { timeoutMs: 50 }),
      (err: unknown) => err instanceof ApiRequestError && err.status === 408,
    );

    // 4. Blob download error preserves JSON server error message
    globalThis.fetch = (async () =>
      new Response(JSON.stringify({ detail: "Project brief has not been generated yet." }), {
        status: 404,
        headers: { "Content-Type": "application/json" },
      })) as typeof fetch;

    await assert.rejects(
      () => apiDownloadBlob("/projects/1/brief/export"),
      (err: unknown) =>
        err instanceof ApiRequestError &&
        err.status === 404 &&
        err.message === "Project brief has not been generated yet.",
    );

    // 5. Concurrent 401 responses collapse into ONE /auth/refresh request and retry both
    let refreshCalls = 0;
    let protectedCalls = 0;
    let unauthorizedTriggered = false;
    setAccessToken("expired-token");
    setUnauthorizedHandler(() => {
      unauthorizedTriggered = true;
    });

    globalThis.fetch = (async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/auth/refresh")) {
        refreshCalls += 1;
        await new Promise((r) => setTimeout(r, 20));
        return new Response(JSON.stringify({ access_token: "fresh-token" }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      protectedCalls += 1;
      if (protectedCalls <= 2) {
        return new Response(JSON.stringify({ detail: "Expired" }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        });
      }
      return new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }) as typeof fetch;

    const [r1, r2] = await Promise.all([
      apiRequest<{ ok: boolean }>("/projects"),
      apiRequest<{ ok: boolean }>("/analysis/1"),
    ]);
    assert.deepEqual(r1, { ok: true });
    assert.deepEqual(r2, { ok: true });
    assert.equal(refreshCalls, 1);
    assert.equal(protectedCalls, 4);
    assert.equal(unauthorizedTriggered, false);

    // 6. Server-side runtime uses Vercel service binding BACKEND_URL when present
    const prevBackendUrl = process.env.BACKEND_URL;
    process.env.BACKEND_URL = "https://backend.internal.vercel.app";
    let capturedUrl = "";
    globalThis.fetch = (async (input: RequestInfo | URL) => {
      capturedUrl = String(input);
      return new Response(JSON.stringify({ status: "ok" }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }) as typeof fetch;
    try {
      await apiRequest<{ status: string }>("/health");
      assert.equal(capturedUrl, "https://backend.internal.vercel.app/api/health");
    } finally {
      if (prevBackendUrl === undefined) {
        delete process.env.BACKEND_URL;
      } else {
        process.env.BACKEND_URL = prevBackendUrl;
      }
    }
  } finally {
    globalThis.fetch = originalFetch;
    setUnauthorizedHandler(null);
    clearAccessToken();
  }
});
