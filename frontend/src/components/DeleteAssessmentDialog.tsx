import { useEffect, useRef, useState, type FormEvent } from "react";
import { isDemo } from "../api";
import type { JobSummary } from "../api/types";
import { jobName } from "../lib/format";
import { Icon } from "./Icon";

export function DeleteAssessmentDialog({
  job,
  onDelete,
  onClose,
}: {
  job: JobSummary;
  onDelete: (job: JobSummary) => Promise<void>;
  onClose: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    return () => element?.close();
  }, []);
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      await onDelete(job);
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "The assessment could not be deleted. Try again.",
      );
      setBusy(false);
    }
  }
  return (
    <dialog
      ref={dialog}
      className="delete-dialog"
      aria-labelledby="delete-title"
      aria-describedby="delete-description"
      onCancel={(event) => {
        event.preventDefault();
        if (!busy) onClose();
      }}
      onClick={(event) => {
        if (event.target === event.currentTarget && !busy) onClose();
      }}
    >
      <form onSubmit={(event) => void submit(event)}>
        <span className="delete-dialog-icon">
          <Icon name="trash" size={25} />
        </span>
        <h2 id="delete-title">Delete this assessment?</h2>
        <p id="delete-description">
          Remove <strong>{jobName(job)}</strong>, its report and its findings
          from this workspace.
        </p>
        <p className="delete-job-id">{job.job_id}</p>
        <p className="delete-dialog-note">
          {isDemo
            ? "You can undo this deletion from the notice on this page. The original APK on your computer is unaffected."
            : "This requests deletion from the assessment service. This interface cannot undo a service deletion."}
        </p>
        {error && (
          <p className="inline-error" role="alert">
            {error}
          </p>
        )}
        <div className="delete-dialog-actions">
          <button
            type="button"
            className="button secondary"
            autoFocus
            disabled={busy}
            onClick={onClose}
          >
            Cancel
          </button>
          <button type="submit" className="button danger" disabled={busy}>
            {busy ? (
              <>
                <span className="spinner small" />
                Deleting…
              </>
            ) : (
              "Delete assessment"
            )}
          </button>
        </div>
      </form>
    </dialog>
  );
}
