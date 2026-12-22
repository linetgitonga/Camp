"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, clearSession, setSession } from "./api";

type Me = { id: string; tenant_id: string; permissions: string[] };

type AuthCtx = {
  me: Me | null;
  can: (action: string) => boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
};

const Ctx = createContext<AuthCtx>({
  me: null,
  can: () => false,
  login: async () => {},
  logout: () => {},
});

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);

  const fetchMe = useCallback(async () => {
    try {
      const data = (await api("/api/auth/me/")) as Me;
      if (data.tenant_id) window.localStorage.setItem("tenant_id", data.tenant_id);
      setMe(data);
    } catch {
      setMe(null);
    }
  }, []);

  useEffect(() => {
    fetchMe();
  }, [fetchMe]);

  const login = useCallback(
    async (email: string, password: string) => {
      const tokens = (await api("/api/auth/login/", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      })) as { access: string; refresh: string };
      const payload = JSON.parse(atob(tokens.access.split(".")[1])) as { tenant_id?: string };
      setSession(tokens.access, tokens.refresh, payload.tenant_id || "");
      await fetchMe();
    },
    [fetchMe]
  );

  const logout = useCallback(() => {
    clearSession();
    setMe(null);
  }, []);

  const value = useMemo<AuthCtx>(
    () => ({ me, can: (a) => me?.permissions.includes(a) ?? false, login, logout }),
    [me, login, logout]
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth() {
  return useContext(Ctx);
}

export function Gate({ action, children }: { action: string; children: React.ReactNode }) {
  const { can } = useAuth();
  if (!can(action)) return null;
  return <>{children}</>;
}
