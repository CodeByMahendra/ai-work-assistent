"use client";

import { useEffect, useState } from "react";
import { useTheme } from "next-themes";
import { RefreshCw, Save, ShieldCheck, Trash2, User } from "lucide-react";
import { toast } from "sonner";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { Switch } from "@/components/ui/switch";
import { useAppContext } from "@/hooks/use-app-context";

export function SettingsWorkspace() {
  const { theme, setTheme } = useTheme();
  const {
    preferences,
    updatePreferences,
    sessionAuthToken,
    setSessionAuthToken,
    health,
    usage,
    backendError,
    refreshBackendStatus,
    conversations,
    clearConversations,
  } = useAppContext();

  const [userName, setUserName] = useState(preferences.userName);
  const [userId, setUserId] = useState(preferences.userId);
  const [apiAuthToken, setApiAuthToken] = useState(sessionAuthToken);
  const [selectedModel, setSelectedModel] = useState(preferences.selectedModel);
  const [useStreaming, setUseStreaming] = useState(preferences.useStreaming);
  const [refreshing, setRefreshing] = useState(false);
  const [confirmClearAllOpen, setConfirmClearAllOpen] = useState(false);

  useEffect(() => {
    setUserName(preferences.userName);
    setUserId(preferences.userId);
    setSelectedModel(preferences.selectedModel);
    setUseStreaming(preferences.useStreaming);
  }, [preferences]);

  useEffect(() => {
    setApiAuthToken(sessionAuthToken);
  }, [sessionAuthToken]);

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    updatePreferences({
      userName: userName.trim() || "Workspace User",
      userId: userId.trim() || "default",
      selectedModel,
      useStreaming,
    });
    setSessionAuthToken(apiAuthToken);
    toast.success("Preferences saved (auth token kept in memory only)");
  };

  const handleRefresh = async () => {
    setRefreshing(true);
    await refreshBackendStatus();
    setRefreshing(false);
    toast.success("Refreshed backend status");
  };

  const allowedModels = usage?.allowed_models ?? (health?.gemini_model ? [health.gemini_model] : []);

  return (
    <div className="mx-auto max-w-4xl space-y-5 px-3.5 py-5 sm:space-y-6 sm:px-6 sm:py-6 lg:px-8">
      {/* Backend Status */}
      <Card>
        <CardHeader className="flex flex-col gap-3 pb-3 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <CardTitle className="flex items-center gap-2 text-base">
              <ShieldCheck className="h-4 w-4 text-muted-foreground" />
              Backend Connection &amp; Usage
            </CardTitle>
            <CardDescription className="mt-1">
              Base URL configured via <code className="font-mono text-[11px]">NEXT_PUBLIC_API_BASE_URL</code>.
            </CardDescription>
          </div>
          <Button variant="outline" size="sm" onClick={() => void handleRefresh()} disabled={refreshing} className="h-8 text-xs">
            <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`} />
            Refresh
          </Button>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex flex-wrap gap-2">
            <Badge variant={backendError ? "destructive" : "success"}>
              {backendError ? "Offline" : "Online"}
            </Badge>
            {health ? (
              <>
                <Badge variant="outline" className="font-mono text-[11px]">
                  v{health.version} ({health.environment})
                </Badge>
                <Badge variant={health.gemini_configured ? "success" : "warning"}>
                  {health.gemini_configured ? "Gemini API key configured" : "GEMINI_API_KEY missing"}
                </Badge>
              </>
            ) : null}
          </div>
          {backendError ? (
            <p className="text-xs text-red-500">{backendError}</p>
          ) : usage ? (
            <div className="grid grid-cols-2 gap-3 pt-1 sm:grid-cols-4">
              <div className="rounded-lg border border-border bg-muted/25 p-3">
                <p className="text-[11px] text-muted-foreground">Requests</p>
                <p className="mt-0.5 text-lg font-semibold">{usage.usage.overall.requests}</p>
              </div>
              <div className="rounded-lg border border-border bg-muted/25 p-3">
                <p className="text-[11px] text-muted-foreground">Total Tokens</p>
                <p className="mt-0.5 text-lg font-semibold">{usage.usage.overall.total_tokens}</p>
              </div>
              <div className="rounded-lg border border-border bg-muted/25 p-3">
                <p className="text-[11px] text-muted-foreground">Avg Latency</p>
                <p className="mt-0.5 text-lg font-semibold">{usage.usage.overall.avg_latency_ms} ms</p>
              </div>
              <div className="rounded-lg border border-border bg-muted/25 p-3">
                <p className="text-[11px] text-muted-foreground">Est. Cost</p>
                <p className="mt-0.5 text-lg font-semibold">
                  {usage.usage.overall.estimated_cost_usd != null
                    ? `$${usage.usage.overall.estimated_cost_usd.toFixed(5)}`
                    : "Unset"}
                </p>
              </div>
            </div>
          ) : null}
        </CardContent>
      </Card>

      {/* Profile & Preferences */}
      <Card id="profile">
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <User className="h-4 w-4 text-muted-foreground" />
            User Profile &amp; Preferences
          </CardTitle>
          <CardDescription>
            Stored locally in your browser (the backend does not yet provide user auth or profile endpoints).
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSave} className="space-y-4">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="pref-name">Display Name</Label>
                <Input id="pref-name" value={userName} onChange={(e) => setUserName(e.target.value)} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="pref-uid">Workspace User ID (sent as X-User-ID)</Label>
                <Input
                  id="pref-uid"
                  value={userId}
                  onChange={(e) => setUserId(e.target.value)}
                  className="font-mono text-xs"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="pref-model">Preferred Gemini Model</Label>
                <NativeSelect
                  id="pref-model"
                  value={selectedModel}
                  onChange={(e) => setSelectedModel(e.target.value)}
                >
                  <option value="">Backend default ({health?.gemini_model || "auto"})</option>
                  {allowedModels.map((m) => (
                    <option key={m} value={m}>
                      {m}
                    </option>
                  ))}
                </NativeSelect>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="pref-theme">Appearance Theme</Label>
                <NativeSelect
                  id="pref-theme"
                  value={theme || "dark"}
                  onChange={(e) => setTheme(e.target.value)}
                >
                  <option value="dark">Dark (Default)</option>
                  <option value="light">Light</option>
                </NativeSelect>
              </div>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="pref-token">Session Auth Token (Bearer — memory only)</Label>
              <Input
                id="pref-token"
                type="password"
                value={apiAuthToken}
                onChange={(e) => setApiAuthToken(e.target.value)}
                placeholder="Required only if API_AUTH_TOKEN is configured in backend/.env"
              />
              <p className="text-[11px] text-muted-foreground">
                For security, tokens are kept in memory only and never written to browser storage.
              </p>
            </div>

            <div className="flex items-center justify-between rounded-lg border border-border px-3.5 py-2.5">
              <div>
                <p className="text-xs font-medium">Enable SSE Streaming in Chat</p>
                <p className="text-[11px] text-muted-foreground">
                  Uses POST /api/v1/chat/stream by default for real-time token output.
                </p>
              </div>
              <Switch checked={useStreaming} onCheckedChange={setUseStreaming} />
            </div>

            <Button type="submit" className="gap-2">
              <Save className="h-4 w-4" />
              Save Preferences
            </Button>
          </form>
        </CardContent>
      </Card>

      {/* Local Data Management */}
      <Card>
        <CardHeader className="flex flex-col gap-3 pb-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle className="text-sm">Local Conversation History</CardTitle>
            <CardDescription>
              {conversations.length} conversation(s) cached in browser storage.
            </CardDescription>
          </div>
          <Button
            variant="outline"
            size="sm"
            disabled={conversations.length === 0}
            onClick={() => setConfirmClearAllOpen(true)}
            className="h-8 gap-1.5 text-xs text-destructive hover:text-destructive"
          >
            <Trash2 className="h-3.5 w-3.5" />
            Clear All
          </Button>
        </CardHeader>
      </Card>

      <ConfirmDialog
        open={confirmClearAllOpen}
        onOpenChange={setConfirmClearAllOpen}
        title="Clear all local conversations?"
        description={`This removes all ${conversations.length} cached conversation(s) from browser storage.`}
        confirmLabel="Clear All"
        onConfirm={() => {
          clearConversations();
          toast.success("Cleared local conversation list");
        }}
      />
    </div>
  );
}
