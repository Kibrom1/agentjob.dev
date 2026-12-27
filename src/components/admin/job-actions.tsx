import { updateJobAction } from "@/app/admin/actions";
import { REJECTION_REASONS, type AdminAction, type AdminJobRow, type RejectionReason } from "@/lib/admin/jobs";

const LABELS: Record<AdminAction, string> = {
  reject: "Reject",
  restore: "Restore",
  extend: "+30d",
  feature: "Feature",
  unfeature: "Unfeature",
};

const REASON_LABELS: Record<RejectionReason, string> = {
  not_relevant: "Not relevant",
  spam: "Spam",
  company_request: "Company request",
  payment_or_dispute: "Payment or dispute",
  other: "Other",
};

/** Required, with no reason chosen in advance, so a reason is always a decision. */
function RejectionReasonSelect({ job }: { job: Pick<AdminJobRow, "id" | "title"> }) {
  const id = `reject-reason-${job.id}`;
  return (
    <>
      <label htmlFor={id} className="sr-only">
        Reason for rejecting {job.title}
      </label>
      <select
        id={id}
        name="reason"
        required
        defaultValue=""
        data-testid="reject-reason"
        className="rounded-md border border-zinc-200 bg-transparent px-1 py-1 text-xs dark:border-zinc-700 dark:bg-zinc-900"
      >
        <option value="" disabled>
          Reason…
        </option>
        {REJECTION_REASONS.map((reason) => (
          <option key={reason} value={reason}>
            {REASON_LABELS[reason]}
          </option>
        ))}
      </select>
    </>
  );
}

export function availableActions(job: Pick<AdminJobRow, "status" | "is_featured">): AdminAction[] {
  switch (job.status) {
    case "active":
      return [job.is_featured ? "unfeature" : "feature", "extend", "reject"];
    case "expired":
    case "rejected":
      return ["restore"];
    case "draft":
    case "pending_payment":
    case "payment_expired":
      return ["reject"];
  }
}

export function JobActions({ job, returnTo }: { job: AdminJobRow; returnTo: string }) {
  return (
    <div className="flex flex-wrap justify-end gap-1">
      {availableActions(job).map((action) => (
        <form key={action} action={updateJobAction} className={action === "reject" ? "flex gap-1" : undefined}>
          <input type="hidden" name="jobId" value={job.id} />
          <input type="hidden" name="action" value={action} />
          <input type="hidden" name="returnTo" value={returnTo} />
          {action === "reject" ? <RejectionReasonSelect job={job} /> : null}
          <button
            type="submit"
            data-testid={action === "reject" ? "reject-submit" : undefined}
            className={`rounded-md border px-2 py-1 text-xs font-medium transition-colors ${
              action === "reject"
                ? "border-red-200 text-red-700 hover:bg-red-50 dark:border-red-900 dark:text-red-400 dark:hover:bg-red-950"
                : "border-zinc-200 hover:border-zinc-400 dark:border-zinc-700"
            }`}
          >
            {LABELS[action]}
          </button>
        </form>
      ))}
    </div>
  );
}
