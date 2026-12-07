"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { fetchCurrentUser, logoutUser } from "@/lib/api/auth";
import { setUnauthorizedHandler } from "@/lib/api/client";
import type { SafeUser } from "@/lib/auth-validation";
import { AuthModal, type AuthMode } from "./auth-modal";

type AuthModalContextValue = {
  openAuth: (mode: AuthMode) => void;
  closeAuth: () => void;
  user: SafeUser | null;
  isAuthenticated: boolean;
  isAuthLoading: boolean;
  isLoggingOut: boolean;
  setAuthenticatedUser: (user: SafeUser | null) => void;
  refreshAuth: () => Promise<void>;
  logout: () => Promise<void>;
};

const AuthModalContext = createContext<AuthModalContextValue | null>(null);

export function AuthModalProvider({ children }: { children: ReactNode }) {
  const [mode, setMode] = useState<AuthMode | null>(null);
  const [user, setUser] = useState<SafeUser | null>(null);
  const [isAuthLoading, setIsAuthLoading] = useState<boolean>(true);
  const [isLoggingOut, setIsLoggingOut] = useState<boolean>(false);

  const refreshAuth = useCallback(async () => {
    setIsAuthLoading(true);
    try {
      const currentUser = await fetchCurrentUser();
      setUser(currentUser);
    } finally {
      setIsAuthLoading(false);
    }
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      setUser(null);
      setIsAuthLoading(false);
    });
    void refreshAuth();
    return () => setUnauthorizedHandler(null);
  }, [refreshAuth]);

  const openAuth = useCallback((next: AuthMode) => setMode(next), []);
  const closeAuth = useCallback(() => setMode(null), []);
  const setAuthenticatedUser = useCallback((nextUser: SafeUser | null) => {
    setUser(nextUser);
    setIsAuthLoading(false);
  }, []);

  const logout = useCallback(async () => {
    if (isLoggingOut) return;
    setIsLoggingOut(true);
    try {
      await logoutUser();
      setUser(null);
      if (typeof window !== "undefined" && window.location.pathname.includes("/dashboard")) {
        window.location.href = "/";
      }
    } catch {
      setUser(null);
    } finally {
      setIsLoggingOut(false);
    }
  }, [isLoggingOut]);

  const value = useMemo(
    () => ({
      openAuth,
      closeAuth,
      user,
      isAuthenticated: user !== null,
      isAuthLoading,
      isLoggingOut,
      setAuthenticatedUser,
      refreshAuth,
      logout,
    }),
    [openAuth, closeAuth, user, isAuthLoading, isLoggingOut, setAuthenticatedUser, refreshAuth, logout],
  );

  return (
    <AuthModalContext.Provider value={value}>
      {children}
      <AuthModal mode={mode} onModeChange={setMode} onClose={closeAuth} />
    </AuthModalContext.Provider>
  );
}

export function useAuthModal(): AuthModalContextValue {
  const context = useContext(AuthModalContext);
  if (!context) {
    throw new Error("useAuthModal must be used within AuthModalProvider");
  }
  return context;
}

export const useAuth = useAuthModal;
