import React, { useEffect, useState } from "react";
import {
  Scale,
  Search,
  BookOpen,
  FileDiff,
  X,
  CheckCircle2,
  Database,
  RefreshCw,
  Clock,
  Activity,
  Zap,
  Loader2,
  Sun,
  Moon,
  MessageSquareText,
} from "lucide-react";
import {
  fetchDiffPresetClauses,
  fetchDocuments,
  fetchIngestStatus,
  triggerImmediateIngest,
  triggerTurboIngest,
  updateIngestBatchSize,
  updateIngestInterval,
} from "./api/client";
import { SearchBar } from "./components/SearchBar";
import { DocumentReader } from "./components/DocumentReader";
import { DiffViewer } from "./components/DiffViewer";
import { ChatAssistant } from "./components/ChatAssistant";
import type {
  IngestStatusReport,
  LegalClause,
  LegalDocument,
  NavigationTab,
  SearchResultItem,
} from "./types/legal";

export const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState<NavigationTab>("search");
  const [theme, setTheme] = useState<"light" | "dark">(() => {
    const saved = window.localStorage.getItem("smart_legal_theme");
    if (saved === "dark" || saved === "light") return saved;
    return "light";
  });
  const [documents, setDocuments] = useState<LegalDocument[]>([]);
  const [initialDocsLoading, setInitialDocsLoading] = useState<boolean>(true);
  const lastLoadedDocsCountRef = React.useRef<number>(0);
  const [allClauses, setAllClauses] = useState<LegalClause[]>([]);
  const [selectedDocId, setSelectedDocId] = useState<number | null>(null);
  const [highlightedArticle, setHighlightedArticle] = useState<number | null>(
    null
  );
  const [highlightedClause, setHighlightedClause] = useState<number | null>(
    null
  );

  useEffect(() => {
    const root = document.documentElement;
    if (theme === "dark") {
      root.classList.add("theme-dark");
      root.classList.remove("theme-light");
    } else {
      root.classList.add("theme-light");
      root.classList.remove("theme-dark");
    }
    window.localStorage.setItem("smart_legal_theme", theme);
  }, [theme]);

  const [diffInitialClause, setDiffInitialClause] =
    useState<LegalClause | null>(null);
  const [toastMessage, setToastMessage] = useState<string | null>(null);
  const [chatOpen, setChatOpen] = useState<boolean>(false);

  const [ingestModalOpen, setIngestModalOpen] = useState<boolean>(false);
  const [ingestStatus, setIngestStatus] = useState<IngestStatusReport | null>(
    null
  );
  const [triggeringIngest, setTriggeringIngest] = useState<boolean>(false);
  const [turboBatchSize, setTurboBatchSize] = useState<number>(() => {
    if (typeof window !== "undefined") {
      const saved = Number(
        window.localStorage.getItem("smart_legal_turbo_batch_size")
      );
      if (Number.isFinite(saved) && saved >= 20) return saved;
    }
    return 150;
  });

  const refreshIngestStatus = async () => {
    try {
      const status = await fetchIngestStatus();
      setIngestStatus(status);
    } catch (err) {
      console.error("Không thể tải tiến độ nạp dữ liệu:", err);
    }
  };

  const showToast = (msg: string) => {
    setToastMessage(msg);
    window.setTimeout(() => {
      setToastMessage((prev) => (prev === msg ? null : prev));
    }, 3500);
  };

  useEffect(() => {
    let cancelled = false;

    const initDocumentsTwoPhase = async () => {
      try {
        // Pha 1 (<100ms): Tải tức thì toàn bộ Hiến pháp/Bộ luật/Luật + văn bản mới nhất để màn hình không bao giờ trống
        const fastDocs = await fetchDocuments(undefined, 600);
        if (!cancelled && fastDocs.length > 0) {
          setDocuments((prev) => (prev.length > fastDocs.length ? prev : fastDocs));
          setSelectedDocId((prev) => prev ?? fastDocs[0].id);
          setInitialDocsLoading(false);
        }
      } catch (err) {
        console.warn("Tải nhanh danh mục đầu tiên thất bại, chuyển thẳng sang tải toàn kho:", err);
      }

      try {
        // Pha 2: Tải trọn bộ 93.000+ -> 170.824 văn bản đã nén GZip từ cache Backend
        const fullDocs = await fetchDocuments();
        if (!cancelled) {
          setDocuments(fullDocs);
          lastLoadedDocsCountRef.current = fullDocs.length;
          if (fullDocs.length > 0) {
            setSelectedDocId((prev) => prev ?? fullDocs[0].id);
          }
        }
      } catch (err) {
        console.error("Lỗi tải toàn bộ danh mục văn bản từ Backend:", err);
      } finally {
        if (!cancelled) {
          setInitialDocsLoading(false);
        }
      }
    };

    const initDiffPresets = async () => {
      try {
        const presetClauses = await fetchDiffPresetClauses(120);
        if (!cancelled) {
          setAllClauses(presetClauses);
        }
      } catch (err) {
        console.error("Lỗi tải điều khoản mẫu Sửa đổi bổ sung:", err);
      }
    };

    void initDocumentsTwoPhase();
    void initDiffPresets();
    void refreshIngestStatus();
    if (turboBatchSize !== 150) {
      void updateIngestBatchSize(turboBatchSize).catch(() => {});
    }

    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const intervalMs = ingestModalOpen ? 3500 : 15000;
    const timer = window.setInterval(async () => {
      try {
        const status = await fetchIngestStatus();
        setIngestStatus(status);
        // Chỉ tải lại danh mục văn bản khi vừa kết thúc một đợt nạp và tổng số văn bản trong DB thực sự tăng
        if (
          !status.is_syncing &&
          status.documents_in_db > lastLoadedDocsCountRef.current &&
          lastLoadedDocsCountRef.current > 0
        ) {
          const fullDocs = await fetchDocuments();
          setDocuments(fullDocs);
          lastLoadedDocsCountRef.current = fullDocs.length;
        }
      } catch {
        // Bỏ qua lỗi mạng tạm thời khi polling nền
      }
    }, intervalMs);
    return () => window.clearInterval(timer);
  }, [ingestModalOpen]);

  const handleTriggerIngestNow = async () => {
    setTriggeringIngest(true);
    try {
      const res = await triggerImmediateIngest(30);
      showToast(res.message);
      await refreshIngestStatus();
    } catch (err) {
      console.error("Không thể kích hoạt nạp dữ liệu:", err);
    } finally {
      setTriggeringIngest(false);
    }
  };

  const handleTriggerTurboIngest = async () => {
    setTriggeringIngest(true);
    try {
      const res = await triggerTurboIngest(turboBatchSize, true);
      showToast(res.message);
      await refreshIngestStatus();
    } catch (err) {
      console.error("Không thể kích hoạt Nạp Siêu Tốc:", err);
    } finally {
      setTriggeringIngest(false);
    }
  };

  const handleIntervalChange = async (newMinutes: number) => {
    try {
      const res = await updateIngestInterval(newMinutes);
      showToast(res.message);
      await refreshIngestStatus();
    } catch (err) {
      console.error("Không thể đổi chu kỳ nạp tự động:", err);
    }
  };

  const handleBatchSizeChange = async (newSize: number) => {
    setTurboBatchSize(newSize);
    if (typeof window !== "undefined") {
      window.localStorage.setItem(
        "smart_legal_turbo_batch_size",
        String(newSize)
      );
    }
    try {
      const res = await updateIngestBatchSize(newSize);
      showToast(res.message);
      await refreshIngestStatus();
    } catch (err) {
      console.error("Không thể cập nhật gói nạp:", err);
    }
  };

  const handleOpenInReader = (
    docId: number,
    articleNumber: number,
    clauseNumber: number
  ) => {
    setSelectedDocId(docId);
    setHighlightedArticle(articleNumber);
    setHighlightedClause(clauseNumber);
    setActiveTab("reader");
  };

  const handleOpenSearchResultInDiff = (item: SearchResultItem) => {
    const matched = allClauses.find((c) => c.id === item.clause_id) ?? {
      id: item.clause_id,
      document_id: item.document_id,
      doc_number: item.doc_number,
      doc_title: item.doc_title,
      chapter_number: item.chapter_number,
      chapter_title: item.chapter_title,
      article_number: item.article_number,
      article_title: item.article_title,
      clause_number: item.clause_number,
      content_raw: item.content_raw,
      content_html: item.content_html,
      previous_version_text: item.previous_version_text,
    };
    setDiffInitialClause(matched);
    setActiveTab("amendments");
  };

  const handleOpenClauseInDiff = (clause: LegalClause) => {
    setDiffInitialClause(clause);
    setActiveTab("amendments");
  };

  return (
    <div
      className={`min-h-screen flex flex-col sl-page ${
        theme === "dark" ? "theme-dark" : "theme-light"
      }`}
    >
      {/* HEADER & THANH ĐIỀU HƯỚNG GỌN GÀNG ĐỒNG BỘ #002941 & #B6DFED */}
      <header className="sticky top-0 z-40 sl-header shadow-sm border-b">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-2.5 flex flex-col md:flex-row items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-[#075985] text-[#bae6fd] flex items-center justify-center shadow-xs font-bold border border-[#bae6fd]/35">
              <Scale className="w-5 h-5" />
            </div>
            <div>
              <span className="font-extrabold text-base tracking-tight sl-text-primary">
                SmartLegal{" "}
                <span className="px-1.5 py-0.5 rounded-md bg-[#075985] text-[#bae6fd] text-xs font-extrabold">
                  VN
                </span>
              </span>
              <p className="text-[11px] sl-text-secondary font-medium">
                Tra cứu & Nghiên cứu Văn bản Pháp luật
              </p>
            </div>
          </div>

          <nav className="flex flex-wrap items-center gap-1.5 sl-surface p-1 rounded-2xl border">
            <button
              type="button"
              onClick={() => setActiveTab("search")}
              className={`flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl text-xs font-bold transition cursor-pointer ${
                activeTab === "search"
                  ? "sl-btn-primary shadow-xs"
                  : "sl-text-secondary hover:bg-[#bae6fd]/45"
              }`}
            >
              <Search className="w-3.5 h-3.5" />
              <span>Tra cứu pháp luật</span>
            </button>

            <button
              type="button"
              onClick={() => setActiveTab("reader")}
              className={`flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl text-xs font-bold transition cursor-pointer ${
                activeTab === "reader"
                  ? "sl-btn-primary shadow-xs"
                  : "sl-text-secondary hover:bg-[#bae6fd]/45"
              }`}
            >
              <BookOpen className="w-3.5 h-3.5" />
              <span>Đọc văn bản</span>
            </button>

            <button
              type="button"
              onClick={() => setActiveTab("amendments")}
              className={`flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl text-xs font-bold transition cursor-pointer ${
                activeTab === "amendments"
                  ? "sl-btn-primary shadow-xs"
                  : "sl-text-secondary hover:bg-[#bae6fd]/45"
              }`}
            >
              <FileDiff className="w-3.5 h-3.5" />
              <span>Sửa đổi bổ sung</span>
            </button>

            <button
              type="button"
              onClick={() => setChatOpen((prev) => !prev)}
              className={`flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl text-xs font-bold transition cursor-pointer ${
                chatOpen
                  ? "sl-btn-primary shadow-xs"
                  : "sl-text-secondary hover:bg-[#bae6fd]/45"
              }`}
              title="Mở khung Tư vấn Pháp luật AI & Nhắn tin trực tiếp với Chuyên gia"
            >
              <MessageSquareText className="w-3.5 h-3.5" />
              <span>Tư vấn & Chuyên gia</span>
            </button>

            <button
              type="button"
              onClick={() => {
                setIngestModalOpen(true);
                void refreshIngestStatus();
              }}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold sl-badge-ice hover:opacity-90 transition cursor-pointer ml-0.5"
              title="Xem tiến độ cập nhật văn bản pháp luật"
            >
              {ingestStatus?.is_syncing ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
              )}
              <Database className="w-3.5 h-3.5" />
              <span>
                Kho dữ liệu ({ingestStatus?.documents_in_db ?? documents.length})
              </span>
            </button>

            <button
              type="button"
              onClick={() =>
                setTheme((prev) => (prev === "light" ? "dark" : "light"))
              }
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold sl-elevated border hover:border-[#0ea5e9] transition cursor-pointer"
              title={
                theme === "light"
                  ? "Chuyển sang giao diện Nền Tối (#082f49)"
                  : "Chuyển sang giao diện Nền Sáng (#e0f2fe)"
              }
            >
              {theme === "light" ? (
                <>
                  <Moon className="w-3.5 h-3.5 text-[#075985]" />
                  <span className="hidden sm:inline sl-text-primary">
                    Nền tối
                  </span>
                </>
              ) : (
                <>
                  <Sun className="w-3.5 h-3.5 text-[#bae6fd]" />
                  <span className="hidden sm:inline sl-text-primary">
                    Nền sáng
                  </span>
                </>
              )}
            </button>
          </nav>
        </div>
      </header>

      {toastMessage && (
        <div className="fixed top-16 right-5 z-50 bg-[#075985] text-white px-4 py-3 rounded-xl shadow-xl flex items-center gap-2.5 text-xs font-semibold border border-[#bae6fd]/50">
          <CheckCircle2 className="w-4 h-4 text-[#bae6fd] shrink-0" />
          <span>{toastMessage}</span>
        </div>
      )}

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-5">
        {activeTab === "search" && (
          <SearchBar
            documents={documents}
            initialLoading={initialDocsLoading}
            onOpenInReader={handleOpenInReader}
            onOpenInDiff={handleOpenSearchResultInDiff}
          />
        )}

        {activeTab === "reader" && (
          <DocumentReader
            documents={documents}
            selectedDocId={selectedDocId}
            highlightedArticle={highlightedArticle}
            highlightedClause={highlightedClause}
            onSelectDocument={(docId) => {
              setSelectedDocId(docId);
              setHighlightedArticle(null);
              setHighlightedClause(null);
            }}
            onOpenClauseInDiff={handleOpenClauseInDiff}
          />
        )}

        {activeTab === "amendments" && (
          <DiffViewer
            allClauses={allClauses}
            documents={documents}
            initialClause={diffInitialClause}
          />
        )}
      </main>

      {ingestModalOpen && (
        <div className="fixed inset-0 z-50 bg-[#082f49]/75 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="sl-surface rounded-2xl shadow-2xl border max-w-4xl w-full max-h-[90vh] flex flex-col overflow-hidden">
            <div className="bg-[#075985] text-white px-6 py-4 flex items-center justify-between border-b border-[#bae6fd]/25">
              <div className="flex items-center gap-3">
                <div className="w-9 h-9 rounded-xl bg-[#bae6fd] text-[#082f49] flex items-center justify-center">
                  <Activity className="w-5 h-5" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="text-base font-bold">
                      Theo dõi Tiến độ Nạp Dữ liệu Tự động (
                      {ingestStatus?.interval_minutes ?? 1} phút/lần)
                    </h3>
                    <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-[#bae6fd]/20 text-[#bae6fd] border border-[#bae6fd]/40">
                      {ingestStatus?.is_syncing
                        ? "Đang quét & nạp..."
                        : `Tự động ${
                            ingestStatus?.interval_minutes ?? 1
                          }p/lần: Đang bật`}
                    </span>
                  </div>
                  <p className="text-xs text-[#bae6fd]/85">
                    Tự động cập nhật văn bản quy phạm pháp luật từ Cơ sở dữ liệu
                    Quốc gia
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setIngestModalOpen(false)}
                className="p-1.5 rounded-lg text-[#bae6fd]/80 hover:text-white hover:bg-[#082f49]/40 cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-6 overflow-y-auto space-y-6">
              <div className="sl-elevated border rounded-2xl p-4 flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
                <div className="space-y-1">
                  <div className="flex items-center gap-2 text-xs font-bold sl-text-secondary uppercase tracking-wider">
                    <Clock className="w-3.5 h-3.5" />
                    <span>Trạng thái bộ lập lịch tự động:</span>
                  </div>
                  <div className="text-sm font-bold sl-text-primary">
                    {ingestStatus?.current_step ||
                      "Đang kiểm tra trạng thái..."}
                  </div>
                  <div className="flex flex-wrap items-center gap-4 text-xs sl-text-muted pt-0.5">
                    <span>
                      Lần nạp gần nhất:{" "}
                      <strong className="sl-text-primary">
                        {ingestStatus?.last_sync_at || "Vừa khởi tạo"}
                      </strong>
                    </span>
                    <span>•</span>
                    <span>
                      Lần tự động kế tiếp:{" "}
                      <strong className="sl-text-secondary">
                        {ingestStatus?.next_sync_at || "Sau 1 phút"}
                      </strong>
                    </span>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  <button
                    type="button"
                    onClick={() => void refreshIngestStatus()}
                    className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border sl-elevated text-xs font-semibold sl-text-primary transition cursor-pointer"
                  >
                    <RefreshCw className="w-3.5 h-3.5" />
                    <span>Làm mới</span>
                  </button>

                  <select
                    value={turboBatchSize}
                    onChange={(e) =>
                      void handleBatchSizeChange(Number(e.target.value))
                    }
                    className="px-2.5 py-2 rounded-xl border sl-input text-xs font-bold outline-none cursor-pointer"
                    title="Chọn quy mô gói Nạp Siêu Tốc & tự động định kỳ"
                  >
                    <option value={80}>Gói 80 văn bản</option>
                    <option value={150}>Gói 150 văn bản</option>
                    <option value={300}>Gói 300 văn bản</option>
                    <option value={500}>Gói 500 văn bản</option>
                  </select>

                  <button
                    type="button"
                    disabled={triggeringIngest || ingestStatus?.is_syncing}
                    onClick={() => void handleTriggerTurboIngest()}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl sl-btn-primary disabled:opacity-50 text-xs font-extrabold shadow-sm transition cursor-pointer"
                  >
                    {ingestStatus?.is_syncing ? (
                      <>
                        <Loader2 className="w-3.5 h-3.5 animate-spin" />
                        <span>Đang nạp siêu tốc...</span>
                      </>
                    ) : (
                      <>
                        <Zap className="w-3.5 h-3.5" />
                        <span>Nạp Siêu Tốc (Đầy đủ Luật & Mức phạt)</span>
                      </>
                    )}
                  </button>

                  <button
                    type="button"
                    disabled={triggeringIngest || ingestStatus?.is_syncing}
                    onClick={() => void handleTriggerIngestNow()}
                    className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border sl-badge-ice disabled:opacity-50 text-xs font-bold transition cursor-pointer"
                  >
                    <span>+30 văn bản mới</span>
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
                <div className="p-4 rounded-xl border sl-elevated">
                  <div className="text-xs sl-text-muted font-medium">
                    Văn bản đã cập nhật
                  </div>
                  <div className="text-2xl font-extrabold sl-text-primary mt-1">
                    {ingestStatus?.documents_in_db ?? documents.length}
                    <span className="text-xs font-normal sl-text-muted ml-1">
                      /{" "}
                      {(
                        ingestStatus?.total_target_documents ?? 170824
                      ).toLocaleString("vi-VN")}
                    </span>
                  </div>
                  <div className="text-[11px] sl-text-secondary font-semibold mt-1">
                    Đầy đủ thông tin thuộc tính
                  </div>
                </div>

                <div className="p-4 rounded-xl border sl-elevated">
                  <div className="text-xs sl-text-muted font-medium">
                    Tổng số điều khoản toàn văn
                  </div>
                  <div className="text-2xl font-extrabold sl-text-primary mt-1">
                    {ingestStatus?.clauses_in_db ??
                      ingestStatus?.embedded_clauses_in_db ??
                      allClauses.length}
                  </div>
                  <div className="text-[11px] sl-text-secondary font-semibold mt-1">
                    Tra cứu ngay 100% • Vector AI:{" "}
                    {ingestStatus?.embedded_clauses_in_db ?? 0}
                  </div>
                </div>

                <div className="p-4 rounded-xl border sl-elevated">
                  <div className="text-xs sl-text-muted font-medium">
                    Tiến độ quét danh mục
                  </div>
                  <div className="text-2xl font-extrabold sl-text-primary mt-1">
                    Trang {ingestStatus?.current_vbpl_page ?? 1}
                    <span className="text-xs font-normal sl-text-muted ml-1">
                      /{" "}
                      {(
                        ingestStatus?.total_target_pages ?? 8542
                      ).toLocaleString("vi-VN")}
                    </span>
                  </div>
                  <div className="text-[11px] sl-text-muted mt-1">
                    Tự động lưu vị trí
                  </div>
                </div>

                <div className="p-4 rounded-xl border sl-elevated">
                  <div className="text-xs sl-text-muted font-medium">
                    Chu kỳ tự động định kỳ
                  </div>
                  <div className="mt-1.5">
                    <select
                      value={ingestStatus?.interval_minutes ?? 1}
                      onChange={(e) =>
                        void handleIntervalChange(Number(e.target.value))
                      }
                      className="w-full px-2.5 py-1.5 rounded-lg border sl-input font-bold text-sm outline-none cursor-pointer"
                    >
                      <option value={1}>1 phút / lần (Nhanh nhất)</option>
                      <option value={2}>2 phút / lần</option>
                      <option value={5}>5 phút / lần</option>
                      <option value={10}>10 phút / lần</option>
                      <option value={15}>15 phút / lần</option>
                      <option value={30}>30 phút / lần</option>
                    </select>
                  </div>
                  <div className="text-[11px] sl-text-muted mt-1">
                    Đã chạy {ingestStatus?.cycles_completed ?? 0} chu kỳ phiên
                    này
                  </div>
                </div>
              </div>

              {ingestStatus && ingestStatus.documents_by_type.length > 0 && (
                <div>
                  <h4 className="text-xs font-bold uppercase tracking-wider sl-text-muted mb-2.5">
                    Phân bổ Văn bản đã nạp theo Loại văn bản:
                  </h4>
                  <div className="flex flex-wrap gap-2">
                    {ingestStatus.documents_by_type.map((item) => (
                      <span
                        key={item.doc_type}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl sl-badge-ice text-xs font-semibold"
                      >
                        <span>{item.doc_type}:</span>
                        <strong className="px-1.5 py-0.2 rounded bg-[#075985] text-[#bae6fd] text-[11px]">
                          {item.count}
                        </strong>
                      </span>
                    ))}
                  </div>
                </div>
              )}

              <div>
                <h4 className="text-xs font-bold uppercase tracking-wider sl-text-muted mb-2">
                  Nhật ký cập nhật dữ liệu:
                </h4>
                <div className="bg-[#082f49] text-[#bae6fd] font-mono text-xs rounded-xl p-4 max-h-48 overflow-y-auto space-y-1.5 border border-[#bae6fd]/25">
                  {ingestStatus && ingestStatus.recent_logs.length > 0 ? (
                    ingestStatus.recent_logs.map((logLine, idx) => (
                      <div key={idx} className="leading-relaxed">
                        {logLine}
                      </div>
                    ))
                  ) : (
                    <div className="text-[#bae6fd]/50">
                      Chưa có nhật ký mới trong phiên làm việc này.
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      <ChatAssistant
        isOpen={chatOpen}
        onToggleOpen={setChatOpen}
        onOpenCitationInReader={handleOpenInReader}
        onNotify={showToast}
      />

      <footer className="sl-surface border-t py-4 px-6 text-center text-xs sl-text-muted">
        SmartLegal VN — Hệ thống Tra cứu và Nghiên cứu Văn bản Pháp luật Việt
        Nam
      </footer>
    </div>
  );
};

export default App;
