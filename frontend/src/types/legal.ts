/**
 * TypeScript Interfaces cho Nền tảng Tra cứu và Nghiên cứu Văn bản Pháp luật Thông minh
 */

export type NavigationTab = "search" | "reader" | "amendments";

export interface LegalDocument {
  id: number;
  doc_number: string;
  title: string;
  doc_type: string;
  field_sector?: string | null;
  issuing_body: string;
  signer_name?: string | null;
  signer_title?: string | null;
  issued_date: string;
  effective_date: string;
  expiration_date?: string | null;
  gazette_number?: string | null;
  gazette_date?: string | null;
  status: string;
  replaced_documents?: string[];
  related_documents?: string[];
  source_url?: string | null;
  summary?: string | null;
  clause_count: number;
}

export interface LegalClause {
  id: number;
  document_id: number;
  doc_number: string;
  doc_title: string;
  chapter_number?: string | null;
  chapter_title?: string | null;
  article_number: number;
  article_title: string;
  clause_number: number;
  content_raw: string;
  content_html: string;
  previous_version_text?: string | null;
}

export interface ArticleNode {
  article_number: number;
  article_title: string;
  chapter_number?: string | null;
  chapter_title?: string | null;
  clauses: LegalClause[];
}

export interface ChapterNode {
  chapter_number: string;
  chapter_title: string;
  articles: ArticleNode[];
}

export interface LegalDocumentDetail {
  document: LegalDocument;
  chapters: ChapterNode[];
  flat_clauses: LegalClause[];
}

export interface ClauseLookupResponse {
  found: boolean;
  doc_number: string;
  doc_title?: string | null;
  doc_status?: string | null;
  article_number: number;
  article_title?: string | null;
  clause_number?: number | null;
  clauses: LegalClause[];
  message?: string | null;
}

export interface SearchResultItem {
  clause_id: number;
  document_id: number;
  doc_number: string;
  doc_title: string;
  doc_type: string;
  field_sector?: string | null;
  issuing_body?: string | null;
  signer_name?: string | null;
  signer_title?: string | null;
  status: string;
  issued_date?: string | null;
  effective_date: string;
  expiration_date?: string | null;
  gazette_number?: string | null;
  source_url?: string | null;
  doc_summary?: string | null;
  replaced_documents?: string[];
  related_documents?: string[];
  chapter_number?: string | null;
  chapter_title?: string | null;
  article_number: number;
  article_title: string;
  clause_number: number;
  content_raw: string;
  content_html: string;
  previous_version_text?: string | null;
  vector_similarity: number;
  fts_score: number;
  rrf_score: number;
  match_type: "hybrid" | "semantic" | "keyword";
}

export interface SearchResponse {
  query: string;
  doc_type_filter?: string | null;
  issuing_body_filter?: string | null;
  total: number;
  results: SearchResultItem[];
}

export interface WorkspaceNote {
  id: number;
  user_id: number;
  clause_id?: number | null;
  doc_number: string;
  article_label: string;
  clause_excerpt: string;
  user_note: string;
  tags: string[];
  created_at: string;
  updated_at: string;
}

export interface WorkspaceNoteCreatePayload {
  clause_id?: number | null;
  doc_number: string;
  article_label: string;
  clause_excerpt: string;
  user_note: string;
  tags: string[];
}

export interface IngestStatusReport {
  scheduler_active: boolean;
  interval_minutes: number;
  batch_size?: number;
  is_syncing: boolean;
  current_step: string;
  last_sync_at: string | null;
  next_sync_at: string | null;
  cycles_completed: number;
  last_batch_docs: number;
  last_batch_clauses: number;
  current_vbpl_page: number;
  total_target_pages: number;
  documents_in_db: number;
  total_target_documents: number;
  progress_percent: number;
  clauses_in_db: number;
  embedded_clauses_in_db: number;
  documents_by_type: Array<{ doc_type: string; count: number }>;
  recent_logs: string[];
}
