const STORAGE_KEY = "job_agent_api_secret";

export function getApiBase(): string {
  const base = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");
  return base || "http://127.0.0.1:8000";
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
  const res = await fetch(`${getApiBase()}${path}`, { ...init, headers });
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
