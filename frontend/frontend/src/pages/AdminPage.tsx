import { useCallback, useEffect, useRef, useState } from "react";
import { Navigate } from "react-router";
import {
  applyRetention,
  getRetention,
  listAudit,
  listUsers,
  setUserDisabled,
  type Account,
  type AuditEvent,
  type Retention,
} from "../api/accounts";
import { useAuth } from "../context/useAuth";
import { useWorkspace } from "../context/useWorkspace";
import { PageHeading } from "../components/Ui";
import { Icon } from "../components/Icon";

export function AdminPage() {
  const { session } = useAuth();
  const { refresh } = useWorkspace();
  const [users, setUsers] = useState<Account[]>([]);
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [policy, setPolicy] = useState<Retention | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [offset, setOffset] = useState(0);
  const [pendingUser, setPendingUser] = useState<Account | null>(null);
  const [loading, setLoading] = useState(true);
  const confirmDialog = useRef<HTMLElement>(null);
  const load = useCallback(async () => {
    if (session.role !== "admin") return;
    setLoading(true);
    try {
      const [u, a, p] = await Promise.all([
        listUsers(),
        listAudit(offset),
        getRetention(),
      ]);
      setUsers(u);
      setEvents(a);
      setPolicy(p);
      setError("");
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Could not load administration.",
      );
    } finally {
      setLoading(false);
    }
  }, [session.role, offset]);
  useEffect(() => {
    void Promise.resolve().then(load);
  }, [load]);
  useEffect(() => {
    if (!pendingUser) return;
    const previous = document.activeElement as HTMLElement | null;
    const overflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    confirmDialog.current?.querySelector<HTMLButtonElement>("button")?.focus();
    return () => {
      document.body.style.overflow = overflow;
      if (previous?.isConnected) previous.focus();
    };
  }, [pendingUser]);
  async function toggleUser() {
    if (!pendingUser || busy) return;
    setBusy(true);
    setError("");
    try {
      await setUserDisabled(pendingUser.id, !pendingUser.disabled);
      setNotice(
        `${pendingUser.name} was ${pendingUser.disabled ? "enabled" : "disabled"}.`,
      );
      setPendingUser(null);
      await load();
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Could not update the account.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function cleanup() {
    setBusy(true);
    setError("");
    try {
      const result = await applyRetention();
      setNotice(
        `Retention applied. ${result.deleted} expired assessment(s) removed.`,
      );
      await Promise.all([load(), refresh()]);
    } catch (reason) {
      setError(
        reason instanceof Error ? reason.message : "Could not apply retention.",
      );
    } finally {
      setBusy(false);
    }
  }
  if (session.role !== "admin")
    return <Navigate to={session.role === "guest" ? "/login" : "/"} replace />;
  return (
    <>
      <PageHeading
        eyebrow="TEAM ADMINISTRATION"
        title="Workspace administration"
        description="Manage accounts, review activity and apply the report retention policy."
        action={
          <button
            className="button secondary"
            onClick={() => void load()}
            disabled={loading}
          >
            <Icon name="refresh" size={17} />
            Refresh
          </button>
        }
      />
      {notice && (
        <p className="account-notice" role="status">
          {notice}
        </p>
      )}
      {error && !pendingUser && (
        <p className="inline-error" role="alert">
          {error}
        </p>
      )}
      <section className="panel admin-section">
        <h2>Retention policy</h2>
        <p>
          Guest reports: {policy?.guest_hours ?? 24} hours. Registered and admin
          reports: {policy?.registered_days ?? 30} days. Audit events:{" "}
          {policy?.audit_days ?? 90} days.
        </p>
        <p className="muted">
          Expired reports become inaccessible at expiry. Stored files are
          cleaned up at startup and every{" "}
          {policy?.cleanup_interval_minutes ?? 10} minutes. Running jobs are
          retained until finished. This action only removes expired assessments.
        </p>
        <button
          className="button secondary"
          disabled={busy || loading}
          onClick={() => void cleanup()}
        >
          Apply retention now
        </button>
      </section>
      <section className="panel admin-section">
        <h2>User accounts</h2>
        <p>
          Disabling an account revokes its sessions immediately. Account roles
          are provisioned through the local administration command.
        </p>
        <div className="table-scroll">
          <table className="assessment-table admin-table">
            <thead>
              <tr>
                <th>USER</th>
                <th>ROLE</th>
                <th>STATUS</th>
                <th>ACTION</th>
              </tr>
            </thead>
            <tbody>
              {users.map((user) => (
                <tr key={user.id}>
                  <td>
                    <strong>{user.name}</strong>
                    <small>{user.email}</small>
                  </td>
                  <td>{user.role === "admin" ? "Admin" : "Registered"}</td>
                  <td>{user.disabled ? "Disabled" : "Active"}</td>
                  <td>
                    <button
                      className="text-link"
                      disabled={busy || user.id === session.user?.id}
                      onClick={() => setPendingUser(user)}
                    >
                      {user.disabled ? "Enable" : "Disable"}
                      {user.id === session.user?.id ? " (you)" : ""}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section className="panel admin-section">
        <h2>Audit trail</h2>
        <p>
          Account and assessment events. Passwords, session IDs and APK contents
          are never included.
        </p>
        <div className="table-scroll">
          <table className="assessment-table admin-table">
            <thead>
              <tr>
                <th>WHEN</th>
                <th>ACTION</th>
                <th>ACTOR</th>
                <th>TARGET</th>
              </tr>
            </thead>
            <tbody>
              {events.map((event) => (
                <tr key={event.id}>
                  <td>{new Date(event.created_at).toLocaleString()}</td>
                  <td>
                    {event.action}
                    <small>{event.detail}</small>
                  </td>
                  <td className="audit-id" title={event.actor}>
                    {users.find((user) => `user:${user.id}` === event.actor)
                      ?.email ??
                      (event.actor.startsWith("guest:")
                        ? "Guest browser"
                        : event.actor === "local-cli"
                          ? "Local administration"
                          : event.actor)}
                  </td>
                  <td className="audit-id" title={event.target}>
                    {users.find((user) => user.id === event.target)?.email ??
                      (event.target || "—")}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {!events.length && <p>No events on this page.</p>}
        <div className="admin-pagination">
          <button
            className="button secondary"
            disabled={offset === 0 || loading}
            onClick={() => setOffset((v) => Math.max(0, v - 100))}
          >
            Previous
          </button>
          <span>
            {events.length
              ? `Events ${offset + 1}–${offset + events.length}`
              : "No events"}
          </span>
          <button
            className="button secondary"
            disabled={events.length < 100 || loading}
            onClick={() => setOffset((v) => v + 100)}
          >
            Next
          </button>
        </div>
      </section>
      {pendingUser && (
        <div className="modal-backdrop">
          <section
            ref={confirmDialog}
            tabIndex={-1}
            className="panel account-confirm"
            role="alertdialog"
            aria-modal="true"
            aria-labelledby="account-confirm-title"
            onKeyDown={(event) => {
              if (event.key === "Escape" && !busy) {
                event.preventDefault();
                setPendingUser(null);
              }
              if (event.key !== "Tab") return;
              const buttons =
                confirmDialog.current?.querySelectorAll<HTMLButtonElement>(
                  "button:not(:disabled)",
                );
              if (!buttons?.length) {
                event.preventDefault();
                confirmDialog.current?.focus();
                return;
              }
              const first = buttons[0],
                last = buttons[buttons.length - 1];
              if (event.shiftKey && document.activeElement === first) {
                event.preventDefault();
                last.focus();
              } else if (!event.shiftKey && document.activeElement === last) {
                event.preventDefault();
                first.focus();
              }
            }}
          >
            <h2 id="account-confirm-title">
              {pendingUser.disabled ? "Enable" : "Disable"} {pendingUser.name}?
            </h2>
            <p>
              {pendingUser.disabled
                ? "They will be able to sign in again."
                : "They will be signed out of all devices and cannot sign in until re-enabled."}
            </p>
            {error && (
              <p className="inline-error" role="alert">
                {error}
              </p>
            )}
            <div className="row-actions">
              <button
                className="button secondary"
                disabled={busy}
                onClick={() => setPendingUser(null)}
              >
                Cancel
              </button>
              <button
                className="button primary"
                disabled={busy}
                onClick={() => void toggleUser()}
              >
                {busy ? "Updating…" : "Confirm"}
              </button>
            </div>
          </section>
        </div>
      )}
    </>
  );
}
