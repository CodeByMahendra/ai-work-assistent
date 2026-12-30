export interface StoredPreferences {
  userId: string;
  userName: string;
  selectedModel: string;
  useStreaming: boolean;
}

export const DEFAULT_PREFERENCES: StoredPreferences = {
  userId: "default",
  userName: "Workspace User",
  selectedModel: "",
  useStreaming: true,
};

const STORAGE_KEYS = {
  preferences: "aiwa_preferences_v1",
  conversations: "aiwa_conversations_v1",
} as const;

export function loadPreferences(): StoredPreferences {
  if (typeof window === "undefined") return DEFAULT_PREFERENCES;
  try {
    const raw = window.localStorage.getItem(STORAGE_KEYS.preferences);
    if (!raw) return DEFAULT_PREFERENCES;
    const parsed = JSON.parse(raw) as Partial<StoredPreferences> & { apiAuthToken?: string };
    // Never retain any API key or bearer token in browser storage.
    if ("apiAuthToken" in parsed) {
      const cleaned: StoredPreferences = {
        userId: parsed.userId?.trim() || "default",
        userName: parsed.userName?.trim() || "Workspace User",
        selectedModel: parsed.selectedModel || "",
        useStreaming: typeof parsed.useStreaming === "boolean" ? parsed.useStreaming : true,
      };
      window.localStorage.setItem(STORAGE_KEYS.preferences, JSON.stringify(cleaned));
      return cleaned;
    }
    return {
      userId: parsed.userId?.trim() || "default",
      userName: parsed.userName?.trim() || "Workspace User",
      selectedModel: parsed.selectedModel || "",
      useStreaming: typeof parsed.useStreaming === "boolean" ? parsed.useStreaming : true,
    };
  } catch {
    return DEFAULT_PREFERENCES;
  }
}

export function savePreferences(prefs: StoredPreferences): void {
  if (typeof window === "undefined") return;
  try {
    const safePayload: StoredPreferences = {
      userId: prefs.userId.trim() || "default",
      userName: prefs.userName.trim() || "Workspace User",
      selectedModel: prefs.selectedModel,
      useStreaming: prefs.useStreaming,
    };
    window.localStorage.setItem(STORAGE_KEYS.preferences, JSON.stringify(safePayload));
  } catch {
    // Ignore storage quota errors
  }
}

export interface StoredMessage {
  id: string;
  role: "user" | "model";
  content: string;
  model?: string;
  usageTotal?: number | null;
  usageIsEstimated?: boolean;
  estimatedCostUsd?: number | null;
  webSources?: Array<{ title: string; url: string }>;
  createdAt: string;
  error?: boolean;
}

export interface StoredConversation {
  id: string;
  title: string;
  updatedAt: string;
  messages: StoredMessage[];
}

export function loadConversations(): StoredConversation[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(STORAGE_KEYS.conversations);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function saveConversations(conversations: StoredConversation[]): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(STORAGE_KEYS.conversations, JSON.stringify(conversations.slice(0, 30)));
  } catch {
    // Ignore storage quota errors
  }
}
