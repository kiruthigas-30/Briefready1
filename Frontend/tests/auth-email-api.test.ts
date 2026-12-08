import assert from "node:assert/strict";
import test from "node:test";
import {
  resendVerificationEmail,
  resetPasswordWithToken,
  verifyEmailToken,
} from "../lib/api/auth.ts";
import {
  forgotPasswordSchema,
  resetPasswordSchema,
} from "../lib/auth-validation.ts";

test("auth email validation schemas validate forgot and reset password inputs", () => {
  assert.equal(forgotPasswordSchema.safeParse({ email: "not-an-email" }).success, false);
  assert.equal(forgotPasswordSchema.safeParse({ email: "freelancer@briefready.io" }).success, true);

  assert.equal(
    resetPasswordSchema.safeParse({ newPassword: "short", confirmPassword: "short" }).success,
    false,
  );
  assert.equal(
    resetPasswordSchema.safeParse({
      newPassword: "StrongPassword123!",
      confirmPassword: "MismatchPassword123!",
    }).success,
    false,
  );
  assert.equal(
    resetPasswordSchema.safeParse({
      newPassword: "StrongPassword123!",
      confirmPassword: "StrongPassword123!",
    }).success,
    true,
  );
});

test("auth email API helpers post to expected endpoints without leaking credentials", async () => {
  const originalFetch = globalThis.fetch;
  const calls: Array<{ url: string; method?: string; body?: string }> = [];

  globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
    calls.push({
      url: String(input),
      method: init?.method,
      body: typeof init?.body === "string" ? init.body : undefined,
    });
    return new Response(JSON.stringify({ ok: true, message: "OK" }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  }) as typeof fetch;

  try {
    await verifyEmailToken("sample-verification-token-123456");
    await resendVerificationEmail("user@example.com");
    await resetPasswordWithToken({
      token: "sample-reset-token-123456",
      newPassword: "StrongPassword123!",
      confirmPassword: "StrongPassword123!",
    });

    assert.equal(calls.length, 3);
    assert.ok(calls[0]?.url.endsWith("/auth/verify-email"));
    assert.equal(calls[0]?.method, "POST");
    assert.ok(calls[0]?.body?.includes("sample-verification-token-123456"));

    assert.ok(calls[1]?.url.endsWith("/auth/resend-verification"));
    assert.ok(calls[1]?.body?.includes("user@example.com"));

    assert.ok(calls[2]?.url.endsWith("/auth/reset-password"));
    assert.ok(calls[2]?.body?.includes("new_password"));
    assert.ok(!calls.some((c) => c.body?.includes("SMTP_")));
  } finally {
    globalThis.fetch = originalFetch;
  }
});
