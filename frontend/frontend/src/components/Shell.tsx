import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router";
import { isDemo } from "../api";
import { useWorkspace } from "../context/useWorkspace";
import { jobName } from "../lib/format";
import { BrandMark, Icon, type IconName } from "./Icon";
import { JobBadge } from "./Ui";
import { ThemeToggle } from "./ThemeToggle";
import { useAuth } from "../context/useAuth";

const navigation: { to: string; label: string; icon: IconName }[] = [
  { to: "/", label: "Overview", icon: "grid" },
  { to: "/new", label: "New assessment", icon: "upload" },
  { to: "/assessments", label: "Assessments", icon: "layers" },
  { to: "/findings", label: "Findings", icon: "shield" },
  { to: "/reports", label: "Reports", icon: "file" },
];

export function Shell({ children }: { children: ReactNode }) {
  const { session, logout } = useAuth();
  const [signingOut, setSigningOut] = useState(false);
  const [accountError, setAccountError] = useState("");
  const [mobilePath, setMobilePath] = useState<string | null>(null);
  const [search, setSearch] = useState(false);
  const [query, setQuery] = useState("");
  const { pathname } = useLocation();
  const mobile = mobilePath === pathname;
  const navigate = useNavigate();
  const { jobs } = useWorkspace();
  const searchTrigger = useRef<HTMLButtonElement>(null);
  const searchDialog = useRef<HTMLDivElement>(null);
  const current =
    navigation.find((n) => n.to === pathname)?.label ??
    (pathname.startsWith("/jobs/")
      ? "Assessment report"
      : pathname === "/admin"
        ? "Administration"
        : pathname === "/login"
          ? "Sign in"
          : pathname === "/register"
            ? "Create account"
            : "Workspace guide");
  async function logOut() {
    setSigningOut(true);
    setAccountError("");
    try {
      await logout();
      navigate("/login", { replace: true });
    } catch (reason) {
      setAccountError(
        reason instanceof Error ? reason.message : "Could not log out.",
      );
    } finally {
      setSigningOut(false);
    }
  }
  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [pathname]);
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setSearch((value) => !value);
      }
      if (e.key === "Escape") {
        setSearch(false);
        setMobilePath(null);
        searchTrigger.current?.focus();
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, []);
  useEffect(() => {
    if (!search) return;
    const old = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = old;
    };
  }, [search]);
  function closeSearch() {
    setSearch(false);
    setQuery("");
    searchTrigger.current?.focus();
  }
  const results = jobs.filter((j) =>
    `${jobName(j)} ${j.app_name} ${j.job_id}`
      .toLowerCase()
      .includes(query.toLowerCase()),
  );
  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>
      {mobile && (
        <button
          className="sidebar-backdrop"
          aria-label="Close navigation"
          onClick={() => setMobilePath(null)}
        />
      )}
      <aside className={`sidebar ${mobile ? "is-open" : ""}`}>
        <Link className="brand" to="/" aria-label="Touchstone overview">
          <BrandMark />
          <span>
            touchstone<span className="brand-subtitle">BIOMETRIC SECURITY</span>
          </span>
        </Link>
        <div className="workspace-label">
          <span className="workspace-glyph">
            <Icon name="layers" size={17} />
          </span>
          <span>
            Research workspace<small>CSIT321 · Group 08</small>
          </span>
          <span className="tiny-label">FYP</span>
        </div>
        <p className="nav-label">WORKSPACE</p>
        <nav aria-label="Main navigation">
          {navigation.map((item) => (
            <NavLink
              key={item.to}
              end={item.to === "/"}
              to={item.to}
              onClick={() => setMobilePath(null)}
              className={({ isActive }) =>
                `nav-item ${isActive || (item.to === "/assessments" && pathname.startsWith("/jobs/")) ? "active" : ""}`
              }
            >
              <Icon name={item.icon} />
              <span>{item.label}</span>
              {item.to === "/assessments" && jobs.length > 0 && (
                <span className="nav-count">{jobs.length}</span>
              )}
            </NavLink>
          ))}
          {session.permissions.admin && (
            <NavLink
              to="/admin"
              onClick={() => setMobilePath(null)}
              className={({ isActive }) =>
                `nav-item ${isActive ? "active" : ""}`
              }
            >
              <Icon name="lock" />
              <span>Administration</span>
            </NavLink>
          )}
        </nav>
        <div className="sidebar-bottom">
          <div className="sidebar-note">
            <span className="note-symbol">
              <Icon name="fingerprint" size={25} />
            </span>
            <strong>A closer look at biometrics.</strong>
            <p>Turn authentication evidence into clear, actionable findings.</p>
            <Link to="/guide">Explore the workflow</Link>
          </div>
          <NavLink
            to="/guide"
            className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}
          >
            <Icon name="book" />
            <span>Workspace guide</span>
          </NavLink>
          <div className="sidebar-foot">
            <span className="version-mark">T</span>
            <span>
              Touchstone<small>Research prototype · v0.2</small>
            </span>
          </div>
        </div>
      </aside>
      <div className="main-frame">
        <header className="topbar no-print">
          <div className="breadcrumb">
            <button
              className="icon-button mobile-toggle"
              aria-label="Open navigation"
              aria-expanded={mobile}
              onClick={() => setMobilePath(mobile ? null : pathname)}
            >
              <Icon name="menu" />
            </button>
            <span>Workspace</span>
            <span className="breadcrumb-divider">/</span>
            <strong>{current}</strong>
          </div>
          <div className="topbar-actions">
            <button
              className="global-search"
              ref={searchTrigger}
              aria-label="Search assessments"
              onClick={() => setSearch(true)}
            >
              <Icon name="search" size={17} />
              <span>Search assessments</span>
              <kbd>Ctrl K</kbd>
            </button>
            <ThemeToggle />
            <Link
              className={`mode-pill ${isDemo ? "demo-mode" : ""}`}
              to="/guide"
            >
              <span className="mode-dot" />
              {isDemo ? "Demo mode" : "Live API"}
            </Link>
            <span className="topbar-divider" />
            <span className={`account-role role-${session.role}`}>
              {session.role === "guest"
                ? "Free guest"
                : session.role === "admin"
                  ? "Admin"
                  : "Registered"}
            </span>
            {session.user ? (
              <div className="signed-in-actions">
                <span className="avatar" title={session.user.email}>
                  {session.user.name
                    .split(/\s+/)
                    .map((v) => v[0])
                    .slice(0, 2)
                    .join("")
                    .toUpperCase()}
                </span>
                <span className="account-name">{session.user.name}</span>
                {session.role === "admin" && (
                  <Link className="text-link" to="/admin">
                    Admin
                  </Link>
                )}
                <button
                  className="text-link"
                  disabled={signingOut}
                  onClick={() => void logOut()}
                >
                  {signingOut ? "Logging out…" : "Log out"}
                </button>
              </div>
            ) : (
              <div className="signed-in-actions">
                <Link className="text-link" to="/login">
                  Sign in
                </Link>
                <Link
                  className="button primary account-header-register"
                  to="/register"
                >
                  Create account
                </Link>
              </div>
            )}
          </div>
        </header>
        <main id="main-content" tabIndex={-1}>
          {accountError && (
            <p className="inline-error" role="alert">
              {accountError}
            </p>
          )}
          {children}
        </main>
        <footer className="workspace-footer no-print">
          <span>Touchstone · Biometric Authentication Security Assessment</span>
          <Link to="/guide">Understand your results</Link>
        </footer>
      </div>
      {search && (
        <div
          className="modal-backdrop"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) closeSearch();
          }}
        >
          <div
            ref={searchDialog}
            className="search-dialog"
            role="dialog"
            aria-modal="true"
            aria-labelledby="search-title"
            onKeyDown={(e) => {
              if (e.key !== "Tab") return;
              const elements =
                searchDialog.current?.querySelectorAll<HTMLElement>(
                  "button, input, a",
                );
              if (!elements?.length) return;
              const first = elements[0],
                last = elements[elements.length - 1];
              if (e.shiftKey && document.activeElement === first) {
                e.preventDefault();
                last.focus();
              } else if (!e.shiftKey && document.activeElement === last) {
                e.preventDefault();
                first.focus();
              }
            }}
          >
            <h2 className="sr-only" id="search-title">
              Search assessments
            </h2>
            <div className="search-dialog-input">
              <Icon name="search" />
              <input
                autoFocus
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search by application or assessment ID"
                aria-label="Search assessments"
              />
              <button
                className="icon-button"
                aria-label="Close search"
                onClick={closeSearch}
              >
                <Icon name="close" />
              </button>
            </div>
            <p className="search-section-label">ASSESSMENTS</p>
            <div className="search-results">
              {results.map((j) => (
                <button
                  key={j.job_id}
                  onClick={() => {
                    closeSearch();
                    navigate(`/jobs/${j.job_id}`);
                  }}
                >
                  <span className="app-tile small">
                    <Icon name="android" size={19} />
                  </span>
                  <span>
                    <strong>{jobName(j)}</strong>
                    <small>{j.job_id}</small>
                  </span>
                  <JobBadge status={j.status} />
                </button>
              ))}
              {results.length === 0 && (
                <p className="search-empty">
                  No assessments match this search.
                </p>
              )}
            </div>
            <div className="search-footer">
              Search the current workspace <kbd>Esc to close</kbd>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
