import { loadPreferences } from "@/lib/storage";
import type { ApiErrorPayload } from "@/types/api";

// In-memory only auth token — never persisted to localStorage/sessionStorage.
let runtimeAuthToken = "";

export function setRuntimeAuthToken(token: string): void {
  runtimeAuthToken = token.trim();
}

export function getRuntimeAuthToken(): string {
  return runtimeAuthToken;
}

export class ApiClientError extends Error {
  status: number;
  code: string;
  details: unknown;

  constructor(message: string, status = 500, code = "API_ERROR", details: unknown = null) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export function getApiBaseUrl(): string {
  const configured = process.env.NEXT_PUBLIC_API_BASE_URL?.trim();
  if (!configured) {
    throw new ApiClientError(
      "NEXT_PUBLIC_API_BASE_URL is not configured. Add it to frontend/.env.local.",
      0,
      "MISSING_API_BASE_URL"
    );
  }
  return configured.replace(/\/+$/, "");
}

export function buildAuthHeaders(): Record<string, string> {
  const prefs = loadPreferences();
  const headers: Record<string, string> = {};
  if (prefs.userId) {
    headers["X-User-ID"] = prefs.userId;
  }
  if (runtimeAuthToken) {
    headers["Authorization"] = `Bearer ${runtimeAuthToken}`;
  }
  return headers;
}

interface RequestOptions {
  method?: "GET" | "POST" | "PATCH" | "DELETE";
  body?: unknown;
  signal?: AbortSignal;
  headers?: Record<string, string>;
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const baseUrl = getApiBaseUrl();
  const url = `${baseUrl}${path.startsWith("/") ? path : `/${path}`}`;
  const { method = "GET", body, signal, headers = {} } = options;

  let response: Response;
  try {
    response = await fetch(url, {
      method,
      headers: {
        "Content-Type": "application/json",
        ...buildAuthHeaders(),
        ...headers,
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal,
      cache: "no-store",
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiClientError("Request was cancelled.", 0, "ABORTED");
    }
    throw new ApiClientError(
      `Unable to reach backend at ${baseUrl}. Ensure the FastAPI server is running and CORS allows this origin.`,
      0,
      "NETWORK_ERROR"
    );
  }

  let data: unknown = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    data = await response.json();
  }

  if (!response.ok) {
    const errPayload = data as ApiErrorPayload | null;
    if (errPayload?.error) {
      throw new ApiClientError(
        errPayload.error.message || `Request failed with status ${response.status}.`,
        response.status,
        errPayload.error.code || `HTTP_${response.status}`,
        errPayload.error.details
      );
    }
    throw new ApiClientError(
      `Request failed with HTTP ${response.status}.`,
      response.status,
      `HTTP_${response.status}`
    );
  }

  return data as T;
}

export async function apiUploadRequest<T>(path: string, formData: FormData): Promise<T> {
  const baseUrl = getApiBaseUrl();
  const url = `${baseUrl}${path.startsWith("/") ? path : `/${path}`}`;

  let response: Response;
  try {
    response = await fetch(url, {
      method: "POST",
      headers: {
        // Let browser set multipart boundary Content-Type automatically
        ...buildAuthHeaders(),
      },
      body: formData,
      cache: "no-store",
    });
  } catch {
    throw new ApiClientError(
      `Unable to reach upload endpoint at ${baseUrl}. Ensure the FastAPI server is running.`,
      0,
      "NETWORK_ERROR"
    );
  }

  let data: unknown = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    data = await response.json();
  }

  if (!response.ok) {
    const errPayload = data as ApiErrorPayload | null;
    if (errPayload?.error) {
      throw new ApiClientError(
        errPayload.error.message || `Upload failed with status ${response.status}.`,
        response.status,
        errPayload.error.code || `HTTP_${response.status}`,
        errPayload.error.details
      );
    }
    throw new ApiClientError(`Upload failed with HTTP ${response.status}.`, response.status);
  }

  return data as T;
}

export interface SseEventMessage {
  event: string;
  data: Record<string, unknown>;
}

export async function streamSseRequest(
  path: string,
  body: unknown,
  onEvent: (msg: SseEventMessage) => void,
  signal?: AbortSignal
): Promise<void> {
  const baseUrl = getApiBaseUrl();
  const url = `${baseUrl}${path.startsWith("/") ? path : `/${path}`}`;

  let response: Response;
  try {
    response = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "text/event-stream",
        ...buildAuthHeaders(),
      },
      body: JSON.stringify(body),
      signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiClientError("Stream cancelled.", 0, "ABORTED");
    }
    throw new ApiClientError(
      `Unable to reach streaming endpoint at ${baseUrl}.`,
      0,
      "NETWORK_ERROR"
    );
  }

  if (!response.ok) {
    let message = `Streaming request failed with HTTP ${response.status}.`;
    let code = `HTTP_${response.status}`;
    try {
      const payload = (await response.json()) as ApiErrorPayload;
      if (payload?.error?.message) {
        message = payload.error.message;
        code = payload.error.code || code;
      }
    } catch {
      // ignore non-json error body
    }
    throw new ApiClientError(message, response.status, code);
  }

  if (!response.body) {
    throw new ApiClientError("Streaming response body is empty.", 500, "EMPTY_STREAM");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  const flushBlock = (block: string) => {
    const lines = block.split("\n");
    let eventName = "message";
    const dataLines: string[] = [];
    for (const line of lines) {
      if (line.startsWith("event:")) {
        eventName = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        dataLines.push(line.slice(5).trim());
      }
    }
    if (dataLines.length === 0) return;
    try {
      const parsed = JSON.parse(dataLines.join("\n")) as Record<string, unknown>;
      onEvent({ event: eventName, data: parsed });
    } catch {
      onEvent({ event: eventName, data: { raw: dataLines.join("\n") } });
    }
  };

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() ?? "";
    for (const block of blocks) {
      if (block.trim()) flushBlock(block);
    }
  }
  if (buffer.trim()) flushBlock(buffer);
}
