import type { JobSummary, Report } from "../api/types";

export function appName(name: string): string {
  if (name === "com.fyp.biotest") return "Biometric Demo";
  if (name === "com.fyp2608.biov") return "Bio-V";
  if (name === "com.fyp2608.bios") return "Bio-S";
  if (name.includes(".apk")) return name.replace(/\.apk$/i, "");
  return name.split(".").pop()?.replace(/[-_]/g, " ") || "Android application";
}
export function jobName(job: JobSummary) {
  if (job.job_id === "job_0002") return "Static-only Demo";
  if (job.job_id === "job_0003") return "Failed Upload Demo";
  return appName(job.app_name);
}
export function shortDate(value?: string) {
  return value
    ? new Date(value).toLocaleDateString("en-GB", {
        day: "numeric",
        month: "short",
        year: "numeric",
      })
    : "Awaiting results";
}
export function fileSize(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(2)} MB`;
}
export function recentJobs(
  jobs: JobSummary[],
  reports: Record<string, Report>,
) {
  // Keep active jobs first, then order completed assessments by the report date.
  const active = (job: JobSummary) =>
    ["PENDING", "RUNNING"].includes(job.status);
  return [...jobs].sort(
    (a, b) =>
      Number(active(b)) - Number(active(a)) ||
      Date.parse(reports[b.job_id]?.created_at ?? "1970-01-01") -
        Date.parse(reports[a.job_id]?.created_at ?? "1970-01-01"),
  );
}
export function elapsed(report?: Report) {
  if (!report) return "—";
  const seconds = report.stages.reduce(
    (total, s) =>
      total +
      (s.started_at && s.ended_at
        ? Math.max(0, Date.parse(s.ended_at) - Date.parse(s.started_at)) / 1000
        : 0),
    0,
  );
  return seconds >= 60
    ? `${Math.floor(seconds / 60)}m ${Math.round(seconds % 60)}s`
    : `${Math.round(seconds)}s`;
}
export function saveJson(report: Report) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(report, null, 2)], { type: "application/json" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = `${report.job_id}-report.json`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
