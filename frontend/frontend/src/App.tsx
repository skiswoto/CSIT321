import { BrowserRouter, Link, Route, Routes } from "react-router";
import { WorkspaceProvider } from "./context/Workspace";
import { Shell } from "./components/Shell";
import { DashboardPage } from "./pages/DashboardPage";
import { UploadPage } from "./pages/UploadPage";
import { JobPage } from "./pages/JobPage";
import { AssessmentsPage } from "./pages/AssessmentsPage";
import { FindingsPage } from "./pages/FindingsPage";
import { ReportsPage } from "./pages/ReportsPage";
import { GuidePage } from "./pages/GuidePage";
import { AuthProvider } from "./context/Auth";
import { useAuth } from "./context/useAuth";
import { AuthPage } from "./pages/AuthPage";
import { AdminPage } from "./pages/AdminPage";

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ApplicationWorkspace />
      </AuthProvider>
    </BrowserRouter>
  );
}

function ApplicationWorkspace() {
  const { session } = useAuth();
  return (
    <WorkspaceProvider key={session.workspace_key}>
      <Shell>
        <Routes>
          <Route path="/login" element={<AuthPage key="login" />} />
          <Route
            path="/register"
            element={<AuthPage key="register" registration />}
          />
          <Route path="/admin" element={<AdminPage />} />
          <Route path="/" element={<DashboardPage />} />
          <Route path="/new" element={<UploadPage />} />
          <Route path="/assessments" element={<AssessmentsPage />} />
          <Route path="/findings" element={<FindingsPage />} />
          <Route path="/reports" element={<ReportsPage />} />
          <Route path="/guide" element={<GuidePage />} />
          <Route path="/jobs/:jobId" element={<JobPage />} />
          <Route
            path="*"
            element={
              <div className="empty-state">
                <h1>Page not found</h1>
                <p>This page is not in the workspace.</p>
                <Link className="button primary" to="/">
                  Return to overview
                </Link>
              </div>
            }
          />
        </Routes>
      </Shell>
    </WorkspaceProvider>
  );
}
