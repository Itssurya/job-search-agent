import { useCallback, useEffect, useMemo, useState } from "react";
import { apiFetch, getApiBase } from "./api";

type Slot = { id?: number; hour: number; minute: number; enabled: boolean; label: string };

export function Settings() {
  const [tz, setTz] = useState<string>("UTC");
  const [slots, setSlots] = useState<Slot[]>([]);
  const [err, setErr] = useState<string>("");
  const [msg, setMsg] = useState<string>("");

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
    return `Create a cron-job.org task that runs **every minute**:\n\nPOST ${base}/v1/run/schedule-tick?email_top=20\nHeader: Authorization: Bearer <API_SECRET>\n\nThe server compares the current time in ${tz} to your enabled slots and runs the scrape+email job at most once per minute when a slot matches.`;
  }, [tz]);

  function updateSlot(i: number, patch: Partial<Slot>) {
    setSlots((prev) => prev.map((s, idx) => (idx === i ? { ...s, ...patch } : s)));
  }

  function addSlot() {
    setSlots((prev) => [...prev, { hour: 9, minute: 0, enabled: true, label: "New" }]);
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
      setMsg("Saved.");
      await load();
    } catch (e: any) {
      setErr(String(e?.message || e));
    }
  }

  return (
    <div className="card">
      <h3 style={{ marginTop: 0 }}>Email schedule</h3>
      <p className="muted">
        Times are interpreted in timezone: <b>{tz}</b> (set <code>SCHEDULER_TZ</code> on Render, e.g.{" "}
        <code>Asia/Kolkata</code>).
      </p>

      {err ? <p className="err">{err}</p> : null}
      {msg ? <p className="muted">{msg}</p> : null}

      <table>
        <thead>
          <tr>
            <th>Hour (0–23)</th>
            <th>Minute (0–59)</th>
            <th>Enabled</th>
            <th>Label</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {slots.map((s, i) => (
            <tr key={`${i}-${s.hour}-${s.minute}`}>
              <td>
                <input type="number" min={0} max={23} value={s.hour} onChange={(e) => updateSlot(i, { hour: Number(e.target.value) })} />
              </td>
              <td>
                <input type="number" min={0} max={59} value={s.minute} onChange={(e) => updateSlot(i, { minute: Number(e.target.value) })} />
              </td>
              <td>
                <input type="checkbox" checked={s.enabled} onChange={(e) => updateSlot(i, { enabled: e.target.checked })} />
              </td>
              <td>
                <input type="text" value={s.label} onChange={(e) => updateSlot(i, { label: e.target.value })} />
              </td>
              <td>
                <button type="button" onClick={() => removeSlot(i)}>
                  Remove
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      <div className="row" style={{ marginTop: "0.75rem" }}>
        <button type="button" onClick={addSlot}>
          Add slot
        </button>
        <button className="primary" type="button" onClick={() => void save()}>
          Save schedule
        </button>
      </div>

      <div className="card" style={{ marginTop: "1rem", background: "#f8fafc" }}>
        <h4 style={{ marginTop: 0 }}>Hosting note (Render + external cron)</h4>
        <pre className="muted" style={{ margin: 0, whiteSpace: "pre-wrap" }}>
          {cronHelp}
        </pre>
      </div>
    </div>
  );
}
