const STORAGE_KEY = "campusos_session_v1";

export function loadSession() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function saveSession(session) {
  if (!session) {
    localStorage.removeItem(STORAGE_KEY);
  } else {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(session));
  }
}

export async function apiFetch(path, options = {}) {
  const session = loadSession();
  const headers = { ...(options.headers || {}) };
  if (options.body && !(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }
  if (session?.access_token && !options.skipAuth) {
    headers["Authorization"] = `Bearer ${session.access_token}`;
  }

  let res = await fetch(path, {
    method: options.method || "GET",
    headers,
    body: options.body && typeof options.body !== "string" ? JSON.stringify(options.body) : options.body,
  });

  if (res.status === 401 && session?.refresh_token && !options._retried && !options.skipAuth) {
    const refRes = await fetch("/api/v1/auth/refresh", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: session.refresh_token }),
    });
    if (refRes.ok) {
      const nextSession = await refRes.json();
      saveSession(nextSession);
      return apiFetch(path, { ...options, _retried: true });
    } else {
      saveSession(null);
    }
  }

  if (options.rawResponse) {
    return res;
  }

  const text = await res.text();
  let data = {};
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { detail: text };
  }
  if (!res.ok) {
    throw new Error(data.detail || `Request failed (${res.status})`);
  }
  return data;
}
