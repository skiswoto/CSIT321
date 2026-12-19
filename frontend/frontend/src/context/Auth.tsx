import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import {
  getSession,
  signIn,
  signOut,
  signUp,
  type Session,
} from "../api/accounts";
import { AuthContext } from "./useAuth";
import { setCsrfToken } from "../api/http";

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);
  const [error, setError] = useState("");
  const channel = useRef<BroadcastChannel | null>(null);
  const version = useRef(0);
  const changingAccount = useRef(false);
  const activeRefresh = useRef<Promise<void> | null>(null);
  const refreshSession = useCallback(() => {
    if (changingAccount.current) return Promise.resolve();
    const revision = ++version.current;
    const work = (async () => {
      try {
        const next = await getSession();
        if (revision === version.current) {
          setCsrfToken(next.csrf_token);
          setSession(next);
          setError("");
        }
      } catch (reason) {
        if (revision === version.current)
          setError(
            reason instanceof Error
              ? reason.message
              : "Could not load your session.",
          );
      }
    })();
    activeRefresh.current = work;
    return work;
  }, []);
  useEffect(() => {
    void Promise.resolve().then(refreshSession);
  }, [refreshSession]);
  useEffect(() => {
    const refresh = () => {
      void refreshSession();
    };
    window.addEventListener("touchstone:session-expired", refresh);
    window.addEventListener("focus", refresh);
    if (typeof BroadcastChannel !== "undefined") {
      channel.current = new BroadcastChannel("touchstone-account");
      channel.current.onmessage = refresh;
    }
    return () => {
      window.removeEventListener("touchstone:session-expired", refresh);
      window.removeEventListener("focus", refresh);
      channel.current?.close();
      channel.current = null;
    };
  }, [refreshSession]);
  function update(next: Session) {
    ++version.current;
    setCsrfToken(next.csrf_token);
    setSession(next);
    setError("");
    channel.current?.postMessage("changed");
  }
  async function changeAccount(action: () => Promise<Session>) {
    changingAccount.current = true;
    // Finish a focus refresh before rotating the cookie and CSRF token.
    await activeRefresh.current;
    try {
      update(await action());
    } finally {
      changingAccount.current = false;
    }
  }
  if (error)
    return (
      <main className="auth-connection">
        <h1>Connect to your workspace</h1>
        <p role="alert">{error}</p>
        <p>
          Start the backend on port 8000 and use{" "}
          <code>npm.cmd run dev:real</code> for accounts.
        </p>
        <button
          className="button primary"
          onClick={() => void refreshSession()}
        >
          Try again
        </button>
      </main>
    );
  if (!session)
    return (
      <main className="auth-connection" aria-busy="true">
        <h1>Opening Touchstone</h1>
        <p>Loading your workspace session…</p>
      </main>
    );
  return (
    <AuthContext.Provider
      value={{
        session,
        refreshSession,
        login: (email, password) =>
          changeAccount(() => signIn(email, password)),
        register: (name, email, password) =>
          changeAccount(() => signUp(name, email, password)),
        logout: () => changeAccount(signOut),
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
