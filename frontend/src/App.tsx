import { useState } from "react";
import { clearToken, getToken, setToken } from "./api";
import { Jobs } from "./Jobs";
import { Settings } from "./Settings";

type Tab = "jobs" | "settings";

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
      <div className="wrap">
        <div className="card">
          <h2 style={{ marginTop: 0 }}>Job Search Agent</h2>
          <p className="muted">
            Enter the same <code>API_SECRET</code> you set on Render (Bearer token). It is stored only in this
            browser&apos;s <code>sessionStorage</code>.
          </p>
          <div className="row">
            <input
              type="password"
              placeholder="API_SECRET"
              value={tokenInput}
              onChange={(e) => setTokenInput(e.target.value)}
              style={{ flex: "1 1 320px" }}
            />
            <button className="primary" type="button" onClick={login}>
              Continue
            </button>
          </div>
          <p className="muted" style={{ marginBottom: 0 }}>
            API base URL: <code>{import.meta.env.VITE_API_URL || "http://127.0.0.1:8000"}</code> (set{" "}
            <code>VITE_API_URL</code> in Vercel)
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="wrap">
      <div className="row" style={{ justifyContent: "space-between", marginBottom: "0.75rem" }}>
        <h2 style={{ margin: 0 }}>Job Search Agent</h2>
        <button type="button" onClick={logout}>
          Sign out
        </button>
      </div>

      <div className="tabs">
        <button type="button" className={tab === "jobs" ? "active" : ""} onClick={() => setTab("jobs")}>
          Jobs
        </button>
        <button type="button" className={tab === "settings" ? "active" : ""} onClick={() => setTab("settings")}>
          Schedule
        </button>
      </div>

      {tab === "jobs" ? <Jobs /> : <Settings />}
    </div>
  );
}
