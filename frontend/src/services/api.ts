import {
  apiRequest,
  apiUploadRequest,
  streamSseRequest,
  type SseEventMessage,
} from "@/lib/api-client";
import type {
  ChatRequest,
  ChatResponse,
  DecisionAnalyzeRequest,
  DecisionAnalyzeResponse,
  DocumentAnalyzeRequest,
  DocumentAnalyzeResponse,
  EmailRequest,
  EmailResponse,
  ExtractionParseRequest,
  ExtractionParseResponse,
  HealthResponse,
  InterviewEvaluateRequest,
  InterviewEvaluateResponse,
  InterviewGenerateRequest,
  InterviewGenerateResponse,
  RagDeleteResponse,
  RagDocumentListResponse,
  RagIngestResponse,
  RagQueryRequest,
  RagQueryResponse,
  TaskActionResponse,
  TaskCreateRequest,
  TaskDeleteResponse,
  TaskItem,
  TaskListResponse,
  TaskPriority,
  TaskStatus,
  TaskUpdateRequest,
  TranslationRequest,
  TranslationResponse,
  UsageSummaryResponse,
} from "@/types/api";

export const apiService = {
  getHealth: () => apiRequest<HealthResponse>("/health"),

  getUsage: () => apiRequest<UsageSummaryResponse>("/api/v1/usage"),

  // Chat
  sendChat: (payload: ChatRequest, signal?: AbortSignal) =>
    apiRequest<ChatResponse>("/api/v1/chat", { method: "POST", body: payload, signal }),

  streamChat: (
    payload: ChatRequest,
    onEvent: (msg: SseEventMessage) => void,
    signal?: AbortSignal
  ) => streamSseRequest("/api/v1/chat/stream", payload, onEvent, signal),

  // Email
  generateEmail: (payload: EmailRequest) =>
    apiRequest<EmailResponse>("/api/v1/email/generate", { method: "POST", body: payload }),

  // Translation / Language
  processLanguage: (payload: TranslationRequest) =>
    apiRequest<TranslationResponse>("/api/v1/translation", { method: "POST", body: payload }),

  // Document Analyzer
  analyzeDocument: (payload: DocumentAnalyzeRequest) =>
    apiRequest<DocumentAnalyzeResponse>("/api/v1/document/analyze", { method: "POST", body: payload }),

  // Decision Assistant
  analyzeDecision: (payload: DecisionAnalyzeRequest) =>
    apiRequest<DecisionAnalyzeResponse>("/api/v1/decision/analyze", { method: "POST", body: payload }),

  // Smart Task Planner
  listTasks: (params?: { status?: TaskStatus; priority?: TaskPriority; limit?: number }) => {
    const query = new URLSearchParams();
    if (params?.status) query.set("status", params.status);
    if (params?.priority) query.set("priority", params.priority);
    if (params?.limit) query.set("limit", String(params.limit));
    const qs = query.toString();
    return apiRequest<TaskListResponse>(`/api/v1/tasks${qs ? `?${qs}` : ""}`);
  },

  createOrPlanTask: (payload: TaskCreateRequest) =>
    apiRequest<TaskActionResponse>("/api/v1/tasks", { method: "POST", body: payload }),

  updateTask: (taskId: string, payload: TaskUpdateRequest) =>
    apiRequest<TaskItem>(`/api/v1/tasks/${encodeURIComponent(taskId)}`, {
      method: "PATCH",
      body: payload,
    }),

  deleteTask: (taskId: string) =>
    apiRequest<TaskDeleteResponse>(`/api/v1/tasks/${encodeURIComponent(taskId)}`, {
      method: "DELETE",
    }),

  // Interview Coach
  generateInterviewQuestions: (payload: InterviewGenerateRequest) =>
    apiRequest<InterviewGenerateResponse>("/api/v1/interview/generate", {
      method: "POST",
      body: payload,
    }),

  evaluateInterviewAnswer: (payload: InterviewEvaluateRequest) =>
    apiRequest<InterviewEvaluateResponse>("/api/v1/interview/evaluate", {
      method: "POST",
      body: payload,
    }),

  // Data Extractor
  parseExtraction: (payload: ExtractionParseRequest) =>
    apiRequest<ExtractionParseResponse>("/api/v1/extraction/parse", {
      method: "POST",
      body: payload,
    }),

  // RAG Knowledge Base
  listRagDocuments: () => apiRequest<RagDocumentListResponse>("/api/v1/rag/documents"),

  uploadRagDocument: (file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return apiUploadRequest<RagIngestResponse>("/api/v1/rag/documents", formData);
  },

  deleteRagDocument: (documentId: string) =>
    apiRequest<RagDeleteResponse>(`/api/v1/rag/documents/${encodeURIComponent(documentId)}`, {
      method: "DELETE",
    }),

  queryRag: (payload: RagQueryRequest) =>
    apiRequest<RagQueryResponse>("/api/v1/rag/query", {
      method: "POST",
      body: payload,
    }),
};
