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
  const [filter, setFilter] = useState<"open" | "all">("open");
  const [err, setErr] = useState<string>("");
  const [busyId, setBusyId] = useState<number | null>(null);

  const load = useCallback(async () => {
    setErr("");
    try {
      const qs = new URLSearchParams({ limit: "100" });
      if (filter === "open") qs.set("applied", "false");
      const data = (await apiFetch(`/api/jobs?${qs.toString()}`)) as { jobs: Job[] };
      setJobs(data.jobs || []);
    } catch (e: any) {
      setErr(String(e?.message || e));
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

  return (
    <div className="card">
      <div className="row" style={{ justifyContent: "space-between" }}>
        <h3 style={{ margin: 0 }}>Saved jobs</h3>
        <div className="row">
          <select value={filter} onChange={(e) => setFilter(e.target.value as any)}>
            <option value="open">Not applied</option>
            <option value="all">All</option>
          </select>
          <button type="button" onClick={() => void load()}>
            Refresh
          </button>
        </div>
      </div>

      <p className="muted">
        Apply opens the job in a headless browser on the server and marks the row as applied. Many sites block
        automation; treat this as best-effort.
      </p>

      {err ? <p className="err">{err}</p> : null}

      <div style={{ overflowX: "auto" }}>
        <table>
          <thead>
            <tr>
              <th>Title</th>
              <th>Company</th>
              <th>Location</th>
              <th>Link</th>
              <th>Applied</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {jobs.map((j) => (
              <tr key={j.id}>
                <td>{j.title}</td>
                <td>{j.company}</td>
                <td>{j.location}</td>
                <td>
                  <a href={j.link} target="_blank" rel="noreferrer">
                    open
                  </a>
                </td>
                <td>{j.applied ? "yes" : "no"}</td>
                <td>
                  {!j.applied ? (
                    <button className="danger" type="button" disabled={busyId === j.id} onClick={() => void apply(j.id)}>
                      {busyId === j.id ? "Applying…" : "Apply (server)"}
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
    </div>
  );
}
