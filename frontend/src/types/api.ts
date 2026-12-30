export interface UsageInfo {
  prompt_tokens: number | null;
  completion_tokens: number | null;
  total_tokens: number | null;
}

export interface ApiErrorPayload {
  success: false;
  error: {
    code: string;
    message: string;
    details?: unknown;
  };
}

export interface HealthResponse {
  status: string;
  app_name: string;
  version: string;
  environment: string;
  gemini_configured: boolean;
  gemini_model: string;
  timestamp: string;
}

export interface UsageBucket {
  requests: number;
  prompt_tokens_actual: number;
  completion_tokens_actual: number;
  prompt_tokens_estimated: number;
  completion_tokens_estimated: number;
  total_tokens: number;
  estimated_cost_usd: number | null;
  priced_requests: number;
  avg_latency_ms: number;
}

export interface UsageSummaryResponse {
  success: boolean;
  default_model: string;
  allowed_models: string[];
  priced_models: string[];
  usage: {
    tracking_scope: string;
    started_at: string;
    overall: UsageBucket;
    by_model: Record<string, UsageBucket>;
    by_module: Record<string, UsageBucket>;
  };
}

// ---- Chat ----
export type ChatRole = "user" | "model";

export interface ChatMessagePayload {
  role: ChatRole;
  content: string;
}

export interface ChatRequest {
  message: string;
  conversation_history?: ChatMessagePayload[];
  conversation_id?: string | null;
  system_instruction?: string | null;
  model?: string | null;
  summarize_history?: boolean;
  use_web_search?: boolean;
  temperature?: number | null;
  top_p?: number | null;
  max_output_tokens?: number | null;
}

export interface WebSearchSource {
  title: string;
  url: string;
}

export interface ChatResponse {
  success: boolean;
  response: string;
  model: string;
  usage: UsageInfo | null;
  usage_is_estimated: boolean;
  conversation_id: string | null;
  history_summarized: boolean;
  context_note: string | null;
  web_sources?: WebSearchSource[];
  search_queries?: string[];
}

// ---- Email ----
export type EmailAction =
  | "generate"
  | "rewrite"
  | "improve_grammar"
  | "shorten"
  | "expand"
  | "change_tone";

export type EmailTone = "professional" | "friendly" | "formal" | "casual";

export interface EmailRequest {
  action: EmailAction;
  tone: EmailTone;
  prompt?: string | null;
  existing_email?: string | null;
  recipient?: string | null;
  sender_name?: string | null;
  subject_hint?: string | null;
  include_subject?: boolean;
  additional_context?: string | null;
  temperature?: number | null;
  max_output_tokens?: number | null;
}

export interface EmailResponse {
  success: boolean;
  subject: string;
  body: string;
  tone: string;
  action: EmailAction;
  model: string;
  usage: UsageInfo | null;
}

// ---- Translation / Language ----
export type LanguageOperation =
  | "translate"
  | "grammar_correction"
  | "sentence_improvement"
  | "tone_conversion";

export type LanguageTone =
  | "professional"
  | "friendly"
  | "formal"
  | "casual"
  | "polite"
  | "concise";

export interface TranslationRequest {
  text: string;
  operation: LanguageOperation;
  source_language?: string | null;
  target_language?: string | null;
  tone?: LanguageTone | null;
  preserve_formatting?: boolean;
  temperature?: number | null;
  max_output_tokens?: number | null;
}

export interface TranslationResponse {
  success: boolean;
  result: string;
  operation: LanguageOperation;
  source_language: string | null;
  target_language: string | null;
  tone: LanguageTone | null;
  detected_language: string | null;
  notes: string | null;
  model: string;
  usage: UsageInfo | null;
}

// ---- Document Analyzer ----
export type DocumentOperation =
  | "summarize"
  | "explain"
  | "key_points"
  | "action_items"
  | "extract_information"
  | "answer_questions";

export interface DocumentAnalyzeRequest {
  content: string;
  operation: DocumentOperation;
  question?: string | null;
  instructions?: string | null;
  model?: string | null;
  temperature?: number | null;
  max_output_tokens?: number | null;
}

export interface DocumentAnalyzeResponse {
  success: boolean;
  operation: DocumentOperation;
  result: string;
  items: string[];
  limitations: string[];
  processing_mode: string;
  input_chars: number;
  estimated_input_tokens: number;
  input_tokens_are_estimated: boolean;
  model: string;
  usage: UsageInfo | null;
  usage_is_estimated: boolean;
}

// ---- Decision Assistant ----
export interface DecisionAnalyzeRequest {
  question: string;
  options: string[];
  criteria?: string[];
  context?: string | null;
  model?: string | null;
  temperature?: number | null;
  max_output_tokens?: number | null;
}

export interface DecisionAnalyzeResponse {
  success: boolean;
  summary: string;
  options: string[];
  pros: Record<string, string[]>;
  cons: Record<string, string[]>;
  risks: string[];
  recommendation: string;
  considerations: string[];
  uncertainty_note: string;
  model: string;
  usage: UsageInfo | null;
  usage_is_estimated: boolean;
}

// ---- Tasks ----
export type TaskPriority = "low" | "medium" | "high" | "urgent";
export type TaskStatus = "todo" | "in_progress" | "completed" | "cancelled";

export interface TaskItem {
  id: string;
  owner_id: string;
  title: string;
  description: string | null;
  priority: TaskPriority;
  status: TaskStatus;
  deadline: string | null;
  created_at: string;
  updated_at: string;
}

export interface TaskCreateRequest {
  instruction?: string | null;
  title?: string | null;
  description?: string | null;
  priority?: TaskPriority;
  status?: TaskStatus;
  deadline?: string | null;
  model?: string | null;
}

export interface TaskUpdateRequest {
  title?: string | null;
  description?: string | null;
  priority?: TaskPriority | null;
  status?: TaskStatus | null;
  deadline?: string | null;
}

export interface ToolActionRecord {
  tool_name: string;
  arguments: Record<string, unknown>;
  succeeded: boolean;
  summary: string;
}

export interface TaskActionResponse {
  success: boolean;
  mode: "direct" | "function_calling";
  message: string;
  task: TaskItem | null;
  tasks: TaskItem[];
  tool_actions: ToolActionRecord[];
  model: string | null;
}

export interface TaskListResponse {
  success: boolean;
  count: number;
  tasks: TaskItem[];
}

export interface TaskDeleteResponse {
  success: boolean;
  deleted_task_id: string;
  message: string;
}

// ---- Interview Coach ----
export type InterviewTechnology =
  | "Python"
  | "JavaScript"
  | "React"
  | "Node.js"
  | "Express.js"
  | "SQL"
  | "FastAPI"
  | "LLM Engineering";

export type InterviewDifficulty = "beginner" | "intermediate" | "advanced" | "senior";

export interface InterviewGenerateRequest {
  technology: InterviewTechnology;
  difficulty: InterviewDifficulty;
  num_questions?: number;
  topic?: string | null;
  model?: string | null;
}

export interface InterviewQuestionItem {
  question: string;
  difficulty: string;
  expected_focus_points: string[];
  hint: string | null;
}

export interface InterviewGenerateResponse {
  success: boolean;
  technology: InterviewTechnology;
  difficulty: InterviewDifficulty;
  questions: InterviewQuestionItem[];
  model: string;
  usage: UsageInfo | null;
  usage_is_estimated: boolean;
}

export interface InterviewEvaluateRequest {
  technology: InterviewTechnology;
  difficulty: InterviewDifficulty;
  question: string;
  candidate_answer: string;
  model?: string | null;
}

export interface RubricBreakdown {
  technical_accuracy: number;
  completeness: number;
  clarity_and_structure: number;
  practical_depth: number;
}

export interface InterviewEvaluateResponse {
  success: boolean;
  technology: InterviewTechnology;
  difficulty: InterviewDifficulty;
  rubric: RubricBreakdown;
  overall_score: number;
  verdict: string;
  strengths: string[];
  weaknesses: string[];
  improvement_suggestions: string[];
  model_answer: string;
  model: string;
  usage: UsageInfo | null;
  usage_is_estimated: boolean;
}

// ---- Data Extractor ----
export interface ExtractionParseRequest {
  text: string;
  fields?: string[] | null;
  model?: string | null;
}

export interface ExtractedEntities {
  names: string[];
  emails: string[];
  phone_numbers: string[];
  dates: string[];
  amounts: string[];
  organizations: string[];
  tasks: string[];
  important_entities: string[];
  uncertainties: string[];
}

export interface ExtractionParseResponse {
  success: boolean;
  data: ExtractedEntities;
  model: string;
  usage: UsageInfo | null;
  usage_is_estimated: boolean;
}

// ---- RAG Knowledge Base ----
export interface KnowledgeDocumentItem {
  id: string;
  owner_id: string;
  filename: string;
  content_type: string;
  file_size_bytes: number;
  chunk_count: number;
  embedding_model: string;
  created_at: string;
}

export interface RagIngestResponse {
  success: boolean;
  document: KnowledgeDocumentItem;
  vector_store_mode: string;
  message: string;
}

export interface RagDocumentListResponse {
  success: boolean;
  count: number;
  vector_store_mode: string;
  documents: KnowledgeDocumentItem[];
}

export interface RagDeleteResponse {
  success: boolean;
  deleted_document_id: string;
  message: string;
}

export interface RagQueryRequest {
  question: string;
  top_k?: number;
  document_ids?: string[] | null;
  model?: string | null;
  temperature?: number | null;
}

export interface RagSourceCitation {
  document_id: string;
  filename: string;
  chunk_index: number;
  page: number | null;
  score: number;
  excerpt: string;
}

export interface RagQueryResponse {
  success: boolean;
  question: string;
  answer: string;
  sources: RagSourceCitation[];
  retrieved_chunks: number;
  model: string;
  embedding_model: string;
  vector_store_mode: string;
  usage: UsageInfo | null;
  usage_is_estimated: boolean;
}
