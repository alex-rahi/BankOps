import { createContext, useContext, useEffect, useRef, useState } from "react";
import { useRouter } from "expo-router";

import { ApiError, request } from "./api";
import { deleteSecret, readSecret, writeSecret } from "./storage";

export type Customer = { id: string; email: string; full_name: string; role: string };

type AuthResponse = {
  access_token: string;
  refresh_token: string;
  idle_timeout_seconds: number;
  user: Customer;
};

type SessionValue = {
  ready: boolean;
  user: Customer | null;
  token: string | null;
  mfaToken: string | null;
  signIn: (email: string, password: string) => Promise<void>;
  confirmMfa: (code: string) => Promise<void>;
  signOut: () => Promise<void>;
  call: <T>(path: string, options?: { method?: string; body?: unknown; idempotencyKey?: string }) => Promise<T>;
};

const SessionContext = createContext<SessionValue | null>(null);

async function fingerprint(): Promise<string> {
  const existing = await readSecret("securebank.device");
  if (existing) return existing;
  const created = `web-${Date.now().toString(16)}-${Math.random().toString(16).slice(2, 10)}`;
  await writeSecret("securebank.device", created);
  return created;
}

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [ready, setReady] = useState(false);
  const [user, setUser] = useState<Customer | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [refreshToken, setRefreshToken] = useState<string | null>(null);
  const [mfaToken, setMfaToken] = useState<string | null>(null);
  const [idleSeconds, setIdleSeconds] = useState(900);
  const lastActive = useRef(Date.now());
  const tokenRef = useRef<string | null>(null);
  const refreshRef = useRef<string | null>(null);
  tokenRef.current = token;
  refreshRef.current = refreshToken;

  async function persist(body: AuthResponse) {
    setToken(body.access_token);
    setRefreshToken(body.refresh_token);
    setUser(body.user);
    setIdleSeconds(body.idle_timeout_seconds || 900);
    lastActive.current = Date.now();
    await writeSecret("securebank.session", JSON.stringify(body));
  }

  async function clear() {
    setToken(null);
    setRefreshToken(null);
    setUser(null);
    setMfaToken(null);
    await deleteSecret("securebank.session");
  }

  useEffect(() => {
    readSecret("securebank.session").then(async (raw) => {
      if (!raw) {
        setReady(true);
        return;
      }
      try {
        const saved = JSON.parse(raw) as AuthResponse;
        await persist(saved);
        await request("/v1/auth/session", { token: saved.access_token });
      } catch {
        await clear();
      } finally {
        setReady(true);
      }
    });
  }, []);

  useEffect(() => {
    if (!user) return undefined;
    const timer = setInterval(() => {
      if (Date.now() - lastActive.current > idleSeconds * 1000) {
        clear().then(() => router.replace("/login"));
      }
    }, 15000);
    return () => clearInterval(timer);
  }, [user, idleSeconds, router]);

  async function signIn(email: string, password: string) {
    const device = await fingerprint();
    const body = await request<{ mfa_token: string }>("/v1/auth/login", {
      method: "POST",
      body: { email, password, device_name: "SecureBank Web", platform: "web", fingerprint: device },
    });
    setMfaToken(body.mfa_token);
  }

  async function confirmMfa(code: string) {
    if (!mfaToken) throw new ApiError(401, "MFA_EXPIRED", "Start sign-in again.");
    const body = await request<AuthResponse>("/v1/auth/mfa/verify", {
      method: "POST",
      body: { mfa_token: mfaToken, code },
    });
    await persist(body);
    setMfaToken(null);
  }

  async function signOut() {
    if (tokenRef.current) {
      await request("/v1/auth/logout", {
        method: "POST",
        token: tokenRef.current,
        body: { refresh_token: refreshRef.current },
      }).catch(() => undefined);
    }
    await clear();
  }

  async function call<T>(path: string, options: { method?: string; body?: unknown; idempotencyKey?: string } = {}): Promise<T> {
    try {
      const result = await request<T>(path, { ...options, token: tokenRef.current });
      lastActive.current = Date.now();
      return result;
    } catch (error) {
      if (error instanceof ApiError && error.code === "TOKEN_EXPIRED" && refreshRef.current) {
        const renewed = await request<AuthResponse>("/v1/auth/refresh", {
          method: "POST",
          body: { refresh_token: refreshRef.current },
        });
        await persist(renewed);
        const result = await request<T>(path, { ...options, token: renewed.access_token });
        lastActive.current = Date.now();
        return result;
      }
      if (error instanceof ApiError && (error.code === "SESSION_IDLE_EXPIRED" || error.code === "TOKEN_REVOKED")) {
        await clear();
        router.replace("/login");
      }
      throw error;
    }
  }

  return (
    <SessionContext.Provider value={{ ready, user, token, mfaToken, signIn, confirmMfa, signOut, call }}>
      {children}
    </SessionContext.Provider>
  );
}

export function useSession() {
  const value = useContext(SessionContext);
  if (!value) throw new Error("Session is unavailable");
  return value;
}
