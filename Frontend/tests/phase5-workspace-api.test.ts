import assert from "node:assert/strict";
import test from "node:test";
import { clearAccessToken, setAccessToken } from "../lib/api/client.ts";
import {
  acceptOrgInvitation,
  addProjectMember,
  createOrganization,
  inviteToOrganization,
  listOrganizations,
  removeProjectMember,
} from "../lib/api/organizations.ts";
import {
  approveProjectBrief,
  archiveProject,
  compareBriefVersions,
  exportProjectBrief,
  getProjectActivity,
  getWorkspaceDashboard,
  listProjects,
  listRequirements,
  previewAnalysis,
  regenerateBriefSection,
  reopenClarification,
  resolveAmbiguity,
  resolveConflict,
  restoreBriefVersion,
  unarchiveProject,
  updateProject,
} from "../lib/api/workspace.ts";

test("phase 5 workspace and organization API helpers issue expected routes, methods, and formats", async () => {
  const originalFetch = globalThis.fetch;
  const calls: Array<{ url: string; method: string; body?: string }> = [];

  setAccessToken("unit-test-token");

  globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input.toString();
    const method = init?.method ?? "GET";
    const body = typeof init?.body === "string" ? init.body : undefined;
    calls.push({ url, method, body });

    if (url.includes("/brief/export")) {
      return new Response(new Blob(["mock-brief-export"], { type: "application/pdf" }), {
        status: 200,
      });
    }
    return new Response(JSON.stringify({ ok: true, diffs: [], recent_activity: [] }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  }) as typeof fetch;

  try {
    await listProjects({ q: "portal", status: "analysed", sort_by: "project_name", include_archived: true });
    await updateProject(7, { project_name: "Portal v2" });
    await archiveProject(7);
    await unarchiveProject(7);
    await previewAnalysis(7, { content: "Users must log in with MFA." });
    await listRequirements(7, { q: "MFA", priority: "high", category: "Security" });
    await reopenClarification(11);
    await resolveAmbiguity(12, "Defined 2s SLA");
    await resolveConflict(13, "Chose SSO only");
    await regenerateBriefSection(7, "executive_summary");
    await approveProjectBrief(7);
    await compareBriefVersions(7, 1, 2);
    await restoreBriefVersion(7, 1);
    await exportProjectBrief(7, "pdf");
    await exportProjectBrief(7, "docx");
    await exportProjectBrief(7, "markdown");
    await getWorkspaceDashboard();
    await getProjectActivity(7, 15);
    await listOrganizations();
    await createOrganization("Acme Labs");
    await inviteToOrganization(3, { email: "dev@acme.com", role: "Development Team" });
    await acceptOrgInvitation("a".repeat(24));
    await addProjectMember(7, { email: "dev@acme.com", role: "Development Team" });
    await removeProjectMember(7, 4);

    assert.ok(
      calls[0].url.includes("/projects?") &&
        calls[0].url.includes("q=portal") &&
        calls[0].url.includes("status=analysed") &&
        calls[0].url.includes("sort_by=project_name") &&
        calls[0].url.includes("include_archived=true"),
    );
    assert.equal(calls[1].method, "PUT");
    assert.ok(calls[2].url.endsWith("/projects/7/archive"));
    assert.ok(calls[3].url.endsWith("/projects/7/unarchive"));
    assert.ok(calls[4].url.endsWith("/analysis/7/preview"));
    assert.ok(
      calls[5].url.includes("/projects/7/requirements?") &&
        calls[5].url.includes("q=MFA") &&
        calls[5].url.includes("category=Security") &&
        calls[5].url.includes("priority=high"),
    );
    assert.ok(calls[6].url.endsWith("/clarifications/11/reopen"));
    assert.ok(calls[7].url.endsWith("/ambiguities/12/resolve"));
    assert.ok(calls[8].url.endsWith("/conflicts/13/resolve"));
    assert.ok(calls[9].url.endsWith("/projects/7/brief/regenerate-section"));
    assert.ok(calls[10].url.endsWith("/projects/7/brief/approve"));
    assert.ok(calls[11].url.endsWith("/projects/7/brief/versions/compare?from_version=1&to_version=2"));
    assert.ok(calls[12].url.endsWith("/projects/7/brief/versions/1/restore"));
    assert.ok(calls[13].url.endsWith("/projects/7/brief/export?format=pdf"));
    assert.ok(calls[14].url.endsWith("/projects/7/brief/export?format=docx"));
    assert.ok(calls[15].url.endsWith("/projects/7/brief/export?format=markdown"));
    assert.ok(calls[16].url.endsWith("/workspace/dashboard"));
    assert.ok(calls[17].url.endsWith("/projects/7/activity?limit=15"));
    assert.ok(calls[18].url.endsWith("/organizations"));
    assert.equal(calls[19].method, "POST");
    assert.ok(calls[20].url.endsWith("/organizations/3/invitations"));
    assert.ok(calls[21].url.endsWith("/organizations/invitations/accept"));
    assert.ok(calls[22].url.endsWith("/projects/7/members"));
    assert.equal(calls[23].method, "DELETE");
  } finally {
    globalThis.fetch = originalFetch;
    clearAccessToken();
  }
});
