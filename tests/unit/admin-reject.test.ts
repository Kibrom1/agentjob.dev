import { beforeEach, describe, expect, it, vi } from "vitest";

const assertAdmin = vi.fn();
const rpc = vi.fn();
const redirect = vi.fn();

vi.mock("server-only", () => ({}));
vi.mock("next/cache", () => ({ revalidatePath: vi.fn() }));
vi.mock("next/navigation", () => ({ redirect: (...args: unknown[]) => redirect(...args) }));
vi.mock("@/lib/admin/guard", () => ({
  AdminAuthError: class extends Error {},
  assertAdmin: () => assertAdmin(),
}));
vi.mock("@/lib/supabase/admin", () => ({
  getAdminDbClient: () => ({ rpc: (...args: unknown[]) => rpc(...args) }),
}));

import { updateJobAction } from "@/app/admin/actions";

const JOB_ID = "3f2c1f5e-6c1b-4b7e-9a55-0d1f2a3b4c5d";
const submit = (fields: Record<string, string>) => {
  const data = new FormData();
  for (const [key, value] of Object.entries({ jobId: JOB_ID, returnTo: "/admin?status=active", ...fields })) data.set(key, value);
  return updateJobAction(data);
};

beforeEach(() => {
  vi.clearAllMocks();
  assertAdmin.mockResolvedValue(undefined);
  rpc.mockResolvedValue({ data: { slug: "agent-engineer" }, error: null });
});

describe("rejecting a job", () => {
  it("passes the chosen reason to the database", async () => {
    await submit({ action: "reject", reason: "not_relevant" });
    expect(rpc).toHaveBeenCalledWith(
      "admin_update_job",
      expect.objectContaining({ p_job_id: JOB_ID, p_action: "reject", p_reason: "not_relevant" }),
    );
    expect(redirect).toHaveBeenCalledWith("/admin?status=active");
  });

  it.each([
    ["missing", {}],
    ["empty", { reason: "" }],
    ["unknown", { reason: "boring" }],
  ])("never reaches the database when the reason is %s", async (_case, reason) => {
    await expect(submit({ action: "reject", ...reason })).rejects.toThrow("Invalid admin action request");
    expect(rpc).not.toHaveBeenCalled();
  });

  it("checks the admin session first", async () => {
    assertAdmin.mockRejectedValue(new Error("no session"));
    await expect(submit({ action: "reject", reason: "spam" })).rejects.toThrow("no session");
    expect(rpc).not.toHaveBeenCalled();
  });
});

it("restores a job without a reason", async () => {
  await submit({ action: "restore" });
  expect(rpc).toHaveBeenCalledWith("admin_update_job", expect.objectContaining({ p_action: "restore", p_reason: undefined }));
});
