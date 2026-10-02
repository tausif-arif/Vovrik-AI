/**
 * Dashboard API layer. Feature-local; the screens never call `apiFetch` directly
 * (RULES.frontend 19).
 *
 * Types mirror the backend response bodies exactly. They live here rather than in a
 * shared `types/` folder because no other feature consumes them.
 */
import { apiFetch } from "../../../shared/api/client";

export type Overview = {
  conversations: number;
  messages: number;
  documents: number;
  chunks: number;
  indexed_chunks: number;
  content_gaps: number;
  api_keys: number;
  domains: number;
  tokens: number;
  cost_usd: number;
};

export type Conversation = {
  id: string;
  /** Short prefix of the salted visitor fingerprint, never the raw IP. */
  visitor: string | null;
  channel: string;
  locale: string;
  state: Record<string, unknown>;
  feedback_state: string;
  messages: number;
  last_activity_at: string | null;
  created_at: string;
};

export type Message = {
  seq: number;
  role: string;
  content: string;
  created_at: string;
  trace: {
    id: string;
    model: string | null;
    status: string;
    input_tokens: number;
    output_tokens: number;
    cost_usd: number;
    latency_ms: number | null;
    ttfb_ms: number | null;
    zero_result: boolean;
  } | null;
};

export type Document = {
  id: string;
  title: string;
  source_type: string;
  status: string;
  checksum: string;
  chunks: number;
  indexed: number;
  created_at: string;
};

export type Chunk = {
  id: string;
  document_id: string;
  ordinal: number;
  content: string;
  embedding_state: string;
  embedding_version: number | null;
  token_count: number | null;
};

export type ContentGap = {
  id: string;
  query: string;
  occurrences: number;
  last_seen_at: string;
  asked_question: boolean;
};

export type UsageRecord = {
  id: string;
  conversation_id: string | null;
  provider: string;
  model: string;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
  latency_ms: number | null;
  created_at: string;
};

export type ApiKey = {
  id: string;
  label: string;
  prefix: string;
  key_type: string;
  scopes: string[];
  /** Active, not revoked and not expired — the server's own composite check. */
  usable: boolean;
  is_active: boolean;
  expires_at: string | null;
  last_used_at: string | null;
  created_at: string;
  /**
   * A key is not bound to one origin; any origin on the tenant's allowlist may
   * present it, so the dashboard shows the whole list rather than implying a
   * constraint the schema does not have.
   */
  allowed_origins: string[];
};

export const fetchOverview = () => apiFetch<Overview>("/v1/admin/overview");
export const fetchConversations = () =>
  apiFetch<Conversation[]>("/v1/admin/conversations");
export const fetchMessages = (conversationId: string) =>
  apiFetch<Message[]>(`/v1/admin/conversations/${conversationId}/messages`);
export const fetchKnowledge = () => apiFetch<Document[]>("/v1/admin/knowledge");
export const fetchChunks = (documentId?: string) =>
  apiFetch<Chunk[]>(
    `/v1/admin/knowledge/chunks${documentId ? `?document_id=${documentId}` : ""}`,
  );
export const fetchContentGaps = () => apiFetch<ContentGap[]>("/v1/admin/content-gaps");
export const fetchUsage = () => apiFetch<UsageRecord[]>("/v1/admin/usage");
export const fetchApiKeys = () => apiFetch<ApiKey[]>("/v1/admin/api-keys");

// --- catalog & domains ---
export type CatalogItem = {
  id: string;
  entity_type: string;
  name: string;
  headline: string | null;
  description: string | null;
  tags: string[];
  price_state: string;
  availability_state: string;
  status: string;
  is_published: boolean;
};

export type TenantDomain = {
  id: string;
  origin: string;
  is_widget_origin: boolean;
  is_admin_origin: boolean;
  created_at: string;
};

export const fetchCatalog = () => apiFetch<CatalogItem[]>("/v1/admin/catalog");
export const fetchDomains = () => apiFetch<TenantDomain[]>("/v1/admin/domains");

// Domain write operations — POST /v1/admin/domains, DELETE /v1/admin/domains/{id}
export const addDomain = (origin: string) =>
  apiFetch<TenantDomain>("/v1/admin/domains", {
    method: "POST",
    body: { origin, is_widget_origin: true, is_admin_origin: false },
  });

export const removeDomain = (domainId: string) =>
  apiFetch<void>(`/v1/admin/domains/${domainId}`, { method: "DELETE" });

// Catalog types — matches CatalogItemView from schemas/imports.py
export type CatalogItemDetail = CatalogItem & {
  slug: string;
  external_ref: string | null;
  price_min: number | null;
  price_max: number | null;
  currency: string | null;
  attributes: Record<string, unknown>;
  location: Record<string, unknown>;
  contact: Record<string, unknown>;
  embedding_state: string;
  updated_at: string | null;
};

export type CatalogItemWrite = {
  entity_type: string;
  name: string;
  headline?: string;
  description?: string;
  tags?: string[];
  price_min?: number | null;
  price_max?: number | null;
  currency?: string;
  availability_state?: "available" | "limited" | "unavailable" | "unknown";
  is_published?: boolean;
};

// Catalog write operations
export const createCatalogItem = (payload: CatalogItemWrite) =>
  apiFetch<CatalogItemDetail>("/v1/admin/catalog", { method: "POST", body: payload });

export const updateCatalogItem = (itemId: string, payload: Partial<CatalogItemWrite>) =>
  apiFetch<CatalogItemDetail>(`/v1/admin/catalog/${itemId}`, { method: "PUT", body: payload });

export const deleteCatalogItem = (itemId: string) =>
  apiFetch<void>(`/v1/admin/catalog/${itemId}`, { method: "DELETE" });

// Leads — GET /v1/admin/leads
export type Lead = {
  id: string;
  lead_type: string;
  status: string;
  contact_name: string | null;
  contact_phone: string | null;
  contact_email: string | null;
  notes: string | null;
  created_at: string;
};

export const fetchLeads = () => apiFetch<Lead[]>("/v1/admin/leads");

// Feedback — GET /v1/admin/feedback
export type Feedback = {
  id: string;
  rating: number | null;
  tags: string[];
  comment: string | null;
  review_status: string;
  created_at: string;
};

export const fetchFeedback = () => apiFetch<Feedback[]>("/v1/admin/feedback");

// CSV import wizard — 3 steps
// Step 1: upload file, get proposed mapping back
export type ColumnMappingEntry = { field: string; confidence?: number };
export type ImportMapping = {
  entity_type: string | null;
  columns: Record<string, ColumnMappingEntry>;
};
export type ImportField = { field: string; label: string };
export type UploadResponse = {
  job_id: string;
  headers: string[];
  sample_rows: Record<string, string>[];
  mapping: ImportMapping;
  entity_type: string;
  total_rows: number;
  created_estimate: number;
  updated_estimate: number;
  samples: Record<string, unknown>[];
  warnings: string[];
  rejected: { line: string; reason: string }[];
  importable_fields: ImportField[];
};

export async function uploadImportFile(
  file: File,
  entityType?: string,
): Promise<UploadResponse> {
  // multipart/form-data — cannot use apiFetch which sets Content-Type: application/json
  const { getSession } = await import("../../../shared/api/client");
  const session = getSession();
  const form = new FormData();
  form.append("file", file);
  if (entityType) form.append("entity_type", entityType);
  form.append("use_assistant", "true");

  const headers: Record<string, string> = {};
  if (session) headers["Authorization"] = `Bearer ${session.accessToken}`;

  const response = await fetch("/v1/admin/catalog/import/upload", {
    method: "POST",
    headers,
    credentials: "include",
    body: form,
  });
  if (!response.ok) {
    const text = await response.text();
    let detail = `Upload failed (${response.status})`;
    try { detail = JSON.parse(text).detail ?? detail; } catch { /* ignore */ }
    throw new Error(detail);
  }
  return response.json() as Promise<UploadResponse>;
}

// Step 2: preview with corrected mapping
export type ImportPreview = {
  job_id: string;
  entity_type: string;
  mapping: ImportMapping;
  total_rows: number;
  created_estimate: number;
  updated_estimate: number;
  samples: Record<string, unknown>[];
  warnings: string[];
  rejected: { line: string; reason: string }[];
};

export const previewImport = (jobId: string, mapping: ImportMapping) =>
  apiFetch<ImportPreview>(`/v1/admin/catalog/import/${jobId}/preview`, {
    method: "POST",
    body: { mapping },
  });

// Step 3: confirm and write rows
export type ImportResult = {
  job_id: string;
  created: number;
  updated: number;
  rejected: number;
  tagged: number;
  warnings: string[];
  rejected_samples: { line: string; reason: string }[];
  searchable: boolean;
};

export const confirmImport = (jobId: string) =>
  apiFetch<ImportResult>(`/v1/admin/catalog/import/${jobId}/confirm`, { method: "POST" });

export type ImportJob = {
  id: string;
  source_type: string;
  filename: string | null;
  status: string;
  entity_type: string | null;
  total_rows: number | null;
  processed_rows: number | null;
  created_rows: number | null;
  updated_rows: number | null;
  rejected_rows: number | null;
  error: string | null;
  created_at: string;
};

export const fetchImportJobs = () => apiFetch<ImportJob[]>("/v1/admin/catalog/import");

// --- agent configuration -----------------------------------------------------

/** A way for a visitor to reach a human. Rendered as a button by the widget. */
export type AgentAction = {
  id: string;
  label: string;
  /**
   * Same vocabulary the widget renders. A WhatsApp button is `link` with a wa.me
   * value, which is why there is no separate "whatsapp" kind.
   */
  kind: "phone" | "email" | "form" | "link";
  value: string;
};

/**
 * Everything a client can configure about their agent, in one object.
 *
 * Sentences and chips are config, never code (app.md L76): the greeting and the
 * starter chips belong to the tenant, so onboarding a new client is a form, not a
 * deploy.
 */
export type AgentSettings = {
  business_name?: string;
  greeting?: string;
  tone?: string;
  languages?: string[];
  placeholder?: string;
  chips?: any[];
  actions?: AgentAction[];
  blocks?: any[];
  brand_color?: string;
};

export type AgentConfig = {
  tenant_name: string;
  vertical_pack: string | null;
  settings: AgentSettings;
  indexed_chunks: number;
  widget_keys: number;
  /** False while the go-live checklist still has open items. */
  ready: boolean;
  /** Human sentences, not field names, so the UI can render them verbatim. */
  missing: string[];
};

/** The plaintext key is returned exactly once, at creation. */
export type CreatedKey = {
  id: string;
  label: string;
  key_type: string;
  prefix: string;
  key: string;
  allowed_origins: string[];
};

export type IngestResult = {
  id: string;
  title: string;
  created: boolean;
  chunks_indexed: number;
  note: string;
};

/** One turn. This is the row you judge agent quality from. */
export type Trace = {
  id: string;
  conversation_id: string | null;
  user_message: string | null;
  response: string | null;
  status: string;
  provider: string;
  model: string | null;
  latency_ms_total: number | null;
  ttfb_ms: number | null;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
  /** True when retrieval found nothing: the content-gaps signal. */
  zero_result: boolean;
  retrieval_hits: number;
  understanding: Record<string, unknown> | null;
  error_code: string | null;
  created_at: string;
};

export type ToolCall = {
  id: string;
  step: number;
  tool: string;
  arguments: Record<string, unknown>;
  result_count: number | null;
  result_ids: string[];
  ok: boolean;
  error_code: string | null;
  latency_ms: number | null;
  tokens: number;
  cost_usd: number;
};

export type TraceDetail = Trace & {
  models: Record<string, string>;
  prompt_version_ids: string[];
  pack_version: number | null;
  error_message: string | null;
  tool_calls: ToolCall[];
};

export const fetchAgent = () => apiFetch<AgentConfig>("/v1/admin/agent");

export const saveAgent = (settings: AgentSettings) =>
  apiFetch<{ settings: AgentSettings }>("/v1/admin/agent", {
    method: "PUT",
    body: settings,
  });

export const createApiKey = (label: string, keyType: "widget_public" | "server") =>
  apiFetch<CreatedKey>("/v1/admin/api-keys", {
    method: "POST",
    body: { label, key_type: keyType },
  });

export const revokeApiKey = (keyId: string) =>
  apiFetch<void>(`/v1/admin/api-keys/${keyId}/revoke`, { method: "POST" });

export const uploadDocument = (title: string, text: string) =>
  apiFetch<IngestResult>("/v1/admin/knowledge", {
    method: "POST",
    body: { title, text },
  });

export const deleteDocument = (documentId: string) =>
  apiFetch<void>(`/v1/admin/knowledge/${documentId}`, { method: "DELETE" });

export const fetchTraces = (status?: string) =>
  apiFetch<Trace[]>(`/v1/admin/traces${status ? `?status=${status}` : ""}`);

export const fetchTrace = (traceId: string) =>
  apiFetch<TraceDetail>(`/v1/admin/traces/${traceId}`);
