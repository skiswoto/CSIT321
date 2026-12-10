import { request } from "./http";
import type { RuntimeOptions, RuntimeReadiness } from "./types";

export const defaultRuntimeOptions: RuntimeOptions = {
  enabled: true,
  trials_per_condition: 10,
  warmup_trials: 2,
  sessions: 1,
  include_error: false,
  prompt_activity: "",
  prompt_button: "",
  decision_class: "",
  decision_method: "",
};
export const getRuntimeStatus = () =>
  request<RuntimeReadiness>("/api/runtime/status");
export const stopRuntime = (id: string) =>
  request<{ message: string }>(
    `/api/jobs/${encodeURIComponent(id)}/runtime/stop`,
    { method: "POST" },
  );
