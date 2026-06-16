import { useCallback, useEffect, useState } from "react";
import { apiFetch } from "./api";

type Job = {
  id: number;
  title: string;
  company: string;
  location: string;
  link: string;
  applied: boolean;
  date_found: string | null;
};

export function Jobs() {
  const [jobs, setJobs] = useState<Job[]>([]);
  /** Default to "all" so the table isn't empty if every row is marked applied or NULL applied confused filters. */
  const [filter, setFilter] = useState<"open" | "all">("all");
  const [err, setErr] = useState<string>("");
  const [busyId, setBusyId] = useState<number | null>(null);
  const [count, setCount] = useState<number | null>(null);

  const load = useCallback(async () => {
    setErr("");
    try {
      const qs = new URLSearchParams({ limit: "100" });
      if (filter === "open") qs.set("applied", "false");
      const data = (await apiFetch(`/api/jobs?${qs.toString()}`)) as { jobs?: Job[]; count?: number };
      const list = Array.isArray(data?.jobs) ? data.jobs : [];
      setJobs(list);
      setCount(typeof data?.count === "number" ? data.count : list.length);
    } catch (e: any) {
      setErr(String(e?.message || e));
      setJobs([]);
      setCount(null);
    }
  }, [filter]);

  useEffect(() => {
    void load();
  }, [load]);

  async function apply(jobId: number) {
    setBusyId(jobId);
    setErr("");
    try {
      await apiFetch(`/api/jobs/${jobId}/apply`, { method: "POST" });
      await load();
    } catch (e: any) {
      setErr(String(e?.message || e));
    } finally {
      setBusyId(null);
    }
  }

  const preview = jobs.slice(0, 4);

  return (
    <>
      <div className="panel-toolbar" style={{ margin: "-20px -24px 20px", width: "calc(100% + 48px)" }}>
        <div>
          <span className="field-label" style={{ marginBottom: 2 }}>
            Saved jobs
          </span>
          <p className="field-hint" style={{ margin: 0 }}>
            Filter the list, refresh from the server, or apply in a headless browser (best-effort; many sites block bots).
          </p>
        </div>
        <div className="top-actions">
          {count !== null ? (
            <span className="muted" style={{ alignSelf: "center" }}>
              {count} job{count === 1 ? "" : "s"}
            </span>
          ) : null}
          <select className="input" style={{ width: "auto", minWidth: 160 }} value={filter} onChange={(e) => setFilter(e.target.value as "open" | "all")}>
            <option value="all">All jobs</option>
            <option value="open">Not applied</option>
          </select>
          <button className="btn" type="button" onClick={() => void load()}>
            Refresh
          </button>
        </div>
      </div>

      {err ? <p className="err">{err}</p> : null}

      <p className="section-kicker">List preview</p>
      <div className="preview-card" style={{ marginBottom: 22 }}>
        <div className="preview-card-inner">
          {preview.length === 0 ? (
            <span className="muted">No jobs match this filter.</span>
          ) : (
            <ul style={{ margin: 0, paddingLeft: 18, color: "var(--text-muted)" }}>
              {preview.map((j) => (
                <li key={j.id} style={{ marginBottom: 6 }}>
                  <strong style={{ color: "var(--text)" }}>{j.title || "Untitled"}</strong>
                  {j.company ? ` — ${j.company}` : ""}
                  {j.location ? ` · ${j.location}` : ""}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <div className="table-wrap">
        <table className="data">
          <thead>
            <tr>
              <th>Title</th>
              <th>Company</th>
              <th>Location</th>
              <th>Link</th>
              <th>Applied</th>
              <th style={{ minWidth: 130 }}>Actions</th>
            </tr>
          </thead>
          <tbody>
            {jobs.length === 0 ? (
              <tr>
                <td colSpan={6} className="muted" style={{ padding: "20px 14px" }}>
                  No rows returned. If you expected jobs here, confirm the API uses the same <code>DATABASE_URL</code> as
                  your scraper, try <strong>All jobs</strong>, and check the browser Network tab for <code>/api/jobs</code>{" "}
                  (401 = wrong API secret).
                </td>
              </tr>
            ) : null}
            {jobs.map((j) => (
              <tr key={j.id}>
                <td>{j.title}</td>
                <td>{j.company}</td>
                <td>{j.location}</td>
                <td>
                  <a href={j.link} target="_blank" rel="noreferrer">
                    Open
                  </a>
                </td>
                <td>{j.applied ? "Yes" : "No"}</td>
                <td>
                  {!j.applied ? (
                    <button className="btn btn-primary" type="button" disabled={busyId === j.id} onClick={() => void apply(j.id)}>
                      {busyId === j.id ? "Applying…" : "Apply"}
                    </button>
                  ) : (
                    <span className="muted">—</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
