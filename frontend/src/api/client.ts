/**
 * Axios Client gọi Backend FastAPI
 */

import axios from "axios";
import type {
  ChatSessionDetail,
  ChatSessionSummary,
  ClauseLookupResponse,
  ExpertConfigInfo,
  IngestStatusReport,
  LegalClause,
  LegalDocument,
  LegalDocumentDetail,
  SearchResponse,
} from "../types/legal";

const API_BASE_URL =
  (import.meta as unknown as { env?: Record<string, string> }).env
    ?.VITE_API_BASE_URL || "/api";

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 120000,
  headers: {
    "Content-Type": "application/json",
  },
});

/**
 * 1. Hybrid Search chuẩn CSDL Quốc gia vbpl.vn + AI BAAI/bge-m3 RRF
 */
export async function searchLegalClauses(params: {
  q: string;
  doc_type?: string;
  issuing_body?: string;
  status?: string;
  field_sector?: string;
  db_level?: "all" | "central" | "local";
  province?: string;
  issued_from?: string;
  issued_to?: string;
  effective_from?: string;
  effective_to?: string;
  expired_from?: string;
  expired_to?: string;
  search_in?: "all" | "content" | "title" | "doc_number";
  match_mode?: "contains_words" | "exact_phrase" | "ai_hybrid";
  sort_by?: "relevance" | "issued_desc" | "issued_asc" | "effective_desc";
  limit?: number;
}): Promise<SearchResponse> {
  const response = await apiClient.get<SearchResponse>("/search", {
    params: {
      q: params.q,
      doc_type:
        params.doc_type && params.doc_type !== "ALL"
          ? params.doc_type
          : undefined,
      issuing_body:
        params.issuing_body && params.issuing_body !== "ALL"
          ? params.issuing_body
          : undefined,
      status:
        params.status && params.status !== "ALL" ? params.status : undefined,
      field_sector:
        params.field_sector && params.field_sector !== "ALL"
          ? params.field_sector
          : undefined,
      db_level:
        params.db_level && params.db_level !== "all"
          ? params.db_level
          : undefined,
      province: params.province || undefined,
      issued_from: params.issued_from || undefined,
      issued_to: params.issued_to || undefined,
      effective_from: params.effective_from || undefined,
      effective_to: params.effective_to || undefined,
      expired_from: params.expired_from || undefined,
      expired_to: params.expired_to || undefined,
      search_in: params.search_in ?? "all",
      match_mode: params.match_mode ?? "contains_words",
      sort_by: params.sort_by ?? "relevance",
      limit: params.limit ?? 80,
    },
  });
  return response.data;
}

/**
 * 2. Lấy danh sách văn bản quy phạm pháp luật
 */
export async function fetchDocuments(
  docType?: string,
  limit?: number
): Promise<LegalDocument[]> {
  const response = await apiClient.get<LegalDocument[]>("/documents", {
    params: {
      doc_type: docType && docType !== "ALL" ? docType : undefined,
      limit: limit && limit > 0 ? limit : undefined,
    },
  });
  return response.data;
}

/**
 * 3. Lấy cấu trúc toàn văn Chương -> Điều -> Khoản của một văn bản
 */
export async function fetchDocumentDetail(
  docId: number
): Promise<LegalDocumentDetail> {
  const response = await apiClient.get<LegalDocumentDetail>(
    `/documents/${docId}`
  );
  return response.data;
}

/**
 * 4. Tra cứu điều khoản được dẫn chiếu chéo (phục vụ Tooltip / Popover khi click/hover .legal-ref)
 */
export async function lookupReferencedClause(params: {
  doc_number: string;
  article: number;
  clause?: number | null;
}): Promise<ClauseLookupResponse> {
  const response = await apiClient.get<ClauseLookupResponse>(
    "/clauses/lookup",
    {
      params: {
        doc_number: params.doc_number,
        article: params.article,
        clause: params.clause || undefined,
      },
    }
  );
  return response.data;
}

/**
 * 5. Lấy báo cáo tiến độ nạp dữ liệu tự động và thống kê kho văn bản
 */
export async function fetchIngestStatus(): Promise<IngestStatusReport> {
  const response = await apiClient.get<IngestStatusReport>("/ingest/status");
  return response.data;
}

/**
 * 11. Kích hoạt quét và nạp thêm văn bản ngay lập tức
 */
export async function triggerImmediateIngest(
  maxDocs: number = 30
): Promise<{ status: string; message: string }> {
  const response = await apiClient.post<{ status: string; message: string }>(
    "/ingest/trigger",
    null,
    { params: { max_docs: maxDocs } }
  );
  return response.data;
}

/**
 * 11b. Kích hoạt Nạp Siêu Tốc 2 Pha (Turbo Bulk Ingest):
 * Tải song song đa luồng toàn văn Luật, Nghị định xử phạt VPHC & văn bản mới, ghi hàng loạt vào DB.
 */
export async function triggerTurboIngest(
  maxDocs: number = 150,
  priorityPenalties: boolean = true
): Promise<{ status: string; message: string }> {
  const response = await apiClient.post<{ status: string; message: string }>(
    "/ingest/turbo",
    null,
    {
      params: {
        max_docs: maxDocs,
        priority_penalties: priorityPenalties,
      },
    }
  );
  return response.data;
}

/**
 * 11c. Lấy danh sách gọn nhẹ các điều khoản có lịch sử sửa đổi cho DiffViewer (tránh tải nặng toàn bộ kho)
 */
export async function fetchDiffPresetClauses(
  limit: number = 120
): Promise<LegalClause[]> {
  const response = await apiClient.get<LegalClause[]>("/clauses/diff-presets", {
    params: { limit },
  });
  return response.data;
}

export async function fetchDiffHistoryDocIds(): Promise<{
  document_ids: number[];
  total_docs: number;
  total_clauses: number;
}> {
  const response = await apiClient.get<{
    document_ids: number[];
    total_docs: number;
    total_clauses: number;
  }>("/documents/diff-history-ids");
  return response.data;
}

/**
 * 12. Thay đổi số phút của chu kỳ tự động nạp dữ liệu (ví dụ: 1 phút, 2 phút, 5 phút, 15 phút, 30 phút)
 */
export async function updateIngestInterval(
  minutes: number
): Promise<{
  status: string;
  interval_minutes: number;
  next_sync_at: string;
  message: string;
}> {
  const response = await apiClient.post<{
    status: string;
    interval_minutes: number;
    next_sync_at: string;
    message: string;
  }>("/ingest/interval", null, { params: { minutes } });
  return response.data;
}

export async function updateIngestBatchSize(
  batchSize: number
): Promise<{
  status: string;
  batch_size: number;
  message: string;
}> {
  const response = await apiClient.post<{
    status: string;
    batch_size: number;
    message: string;
  }>("/ingest/batch-size", null, { params: { batch_size: batchSize } });
  return response.data;
}

/**
 * 9. Hệ thống Chatbox Tư vấn Pháp luật AI (PostgreSQL RAG + Gemini) & Chat Trực tiếp với Chuyên gia
 */
export async function fetchVisitorChatSession(
  sessionId: string,
  markRead: boolean = true
): Promise<ChatSessionDetail> {
  const response = await apiClient.get<ChatSessionDetail>(
    `/chat/session/${encodeURIComponent(sessionId)}`,
    { params: { mark_read: markRead } }
  );
  return response.data;
}

export async function sendVisitorChatMessage(payload: {
  session_id: string;
  message: string;
  visitor_name?: string;
  visitor_contact?: string;
}): Promise<ChatSessionDetail> {
  const response = await apiClient.post<ChatSessionDetail>(
    "/chat/message",
    payload
  );
  return response.data;
}

export async function requestExpertHandover(payload: {
  session_id: string;
  action: "request_expert" | "return_to_ai";
  visitor_name?: string;
  visitor_contact?: string;
  note?: string;
}): Promise<ChatSessionDetail> {
  const response = await apiClient.post<ChatSessionDetail>(
    "/chat/handover",
    payload
  );
  return response.data;
}

export async function loginExpertConsole(password: string): Promise<{
  authenticated: boolean;
  token: string;
  ai_ready: boolean;
  masked_api_key: string;
  gemini_model: string;
  default_lawyer_name: string;
}> {
  const response = await apiClient.post<{
    authenticated: boolean;
    token: string;
    ai_ready: boolean;
    masked_api_key: string;
    gemini_model: string;
    default_lawyer_name: string;
  }>("/chat/expert/login", { password });
  return response.data;
}

export async function fetchExpertConfig(
  token: string
): Promise<ExpertConfigInfo> {
  const response = await apiClient.get<ExpertConfigInfo>(
    "/chat/expert/config",
    {
      headers: { "X-Expert-Token": token },
    }
  );
  return response.data;
}

export async function updateExpertConfig(
  token: string,
  payload: {
    gemini_api_key?: string;
    gemini_model?: string;
    default_lawyer_name?: string;
    new_expert_password?: string;
  }
): Promise<{
  status: string;
  token: string;
  ai_ready: boolean;
  masked_api_key: string;
  gemini_model: string;
  default_lawyer_name: string;
  resolved_top_model: string;
  message: string;
}> {
  const response = await apiClient.post("/chat/expert/config", payload, {
    headers: { "X-Expert-Token": token },
  });
  return response.data;
}

export async function fetchExpertSessions(
  token: string,
  filterMode: "all" | "needs_expert" | "ai" = "all"
): Promise<ChatSessionSummary[]> {
  const response = await apiClient.get<ChatSessionSummary[]>(
    "/chat/expert/sessions",
    {
      params: { filter_mode: filterMode },
      headers: { "X-Expert-Token": token },
    }
  );
  return response.data;
}

export async function fetchExpertSessionDetail(
  token: string,
  sessionId: string
): Promise<ChatSessionDetail> {
  const response = await apiClient.get<ChatSessionDetail>(
    `/chat/expert/session/${encodeURIComponent(sessionId)}`,
    {
      headers: { "X-Expert-Token": token },
    }
  );
  return response.data;
}

export async function sendExpertDirectReply(
  token: string,
  payload: { session_id: string; message: string; lawyer_name?: string }
): Promise<ChatSessionDetail> {
  const response = await apiClient.post<ChatSessionDetail>(
    "/chat/expert/reply",
    payload,
    {
      headers: { "X-Expert-Token": token },
    }
  );
  return response.data;
}

export async function renameExpertSession(
  token: string,
  payload: {
    session_id: string;
    visitor_name?: string;
    visitor_contact?: string;
    assigned_lawyer_name?: string;
  }
): Promise<ChatSessionDetail> {
  const response = await apiClient.post<ChatSessionDetail>(
    "/chat/expert/session/rename",
    payload,
    {
      headers: { "X-Expert-Token": token },
    }
  );
  return response.data;
}

export async function switchSessionModeByExpert(
  token: string,
  payload: {
    session_id: string;
    mode: "ai" | "waiting_expert" | "expert_active";
    lawyer_name?: string;
  }
): Promise<ChatSessionDetail> {
  const response = await apiClient.post<ChatSessionDetail>(
    "/chat/expert/mode",
    payload,
    {
      headers: { "X-Expert-Token": token },
    }
  );
  return response.data;
}
