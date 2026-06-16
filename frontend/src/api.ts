const STORAGE_KEY = "job_agent_api_secret";

/**
 * Production: set VITE_API_URL to your Render URL (https://...).
 * Local dev: leave VITE_API_URL unset → use same-origin paths so Vite's proxy talks to uvicorn (fixes CORS).
 */
export function getApiBase(): string {
  const explicit = (import.meta.env.VITE_API_URL || "").trim().replace(/\/$/, "");
  if (explicit) return explicit;
  if (import.meta.env.DEV) return "";
  return "http://127.0.0.1:8000";
}

export function getToken(): string {
  return sessionStorage.getItem(STORAGE_KEY) || "";
}

export function setToken(token: string) {
  sessionStorage.setItem(STORAGE_KEY, token.trim());
}

export function clearToken() {
  sessionStorage.removeItem(STORAGE_KEY);
}

export async function apiFetch(path: string, init: RequestInit = {}) {
  const token = getToken();
  const headers = new Headers(init.headers || {});
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (!headers.has("Content-Type") && init.body) headers.set("Content-Type", "application/json");
  const url = `${getApiBase()}${path.startsWith("/") ? path : `/${path}`}`;
  let res: Response;
  try {
    res = await fetch(url, { ...init, headers });
  } catch (e: any) {
    const hint =
      import.meta.env.DEV && !import.meta.env.VITE_API_URL
        ? " Is uvicorn running on port 8000? (Dev uses Vite proxy: same-origin /api → 127.0.0.1:8000.)"
        : import.meta.env.DEV
          ? " Check VITE_API_URL and that the API is reachable (CORS must allow this origin on the server)."
          : " Check VITE_API_URL and network.";
    throw new Error(`${e?.message || "Network error"} (${url}).${hint}`);
  }
  const text = await res.text();
  let data: unknown = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }
  if (!res.ok) {
    const msg = typeof data === "object" && data && "detail" in (data as any) ? String((data as any).detail) : text;
    throw new Error(msg || `HTTP ${res.status}`);
  }
  return data;
}
