import { createContext, useContext } from "react";
import type { JobSummary, Report } from "../api/types";

export interface WorkspaceValue {
  jobs: JobSummary[];
  reports: Record<string, Report>;
  loading: boolean;
  error: string;
  refresh: () => Promise<void>;
  deleteAssessment: (jobId: string) => Promise<void>;
  restoreAssessment: (jobId: string) => Promise<void>;
  selectedApk: File | null;
  selectApk: (file: File | null) => void;
}
export const WorkspaceContext = createContext<WorkspaceValue | null>(null);

export function useWorkspace() {
  const context = useContext(WorkspaceContext);
  if (!context) throw new Error("WorkspaceProvider is required.");
  return context;
}
