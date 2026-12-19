import type { ReactNode } from "react";
import type { JobStatus } from "../api/types";
import { Icon, type IconName } from "./Icon";

const statusLabels: Record<JobStatus, string> = {
  SUCCESS: "Completed",
  PARTIAL: "Partial",
  FAILED: "Failed",
  RUNNING: "Running",
  PENDING: "Queued",
  SKIPPED: "Skipped",
};
export function JobBadge({ status }: { status: JobStatus }) {
  return (
    <span className={`job-badge job-${status.toLowerCase()}`}>
      <Icon
        name={
          status === "SUCCESS"
            ? "check"
            : status === "FAILED"
              ? "close"
              : status === "PARTIAL"
                ? "warning"
                : "clock"
        }
        size={13}
      />
      {statusLabels[status]}
    </span>
  );
}
export function PageHeading({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow?: string;
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="page-heading">
      <div>
        {eyebrow && <p className="eyebrow">{eyebrow}</p>}
        <h1>{title}</h1>
        <p className="page-description">{description}</p>
      </div>
      {action}
    </div>
  );
}
export function EmptyState({
  icon = "layers",
  title,
  description,
  children,
}: {
  icon?: IconName;
  title: string;
  description: string;
  children?: ReactNode;
}) {
  return (
    <div className="empty-state">
      <span className="empty-icon">
        <Icon name={icon} size={26} />
      </span>
      <h3>{title}</h3>
      <p>{description}</p>
      {children}
    </div>
  );
}
export function LoadingState() {
  return (
    <div className="loading-state" role="status">
      <span className="spinner" />
      Loading your workspace…
    </div>
  );
}
