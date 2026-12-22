// Browser calls stay same-origin (relative) so Next.js rewrites proxy to the
// backend inside the docker network. Direct backend access only if explicitly set.
export const API_URL = process.env.NEXT_PUBLIC_API_URL || "";

type Headers = Record<string, string>;

function authHeaders(): Headers {
  if (typeof window === "undefined") return {};
  const token = window.localStorage.getItem("access");
  const tenant = window.localStorage.getItem("tenant_id");
  const h: Headers = { "Content-Type": "application/json" };
  if (token) h["Authorization"] = `Bearer ${token}`;
  if (tenant) h["X-Tenant-ID"] = tenant;
  return h;
}

export async function api(path: string, init: RequestInit = {}) {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: { ...authHeaders(), ...(init.headers as Headers) },
  });
  if (res.status === 401 && typeof window !== "undefined") {
    window.localStorage.removeItem("access");
    window.localStorage.removeItem("refresh");
  }
  let data: unknown = null;
  try {
    data = await res.json();
  } catch {
    data = null;
  }
  if (!res.ok) {
    const err = new Error(
      typeof data === "object" && data !== null && "error" in data
        ? String((data as { error: unknown }).error)
        : `Request failed: ${res.status}`
    ) as Error & { detail?: unknown };
    err.detail = data;
    throw err;
  }
  return data;
}

export function setSession(access: string, refresh: string, tenantId: string) {
  window.localStorage.setItem("access", access);
  window.localStorage.setItem("refresh", refresh);
  window.localStorage.setItem("tenant_id", tenantId);
}

export function clearSession() {
  window.localStorage.removeItem("access");
  window.localStorage.removeItem("refresh");
  window.localStorage.removeItem("tenant_id");
}

