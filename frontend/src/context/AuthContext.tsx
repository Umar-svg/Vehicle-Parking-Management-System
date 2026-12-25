import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, setCsrfToken, setUnauthorizedHandler } from "../api/client";
import type { UserOut } from "../types/vpms";

interface AuthContextValue {
  user: UserOut | null;
  loading: boolean;
  sessionNotice: string | null;
  clearSessionNotice: () => void;
  login: (email: string, password: string) => Promise<UserOut>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [sessionNotice, setSessionNotice] = useState<string | null>(null);

  const refreshUser = useCallback(async (backgroundPoll = false) => {
    try {
      const data = await api.me(backgroundPoll);
      setCsrfToken(data.csrf_token);
      setUser(data.user);
    } catch {
      setCsrfToken("");
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUser(false);
  }, [refreshUser]);

  useEffect(() => {
    setUnauthorizedHandler((msg) => {
      setCsrfToken("");
      setUser(null);
      setSessionNotice(msg || "Your session ended. Please sign in again.");
    });
    return () => setUnauthorizedHandler(null);
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const data = await api.login({ email, password });
    setCsrfToken(data.csrf_token);
    setUser(data.user);
    setSessionNotice(null);
    return data.user;
  }, []);

  const logout = useCallback(async () => {
    try {
      await api.logout();
    } finally {
      setCsrfToken("");
      setUser(null);
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        sessionNotice,
        clearSessionNotice: () => setSessionNotice(null),
        login,
        logout,
        refreshUser: () => refreshUser(false),
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
