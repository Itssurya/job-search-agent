import { useState } from "react";
import { clearToken, getToken, setToken } from "./api";
import { Jobs } from "./Jobs";
import { Settings } from "./Settings";

type Tab = "jobs" | "settings";

function HeaderIcon() {
  return (
    <div className="page-icon" aria-hidden>
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <rect x="2" y="7" width="20" height="14" rx="2" ry="2" />
        <path d="M16 7V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v2" />
        <path d="M12 12v.01" />
      </svg>
    </div>
  );
}

export function App() {
  const [tab, setTab] = useState<Tab>("jobs");
  const [tokenInput, setTokenInput] = useState(getToken());
  const [hasAuth, setHasAuth] = useState(() => Boolean(getToken().trim()));

  function login() {
    setToken(tokenInput);
    setHasAuth(Boolean(getToken().trim()));
  }

  function logout() {
    clearToken();
    setTokenInput("");
    setHasAuth(false);
  }

  if (!hasAuth) {
    return (
      <div className="shell">
        <header className="page-header">
          <HeaderIcon />
          <div className="page-titles">
            <h1 className="page-title">Job Search Agent</h1>
            <p className="page-subtitle">Sign in with your API secret to manage schedules, browse saved jobs, and run apply actions.</p>
          </div>
        </header>

        <div className="panel">
          <div className="panel-body">
            <div className="field">
              <label className="field-label" htmlFor="api-secret">
                API secret
              </label>
              <p className="field-hint" style={{ marginTop: 0 }}>
                Same value as <code>API_SECRET</code> on Render. Stored only in this browser&apos;s{" "}
                <code>sessionStorage</code>.
              </p>
              <input
                id="api-secret"
                className="input"
                type="password"
                autoComplete="off"
                placeholder="Paste your API_SECRET"
                value={tokenInput}
                onChange={(e) => setTokenInput(e.target.value)}
              />
            </div>

            <div className="field">
              <label className="field-label">API base URL</label>
              <p className="field-hint" style={{ marginTop: 0 }}>
                Set <code>VITE_API_URL</code> when building for production (Vercel). Current build default:
              </p>
              <div className="preview-card-inner" style={{ marginTop: 8 }}>
                <code>
                  {import.meta.env.VITE_API_URL ||
                    (import.meta.env.DEV ? "(dev) same-origin → Vite proxy → http://127.0.0.1:8000" : "http://127.0.0.1:8000")}
                </code>
              </div>
            </div>

            <button className="btn btn-primary" type="button" onClick={login}>
              Continue
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="shell">
      <header className="page-header">
        <HeaderIcon />
        <div className="page-titles" style={{ flex: 1 }}>
          <h1 className="page-title">Job Search Agent</h1>
          <p className="page-subtitle">Scrape, email on your schedule, and review jobs from one place.</p>
        </div>
        <div className="top-actions">
          <button className="btn" type="button" onClick={logout}>
            Sign out
          </button>
        </div>
      </header>

      <div className="panel">
        <nav className="tabs-wp" aria-label="Main">
          <button type="button" className={tab === "jobs" ? "is-active" : ""} onClick={() => setTab("jobs")}>
            Jobs
          </button>
          <button type="button" className={tab === "settings" ? "is-active" : ""} onClick={() => setTab("settings")}>
            Schedule &amp; email
          </button>
        </nav>
        <div className="panel-body">{tab === "jobs" ? <Jobs /> : <Settings />}</div>
      </div>
    </div>
  );
}
