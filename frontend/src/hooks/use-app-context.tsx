"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { setRuntimeAuthToken } from "@/lib/api-client";
import {
  DEFAULT_PREFERENCES,
  loadConversations,
  loadPreferences,
  saveConversations,
  savePreferences,
  type StoredConversation,
  type StoredPreferences,
} from "@/lib/storage";
import { apiService } from "@/services/api";
import type { HealthResponse, UsageSummaryResponse } from "@/types/api";

interface AppContextValue {
  preferences: StoredPreferences;
  updatePreferences: (patch: Partial<StoredPreferences>) => void;
  sessionAuthToken: string;
  setSessionAuthToken: (token: string) => void;
  conversations: StoredConversation[];
  upsertConversation: (conv: StoredConversation) => void;
  deleteConversation: (id: string) => void;
  clearConversations: () => void;
  health: HealthResponse | null;
  usage: UsageSummaryResponse | null;
  backendError: string | null;
  refreshBackendStatus: () => Promise<void>;
  sidebarOpen: boolean;
  setSidebarOpen: (open: boolean) => void;
  sidebarCollapsed: boolean;
  setSidebarCollapsed: (collapsed: boolean) => void;
  commandOpen: boolean;
  setCommandOpen: (open: boolean) => void;
}

const AppContext = createContext<AppContextValue | null>(null);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [preferences, setPreferences] = useState<StoredPreferences>(DEFAULT_PREFERENCES);
  const [sessionAuthToken, setSessionAuthTokenState] = useState("");
  const [conversations, setConversations] = useState<StoredConversation[]>([]);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [usage, setUsage] = useState<UsageSummaryResponse | null>(null);
  const [backendError, setBackendError] = useState<string | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [commandOpen, setCommandOpen] = useState(false);

  const refreshBackendStatus = useCallback(async () => {
    try {
      const [h, u] = await Promise.all([apiService.getHealth(), apiService.getUsage()]);
      setHealth(h);
      setUsage(u);
      setBackendError(null);
    } catch (err) {
      setBackendError(err instanceof Error ? err.message : "Backend unreachable.");
    }
  }, []);

  useEffect(() => {
    setPreferences(loadPreferences());
    setConversations(loadConversations());
    void refreshBackendStatus();
  }, [refreshBackendStatus]);

  const setSessionAuthToken = useCallback((token: string) => {
    setSessionAuthTokenState(token);
    setRuntimeAuthToken(token);
  }, []);

  const updatePreferences = useCallback((patch: Partial<StoredPreferences>) => {
    setPreferences((prev) => {
      const next = { ...prev, ...patch };
      savePreferences(next);
      return next;
    });
  }, []);

  const upsertConversation = useCallback((conv: StoredConversation) => {
    setConversations((prev) => {
      const filtered = prev.filter((c) => c.id !== conv.id);
      const next = [conv, ...filtered].slice(0, 30);
      saveConversations(next);
      return next;
    });
  }, []);

  const deleteConversation = useCallback((id: string) => {
    setConversations((prev) => {
      const next = prev.filter((c) => c.id !== id);
      saveConversations(next);
      return next;
    });
  }, []);

  const clearConversations = useCallback(() => {
    setConversations([]);
    saveConversations([]);
  }, []);

  return (
    <AppContext.Provider
      value={{
        preferences,
        updatePreferences,
        sessionAuthToken,
        setSessionAuthToken,
        conversations,
        upsertConversation,
        deleteConversation,
        clearConversations,
        health,
        usage,
        backendError,
        refreshBackendStatus,
        sidebarOpen,
        setSidebarOpen,
        sidebarCollapsed,
        setSidebarCollapsed,
        commandOpen,
        setCommandOpen,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useAppContext(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useAppContext must be used inside AppProvider.");
  return ctx;
}
