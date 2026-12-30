import type { LucideIcon } from "lucide-react";
import {
  Braces,
  CheckSquare,
  Database,
  FileText,
  GraduationCap,
  Home,
  Languages,
  Mail,
  MessageSquare,
  Scale,
  Settings,
} from "lucide-react";

export interface NavModule {
  id: string;
  label: string;
  shortLabel: string;
  href: string;
  description: string;
  icon: LucideIcon;
  endpointLabel: string;
}

export const PRIMARY_NAV: NavModule = {
  id: "home",
  label: "Dashboard",
  shortLabel: "Home",
  href: "/",
  description: "Overview, quick actions, tasks, and recent chats",
  icon: Home,
  endpointLabel: "/health",
};

export const WORKSPACE_MODULES: NavModule[] = [
  {
    id: "chat",
    label: "Smart Chat",
    shortLabel: "Chat",
    href: "/chat",
    description: "Multi-turn AI chat with SSE streaming and markdown",
    icon: MessageSquare,
    endpointLabel: "POST /api/v1/chat/stream",
  },
  {
    id: "email",
    label: "Email Assistant",
    shortLabel: "Email",
    href: "/email",
    description: "Draft, rewrite, shorten, expand, and polish emails",
    icon: Mail,
    endpointLabel: "POST /api/v1/email/generate",
  },
  {
    id: "document",
    label: "Document Analyzer",
    shortLabel: "Documents",
    href: "/document",
    description: "Summarize, explain, extract actions, and ask questions",
    icon: FileText,
    endpointLabel: "POST /api/v1/document/analyze",
  },
  {
    id: "decision",
    label: "Decision Assistant",
    shortLabel: "Decisions",
    href: "/decision",
    description: "Compare options with pros, cons, risks, and guidance",
    icon: Scale,
    endpointLabel: "POST /api/v1/decision/analyze",
  },
  {
    id: "tasks",
    label: "Task Planner",
    shortLabel: "Tasks",
    href: "/tasks",
    description: "Manage tasks or create them in natural language",
    icon: CheckSquare,
    endpointLabel: "/api/v1/tasks",
  },
  {
    id: "language",
    label: "Language Assistant",
    shortLabel: "Language",
    href: "/language",
    description: "Translate English/Hindi/Hinglish and improve tone",
    icon: Languages,
    endpointLabel: "POST /api/v1/translation",
  },
  {
    id: "interview",
    label: "Interview Coach",
    shortLabel: "Interview",
    href: "/interview",
    description: "Generate questions and score answers with a rubric",
    icon: GraduationCap,
    endpointLabel: "/api/v1/interview/*",
  },
  {
    id: "extractor",
    label: "Data Extractor",
    shortLabel: "Extractor",
    href: "/extractor",
    description: "Extract structured JSON entities from raw text",
    icon: Braces,
    endpointLabel: "POST /api/v1/extraction/parse",
  },
  {
    id: "knowledge",
    label: "Knowledge Base",
    shortLabel: "RAG",
    href: "/knowledge",
    description: "Upload PDFs/notes and query with LangChain RAG & Qdrant",
    icon: Database,
    endpointLabel: "/api/v1/rag/*",
  },
];

export const SETTINGS_NAV: NavModule = {
  id: "settings",
  label: "Settings",
  shortLabel: "Settings",
  href: "/settings",
  description: "Profile, model preference, auth token, and theme",
  icon: Settings,
  endpointLabel: "GET /api/v1/usage",
};

export function findModuleByPath(pathname: string): NavModule {
  if (pathname === "/") return PRIMARY_NAV;
  if (pathname.startsWith("/settings")) return SETTINGS_NAV;
  const match = WORKSPACE_MODULES.find((m) => pathname === m.href || pathname.startsWith(`${m.href}/`));
  return match ?? PRIMARY_NAV;
}
