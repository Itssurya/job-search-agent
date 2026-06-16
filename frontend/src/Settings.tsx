import { useCallback, useEffect, useMemo, useState } from "react";
import { apiFetch, getApiBase, getToken } from "./api";

type Slot = { id?: number; hour: number; minute: number; enabled: boolean; label: string };

export function Settings() {
  const [tz, setTz] = useState<string>("UTC");
  const [slots, setSlots] = useState<Slot[]>([]);
  const [err, setErr] = useState<string>("");
  const [msg, setMsg] = useState<string>("");
  const [resumeFile, setResumeFile] = useState<File | null>(null);

  const load = useCallback(async () => {
    setErr("");
    setMsg("");
    try {
      const data = (await apiFetch("/api/schedules")) as { slots: Slot[]; scheduler_tz: string };
      setTz(data.scheduler_tz || "UTC");
      setSlots((data.slots || []).map((s) => ({ ...s, label: s.label || "" })));
    } catch (e: any) {
      setErr(String(e?.message || e));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const cronHelp = useMemo(() => {
    const base = getApiBase();
    return `Create a cron-job.org task that runs every minute:

POST ${base}/v1/run/schedule-tick?email_top=20
Header: Authorization: Bearer <API_SECRET>

The server compares the current time in ${tz} to your enabled slots and runs scrape + email at most once per minute when a slot matches.`;
  }, [tz]);

  const previewLines = useMemo(() => {
    return slots
      .filter((s) => s.enabled)
      .map((s) => `${String(s.hour).padStart(2, "0")}:${String(s.minute).padStart(2, "0")} — ${s.label || "Run"}`)
      .join("\n");
  }, [slots]);

  function updateSlot(i: number, patch: Partial<Slot>) {
    setSlots((prev) => prev.map((s, idx) => (idx === i ? { ...s, ...patch } : s)));
  }

  function addSlot() {
    setSlots((prev) => [...prev, { hour: 9, minute: 0, enabled: true, label: "New slot" }]);
  }

  function removeSlot(i: number) {
    setSlots((prev) => prev.filter((_, idx) => idx !== i));
  }

  async function save() {
    setErr("");
    setMsg("");
    try {
      await apiFetch("/api/schedules", {
        method: "POST",
        body: JSON.stringify({ slots }),
      });
      setMsg("Settings saved.");
      await load();
    } catch (e: any) {
      setErr(String(e?.message || e));
    }
  }

  async function uploadResume() {
    if (!resumeFile) return;
    setErr("");
    setMsg("");
    const formData = new FormData();
    formData.append("file", resumeFile);
    try {
      const token = getToken();
      const base = getApiBase();
      const res = await fetch(`${base}/api/resume/upload`, {
        method: "POST",
        headers: token ? { "Authorization": `Bearer ${token}` } : {},
        body: formData,
      });
      if (!res.ok) {
        let msg = "Upload failed";
        try {
          const text = await res.text();
          const json = JSON.parse(text);
          if (json.detail) msg = json.detail;
        } catch { /* ignore */ }
        throw new Error(msg);
      }
      setMsg("Resume uploaded and matched successfully.");
      setResumeFile(null);
    } catch (e: any) {
      setErr(String(e?.message || e));
    }
  }

  return (
    <>
      {err ? <p className="err">{err}</p> : null}
      {msg ? <p className="success">{msg}</p> : null}

      <div className="field">
        <span className="field-label">Upload Resume</span>
        <p className="field-hint" style={{ marginTop: 0 }}>
          Upload a PDF or TXT resume to be used for strict job matching.
        </p>
        <div style={{ display: "flex", gap: "10px", alignItems: "center" }}>
          <input className="input" type="file" accept=".pdf,.txt" onChange={e => setResumeFile(e.target.files?.[0] || null)} />
          <button className="btn btn-primary" type="button" onClick={() => void uploadResume()} disabled={!resumeFile}>
            Upload Resume
          </button>
        </div>
      </div>

      <div className="field">
        <span className="field-label">Timezone for schedule</span>
        <p className="field-hint" style={{ marginTop: 0 }}>
          Controlled by server env <code>SCHEDULER_TZ</code> (e.g. <code>Asia/Kolkata</code>). Current:{" "}
          <strong>{tz}</strong>.
        </p>
      </div>

      <div className="field">
        <span className="field-label">Email run times</span>
        <p className="field-hint" style={{ marginTop: 0 }}>
          Add one or more local times. When external cron hits <code>/v1/run/schedule-tick</code> each minute, a run
          fires if the clock matches an enabled slot.
        </p>
      </div>

      <div className="table-wrap" style={{ marginBottom: 16 }}>
        <table className="data">
          <thead>
            <tr>
              <th>Hour</th>
              <th>Minute</th>
              <th>On</th>
              <th>Label</th>
              <th style={{ width: 90 }} />
            </tr>
          </thead>
          <tbody>
            {slots.map((s, i) => (
              <tr key={`${i}-${s.hour}-${s.minute}`}>
                <td>
                  <input
                    className="input"
                    style={{ maxWidth: 88 }}
                    type="number"
                    min={0}
                    max={23}
                    value={s.hour}
                    onChange={(e) => updateSlot(i, { hour: Number(e.target.value) })}
                  />
                </td>
                <td>
                  <input
                    className="input"
                    style={{ maxWidth: 88 }}
                    type="number"
                    min={0}
                    max={59}
                    value={s.minute}
                    onChange={(e) => updateSlot(i, { minute: Number(e.target.value) })}
                  />
                </td>
                <td>
                  <label style={{ display: "flex", alignItems: "center", gap: 8, cursor: "pointer" }}>
                    <input type="checkbox" checked={s.enabled} onChange={(e) => updateSlot(i, { enabled: e.target.checked })} />
                    <span className="muted">Enabled</span>
                  </label>
                </td>
                <td>
                  <input className="input" type="text" value={s.label} onChange={(e) => updateSlot(i, { label: e.target.value })} />
                </td>
                <td>
                  <button className="btn btn-text" type="button" onClick={() => removeSlot(i)}>
                    Remove
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="row-inline" style={{ marginBottom: 20 }}>
        <button className="btn" type="button" onClick={addSlot}>
          Add time
        </button>
        <button className="btn btn-primary" type="button" onClick={() => void save()}>
          Save changes
        </button>
      </div>

      <p className="section-kicker">Schedule preview</p>
      <div className="preview-card">
        <div className="preview-card-inner">
          {previewLines ? (
            <pre className="pre-block">{previewLines}</pre>
          ) : (
            <span className="muted">No enabled slots — enable at least one time to receive scheduled emails.</span>
          )}
        </div>
      </div>

      <p className="section-kicker" style={{ marginTop: 24 }}>
        Hosting &amp; cron
      </p>
      <div className="preview-card">
        <p className="field-hint" style={{ margin: "0 0 10px" }}>
          Point an external scheduler (cron-job.org) at your Render URL with the Bearer token.
        </p>
        <div className="preview-card-inner">
          <pre className="pre-block">{cronHelp}</pre>
        </div>
      </div>
    </>
  );
}
