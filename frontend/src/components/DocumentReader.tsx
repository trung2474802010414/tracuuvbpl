import React, { useEffect, useState, useRef, useMemo } from "react";
import {
  BookOpen,
  ChevronRight,
  ChevronDown,
  ExternalLink,
  X,
  CheckCircle2,
  FileDiff,
  FileText,
  Loader2,
  Search,
  Download,
  Landmark,
  ArrowUpRight,
  Type,
} from "lucide-react";
import {
  fetchDocumentDetail,
  lookupReferencedClause,
} from "../api/client";
import type {
  ClauseLookupResponse,
  LegalClause,
  LegalDocument,
  LegalDocumentDetail,
} from "../types/legal";

interface DocumentReaderProps {
  documents: LegalDocument[];
  selectedDocId: number | null;
  highlightedArticle: number | null;
  highlightedClause: number | null;
  onSelectDocument: (docId: number) => void;
  onOpenClauseInDiff: (clause: LegalClause) => void;
}

type PopoverPlacement = "right" | "left" | "bottom" | "top";

interface AnchoredPopoverState {
  visible: boolean;
  loading: boolean;
  docNumber: string;
  articleNumber: number;
  clauseNumber: number | null;
  top: number;
  left: number;
  placement: PopoverPlacement;
  arrowOffset: number;
  data: ClauseLookupResponse | null;
  error: string | null;
}

const CONCISE_DOC_TITLE_MAP: Record<string, string> = {
  "HP-2013/QH13": "Hiến pháp năm 2013",
  "45/2019/QH14": "Bộ luật Lao động 2019",
  "91/2015/QH13": "Bộ luật Dân sự 2015",
  "100/2015/QH13": "Bộ luật Hình sự 2015 (sửa đổi 2017)",
  "31/2024/QH15": "Luật Đất đai 2024",
  "41/2024/QH15": "Luật Bảo hiểm xã hội 2024",
  "52/2014/QH13": "Luật Hôn nhân và gia đình 2014",
  "73/2021/QH14": "Luật Phòng, chống ma túy 2021",
  "59/2020/QH14": "Luật Doanh nghiệp 2020",
  "168/2024/NĐ-CP": "Xử phạt vi phạm giao thông & Trừ điểm GPLX",
  "145/2020/NĐ-CP": "Hướng dẫn Bộ luật Lao động (HĐLĐ & Kỷ luật)",
  "144/2021/NĐ-CP": "Xử phạt VPHC về An ninh trật tự & Ma túy",
  "82/2020/NĐ-CP": "Xử phạt VPHC về Hôn nhân gia đình & Tư pháp",
};

const EXCLUDED_DOC_TYPES = new Set<string>([
  "Pháp lệnh",
  "Lệnh",
  "Sắc lệnh",
  "Nghị định thư",
  "Công ước",
  "Hiệp định",
  "Chương trình",
  "Văn bản liên quan",
  "Văn bản hợp nhất",
]);

function formatConciseDocOption(doc: LegalDocument): string {
  const mappedShort = CONCISE_DOC_TITLE_MAP[doc.doc_number];
  const shortNum =
    doc.doc_number.length > 22
      ? doc.doc_number.split("-").slice(0, 2).join("-") + "-..."
      : doc.doc_number;

  if (mappedShort) {
    if (
      doc.doc_type === "Hiến pháp" ||
      doc.doc_type === "Bộ luật" ||
      doc.doc_type === "Luật"
    ) {
      return `${mappedShort} (${shortNum})`;
    }
    return `${doc.doc_type} ${shortNum} — ${mappedShort}`;
  }

  let cleaned = doc.title
    .replace(
      /^(Nghị định|Thông tư liên tịch|Thông tư|Nghị quyết liên tịch|Nghị quyết|Quyết định|Công văn)\s+(quy định chi tiết và hướng dẫn thi hành một số điều của|quy định chi tiết|quy định về|hướng dẫn thi hành|hướng dẫn|về việc|phê duyệt)\s+/i,
      ""
    )
    .trim();
  if (cleaned.length > 58) {
    cleaned = cleaned.slice(0, 56).trim() + "…";
  }
  cleaned = cleaned.charAt(0).toUpperCase() + cleaned.slice(1);
  return `${doc.doc_type} ${shortNum} — ${cleaned}`;
}

function formatDateVN(isoDate?: string | null): string {
  if (!isoDate) return "—";
  const parts = String(isoDate).slice(0, 10).split("-");
  if (parts.length === 3) {
    return `${parts[2]}/${parts[1]}/${parts[0]}`;
  }
  return String(isoDate);
}

/**
 * Tính tọa độ Popup xuất hiện ngay cạnh điều khoản được bấm kèm mũi tên nhỏ chỉ trực tiếp
 */
function computeAnchoredPopoverPosition(rect: DOMRect): {
  top: number;
  left: number;
  placement: PopoverPlacement;
  arrowOffset: number;
} {
  const POPOVER_W = 380;
  const POPOVER_H = 300;
  const GAP = 14;
  const vw = window.innerWidth;
  const vh = window.innerHeight;

  const targetCenterY = rect.top + rect.height / 2;
  const targetCenterX = rect.left + rect.width / 2;

  if (vw - rect.right >= POPOVER_W + GAP + 16) {
    const left = rect.right + GAP;
    const top = Math.min(
      vh - POPOVER_H - 16,
      Math.max(16, targetCenterY - 64)
    );
    const arrowOffset = Math.min(
      POPOVER_H - 28,
      Math.max(24, targetCenterY - top)
    );
    return { top, left, placement: "right", arrowOffset };
  }

  if (rect.left >= POPOVER_W + GAP + 16) {
    const left = rect.left - POPOVER_W - GAP;
    const top = Math.min(
      vh - POPOVER_H - 16,
      Math.max(16, targetCenterY - 64)
    );
    const arrowOffset = Math.min(
      POPOVER_H - 28,
      Math.max(24, targetCenterY - top)
    );
    return { top, left, placement: "left", arrowOffset };
  }

  const left = Math.min(
    vw - POPOVER_W - 16,
    Math.max(16, targetCenterX - POPOVER_W / 2)
  );
  const arrowOffset = Math.min(
    POPOVER_W - 28,
    Math.max(24, targetCenterX - left)
  );

  if (vh - rect.bottom >= POPOVER_H + GAP || rect.top < POPOVER_H + GAP) {
    const top = Math.min(vh - POPOVER_H - 12, rect.bottom + GAP);
    return { top, left, placement: "bottom", arrowOffset };
  } else {
    const top = Math.max(12, rect.top - POPOVER_H - GAP);
    return { top, left, placement: "top", arrowOffset };
  }
}

export const DocumentReader: React.FC<DocumentReaderProps> = ({
  documents,
  selectedDocId,
  highlightedArticle,
  highlightedClause,
  onSelectDocument,
  onOpenClauseInDiff,
}) => {
  const [docDetail, setDocDetail] = useState<LegalDocumentDetail | null>(null);
  const [loadingDoc, setLoadingDoc] = useState<boolean>(false);
  const [sectorFilter, setSectorFilter] = useState<string>("ALL");
  const [tocSearch, setTocSearch] = useState<string>("");
  const [collapsedChapters, setCollapsedChapters] = useState<
    Record<string, boolean>
  >({});
  const [activeArticle, setActiveArticle] = useState<number | null>(
    highlightedArticle
  );
  const [fontScale, setFontScale] = useState<"sm" | "md" | "lg">("md");

  const activeRefElementRef = useRef<HTMLElement | null>(null);
  const popoverRef = useRef<HTMLDivElement | null>(null);
  const [floatingRef, setFloatingRef] = useState<AnchoredPopoverState>({
    visible: false,
    loading: false,
    docNumber: "",
    articleNumber: 0,
    clauseNumber: null,
    top: 0,
    left: 0,
    placement: "right",
    arrowOffset: 36,
    data: null,
    error: null,
  });

  const readerContentRef = useRef<HTMLDivElement | null>(null);

  const activeDocId =
    selectedDocId ?? (documents.length > 0 ? documents[0].id : null);

  const closeFloatingRef = () => {
    if (activeRefElementRef.current) {
      activeRefElementRef.current.classList.remove("legal-ref-active");
      activeRefElementRef.current = null;
    }
    setFloatingRef((prev) => ({ ...prev, visible: false }));
  };

  useEffect(() => {
    if (!floatingRef.visible) return;
    const handleScrollOrResize = () => {
      const el = activeRefElementRef.current;
      if (!el) return;
      const rect = el.getBoundingClientRect();
      if (rect.bottom < 0 || rect.top > window.innerHeight) {
        closeFloatingRef();
        return;
      }
      const pos = computeAnchoredPopoverPosition(rect);
      setFloatingRef((prev) => ({
        ...prev,
        top: pos.top,
        left: pos.left,
        placement: pos.placement,
        arrowOffset: pos.arrowOffset,
      }));
    };
    const handleOutsideMouseDown = (ev: MouseEvent) => {
      const target = ev.target as HTMLElement | null;
      if (!target) return;
      if (popoverRef.current && popoverRef.current.contains(target)) return;
      if (target.closest(".legal-ref")) return;
      closeFloatingRef();
    };
    const handleKeyDown = (ev: KeyboardEvent) => {
      if (ev.key === "Escape") closeFloatingRef();
    };
    window.addEventListener("scroll", handleScrollOrResize, true);
    window.addEventListener("resize", handleScrollOrResize);
    document.addEventListener("mousedown", handleOutsideMouseDown);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      window.removeEventListener("scroll", handleScrollOrResize, true);
      window.removeEventListener("resize", handleScrollOrResize);
      document.removeEventListener("mousedown", handleOutsideMouseDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [floatingRef.visible]);

  useEffect(() => {
    if (!activeDocId) return;
    let cancelled = false;

    const loadDetail = async () => {
      setLoadingDoc(true);
      closeFloatingRef();
      try {
        const data = await fetchDocumentDetail(activeDocId);
        if (!cancelled) {
          setDocDetail(data);
          if (highlightedArticle) {
            setActiveArticle(highlightedArticle);
          } else if (
            data.chapters.length > 0 &&
            data.chapters[0].articles.length > 0
          ) {
            setActiveArticle(data.chapters[0].articles[0].article_number);
          }
        }
      } catch (err) {
        console.error("Không thể tải chi tiết văn bản:", err);
      } finally {
        if (!cancelled) setLoadingDoc(false);
      }
    };

    void loadDetail();
    return () => {
      cancelled = true;
    };
  }, [activeDocId]);

  useEffect(() => {
    if (!docDetail || !highlightedArticle) return;
    setActiveArticle(highlightedArticle);

    const timer = window.setTimeout(() => {
      const targetId = highlightedClause
        ? `clause-${highlightedArticle}-${highlightedClause}`
        : `article-${highlightedArticle}`;
      const el = document.getElementById(targetId);
      if (el) {
        el.scrollIntoView({ behavior: "smooth", block: "center" });
      }
    }, 150);

    return () => window.clearTimeout(timer);
  }, [docDetail, highlightedArticle, highlightedClause]);

  const scrollToArticle = (articleNum: number) => {
    setActiveArticle(articleNum);
    const el = document.getElementById(`article-${articleNum}`);
    if (el) {
      el.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  };

  const toggleChapter = (chapterNum: string) => {
    setCollapsedChapters((prev) => ({
      ...prev,
      [chapterNum]: !prev[chapterNum],
    }));
  };

  const handleDownloadWord = () => {
    if (!docDetail) return;
    const d = docDetail.document;
    const clausesHtml = docDetail.flat_clauses
      .map(
        (c) =>
          `<p style="margin-top:10pt;margin-bottom:4pt;"><b>Điều ${c.article_number}. ${c.article_title} (Khoản ${c.clause_number})</b></p><p style="margin:0 0 8pt 0;text-align:justify;">${c.content_raw}</p>`
      )
      .join("");

    const wordHtml = `
      <html xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:w="urn:schemas-microsoft-com:office:word" xmlns="http://www.w3.org/TR/REC-html40">
      <head><meta charset="utf-8"><title>${d.doc_number}</title></head>
      <body style="font-family:'Times New Roman',serif;font-size:13pt;line-height:1.5;">
        <h2 align="center">${d.doc_type}</h2>
        <h3 align="center">${d.title}</h3>
        <p align="center"><b>Số hiệu: ${d.doc_number} • Cơ quan ban hành: ${d.issuing_body}</b></p>
        <hr/>
        ${clausesHtml}
      </body>
      </html>
    `;
    const blob = new Blob(["\uFEFF", wordHtml], {
      type: "application/msword;charset=utf-8",
    });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `SmartLegal_${d.doc_number.replace(/[\/\\:]/g, "_")}.doc`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  };

  const handleContentClick = async (e: React.MouseEvent<HTMLDivElement>) => {
    const target = e.target as HTMLElement;
    const refSpan = target.closest(".legal-ref") as HTMLElement | null;
    if (!refSpan) return;

    e.preventDefault();
    e.stopPropagation();

    // Bấm lại vào chính điều khoản đang mở để đóng Popup
    if (floatingRef.visible && activeRefElementRef.current === refSpan) {
      closeFloatingRef();
      return;
    }

    const docNumber =
      refSpan.getAttribute("data-doc") ||
      docDetail?.document.doc_number ||
      "";
    const articleStr = refSpan.getAttribute("data-article") || "0";
    const clauseStr = refSpan.getAttribute("data-clause") || "";

    const articleNumber = parseInt(articleStr, 10);
    const clauseNumber = clauseStr ? parseInt(clauseStr, 10) : null;

    if (!docNumber || Number.isNaN(articleNumber) || articleNumber <= 0) {
      return;
    }

    if (activeRefElementRef.current) {
      activeRefElementRef.current.classList.remove("legal-ref-active");
    }
    activeRefElementRef.current = refSpan;
    refSpan.classList.add("legal-ref-active");

    const rect = refSpan.getBoundingClientRect();
    const pos = computeAnchoredPopoverPosition(rect);

    setFloatingRef({
      visible: true,
      loading: true,
      docNumber,
      articleNumber,
      clauseNumber,
      top: pos.top,
      left: pos.left,
      placement: pos.placement,
      arrowOffset: pos.arrowOffset,
      data: null,
      error: null,
    });

    try {
      const lookupData = await lookupReferencedClause({
        doc_number: docNumber,
        article: articleNumber,
        clause: clauseNumber,
      });
      setFloatingRef((prev) => ({
        ...prev,
        loading: false,
        data: lookupData,
      }));
    } catch (err: unknown) {
      setFloatingRef((prev) => ({
        ...prev,
        loading: false,
        error:
          err instanceof Error
            ? err.message
            : "Không thể tra cứu điều khoản dẫn chiếu.",
      }));
    }
  };

  const handleJumpToReferencedClause = (
    targetDocNumber: string,
    articleNum: number
  ) => {
    const matchingDoc = documents.find(
      (d) => d.doc_number.toLowerCase() === targetDocNumber.toLowerCase()
    );
    closeFloatingRef();
    if (matchingDoc && matchingDoc.id !== activeDocId) {
      onSelectDocument(matchingDoc.id);
      setTimeout(() => scrollToArticle(articleNum), 350);
    } else {
      scrollToArticle(articleNum);
    }
  };

  const visibleDocuments = useMemo(
    () => documents.filter((d) => !EXCLUDED_DOC_TYPES.has((d.doc_type || "").trim())),
    [documents]
  );

  const availableSectors = useMemo(() => {
    const s = new Set<string>();
    for (const d of visibleDocuments) {
      if (d.field_sector) s.add(d.field_sector);
    }
    return Array.from(s);
  }, [visibleDocuments]);

  const filteredDocuments = useMemo(() => {
    if (sectorFilter === "ALL") return visibleDocuments;
    return visibleDocuments.filter((d) => d.field_sector === sectorFilter);
  }, [visibleDocuments, sectorFilter]);

  const groupedDocuments = useMemo(() => {
    const codesAndLaws: LegalDocument[] = [];
    const decrees: LegalDocument[] = [];
    const circularsAndOthers: LegalDocument[] = [];

    for (const d of filteredDocuments) {
      if (
        d.doc_type === "Hiến pháp" ||
        d.doc_type === "Bộ luật" ||
        d.doc_type === "Luật"
      ) {
        codesAndLaws.push(d);
      } else if (d.doc_type === "Nghị định") {
        if (decrees.length < 300 || d.id === activeDocId) {
          decrees.push(d);
        }
      } else {
        if (circularsAndOthers.length < 350 || d.id === activeDocId) {
          circularsAndOthers.push(d);
        }
      }
    }
    return { codesAndLaws, decrees, circularsAndOthers };
  }, [filteredDocuments, activeDocId]);

  const fontClass =
    fontScale === "sm"
      ? "text-xs sm:text-sm"
      : fontScale === "lg"
      ? "text-base sm:text-lg"
      : "text-sm sm:text-[15px]";

  return (
    <div className="space-y-5 relative">
      {/* 1. THANH ĐIỀU KHIỂN VĂN BẢN GỌN GÀNG, KHÔNG TRÀN MÀN HÌNH (#002941 & #B6DFED) */}
      <div className="sl-surface rounded-2xl border p-4 space-y-3 overflow-hidden">
        {/* Hàng 1: Chọn Lĩnh vực & Chọn Văn bản trong lưới 12 cột có min-w-0 chống tràn */}
        <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-center">
          <div className="md:col-span-4 min-w-0 flex items-center gap-2">
            <div className="w-8 h-8 rounded-xl bg-[#075985] text-[#bae6fd] flex items-center justify-center shrink-0">
              <FileText className="w-4 h-4" />
            </div>
            <select
              value={sectorFilter}
              onChange={(e) => {
                const nextSector = e.target.value;
                setSectorFilter(nextSector);
                const list =
                  nextSector === "ALL"
                    ? visibleDocuments
                    : visibleDocuments.filter(
                        (d) => d.field_sector === nextSector
                      );
                if (
                  list.length > 0 &&
                  !list.some((d) => d.id === activeDocId)
                ) {
                  onSelectDocument(list[0].id);
                }
              }}
              className="w-full min-w-0 truncate px-3 py-2 rounded-xl border sl-input text-xs font-bold outline-none cursor-pointer"
            >
              <option value="ALL">
                Tất cả lĩnh vực ({visibleDocuments.length})
              </option>
              {availableSectors.map((sec) => (
                <option key={sec} value={sec}>
                  {sec}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-8 min-w-0">
            <select
              value={activeDocId ?? ""}
              onChange={(e) => onSelectDocument(Number(e.target.value))}
              className="w-full min-w-0 truncate px-3.5 py-2 rounded-xl border sl-input font-bold text-xs sm:text-sm outline-none cursor-pointer"
            >
              {groupedDocuments.codesAndLaws.length > 0 && (
                <optgroup label="Hiến pháp, Bộ luật & Luật">
                  {groupedDocuments.codesAndLaws.map((doc) => (
                    <option key={doc.id} value={doc.id}>
                      {formatConciseDocOption(doc)}
                    </option>
                  ))}
                </optgroup>
              )}
              {groupedDocuments.decrees.length > 0 && (
                <optgroup label="Nghị định">
                  {groupedDocuments.decrees.map((doc) => (
                    <option key={doc.id} value={doc.id}>
                      {formatConciseDocOption(doc)}
                    </option>
                  ))}
                </optgroup>
              )}
              {groupedDocuments.circularsAndOthers.length > 0 && (
                <optgroup label="Nghị quyết, Quyết định, Thông tư & Công văn">
                  {groupedDocuments.circularsAndOthers.map((doc) => (
                    <option key={doc.id} value={doc.id}>
                      {formatConciseDocOption(doc)}
                    </option>
                  ))}
                </optgroup>
              )}
            </select>
          </div>
        </div>

        {/* Hàng 2: Thông tin tóm tắt văn bản đang đọc & Cỡ chữ / Tải về / Nguồn gốc */}
        <div className="flex flex-wrap items-center justify-between gap-2.5 pt-2.5 border-t sl-border">
          <div className="flex flex-wrap items-center gap-2 min-w-0 text-xs">
            {docDetail ? (
              <>
                <span className="px-2 py-0.5 rounded-md bg-[#075985] text-[#bae6fd] font-extrabold shrink-0">
                  {docDetail.document.doc_number}
                </span>
                <span className="px-2 py-0.5 rounded-md sl-badge-ice font-bold shrink-0">
                  {docDetail.document.doc_type}
                </span>
                {docDetail.document.issuing_body && (
                  <span className="sl-text-secondary font-semibold truncate max-w-[260px]">
                    {docDetail.document.issuing_body}
                  </span>
                )}
              </>
            ) : (
              <span className="sl-text-muted">Chọn văn bản để đọc toàn văn</span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <div className="inline-flex items-center gap-1 sl-muted-box border rounded-xl p-1 text-xs">
              <Type className="w-3.5 h-3.5 sl-text-muted ml-1.5 mr-0.5" />
              {(
                [
                  { id: "sm", label: "A-" },
                  { id: "md", label: "A" },
                  { id: "lg", label: "A+" },
                ] as const
              ).map((fs) => (
                <button
                  key={fs.id}
                  type="button"
                  onClick={() => setFontScale(fs.id)}
                  className={`px-2 py-0.5 rounded-lg font-bold transition cursor-pointer ${
                    fontScale === fs.id
                      ? "bg-[#075985] text-[#bae6fd]"
                      : "sl-text-secondary"
                  }`}
                >
                  {fs.label}
                </button>
              ))}
            </div>

            <button
              type="button"
              onClick={handleDownloadWord}
              disabled={!docDetail}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl sl-btn-primary disabled:opacity-40 text-xs font-bold cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Tải văn bản</span>
            </button>

            {docDetail?.document.source_url && (
              <a
                href={docDetail.document.source_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl sl-elevated border text-xs font-bold sl-text-primary hover:border-[#0ea5e9]"
              >
                <ExternalLink className="w-3.5 h-3.5" />
                <span>Nguồn gốc</span>
              </a>
            )}
          </div>
        </div>
      </div>

      {loadingDoc ? (
        <div className="sl-surface rounded-2xl border p-16 flex flex-col items-center justify-center gap-3 sl-text-muted">
          <Loader2 className="w-8 h-8 animate-spin sl-text-secondary" />
          <p className="text-sm font-medium">
            Đang tải cấu trúc mục lục và toàn văn văn bản pháp luật...
          </p>
        </div>
      ) : !docDetail ? (
        <div className="sl-surface rounded-2xl border p-12 text-center sl-text-muted">
          Chưa có văn bản pháp luật nào được chọn.
        </div>
      ) : (
        /* 2. BỐ CỤC ĐỌC VĂN BẢN 2 CỘT: MỤC LỤC CÂY (4/12) + TRANG VĂN BẢN HÀNH CHÍNH (8/12) */
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* CỘT TRÁI: CÂY MỤC LỤC CHƯƠNG / ĐIỀU */}
          <aside className="lg:col-span-4 sl-surface rounded-2xl border overflow-hidden lg:sticky lg:top-20">
            <div className="p-4 sl-hero border-b space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="font-bold text-sm flex items-center gap-2 sl-text-primary">
                  <BookOpen className="w-4 h-4 sl-text-secondary" />
                  <span>Mục lục Chương & Điều</span>
                </h3>
                <span className="px-2.5 py-0.5 rounded-full bg-[#075985] text-[#bae6fd] text-[11px] font-extrabold">
                  {docDetail.chapters.reduce(
                    (acc, ch) => acc + ch.articles.length,
                    0
                  )}{" "}
                  Điều • {docDetail.document.clause_count} Khoản
                </span>
              </div>

              <div className="relative">
                <Search className="w-3.5 h-3.5 sl-text-muted absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={tocSearch}
                  onChange={(e) => setTocSearch(e.target.value)}
                  placeholder="Tìm số Điều hoặc tiêu đề..."
                  className="w-full pl-8 pr-3 py-1.5 rounded-xl sl-input border text-xs outline-none"
                />
              </div>
            </div>

            <div className="max-h-[calc(100vh-240px)] overflow-y-auto p-3 space-y-2.5">
              {docDetail.chapters.map((chapter) => {
                const isCollapsed = !!collapsedChapters[chapter.chapter_number];
                const filteredArticles = chapter.articles.filter((art) => {
                  if (!tocSearch.trim()) return true;
                  const kw = tocSearch.toLowerCase();
                  return (
                    `điều ${art.article_number}`.includes(kw) ||
                    art.article_title.toLowerCase().includes(kw)
                  );
                });

                if (tocSearch.trim() && filteredArticles.length === 0) {
                  return null;
                }

                return (
                  <div
                    key={chapter.chapter_number}
                    className="rounded-xl border sl-border overflow-hidden"
                  >
                    <button
                      type="button"
                      onClick={() => toggleChapter(chapter.chapter_number)}
                      className="w-full flex items-center justify-between gap-2 px-3.5 py-2.5 sl-muted-box text-left transition cursor-pointer"
                    >
                      <div>
                        <div className="text-[11px] font-extrabold uppercase tracking-wider sl-text-secondary">
                          {chapter.chapter_number}
                        </div>
                        <div className="text-xs font-bold sl-text-primary line-clamp-1">
                          {chapter.chapter_title}
                        </div>
                      </div>
                      {isCollapsed ? (
                        <ChevronRight className="w-4 h-4 sl-text-muted shrink-0" />
                      ) : (
                        <ChevronDown className="w-4 h-4 sl-text-muted shrink-0" />
                      )}
                    </button>

                    {!isCollapsed && (
                      <div className="divide-y sl-border sl-surface">
                        {filteredArticles.map((article) => {
                          const isSelected =
                            activeArticle === article.article_number;
                          return (
                            <button
                              key={article.article_number}
                              type="button"
                              onClick={() =>
                                scrollToArticle(article.article_number)
                              }
                              className={`w-full text-left px-3.5 py-2.5 text-xs transition flex items-start gap-2 cursor-pointer ${
                                isSelected
                                  ? "bg-[#075985] text-[#bae6fd] font-bold border-l-4 border-[#0ea5e9]"
                                  : "sl-text-primary hover:opacity-85"
                              }`}
                            >
                              <span className="shrink-0 font-extrabold">
                                Điều {article.article_number}.
                              </span>
                              <span className="line-clamp-2">
                                {article.article_title}
                              </span>
                            </button>
                          );
                        })}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </aside>

          {/* CỘT PHẢI: TOÀN VĂN VĂN BẢN PHÁP LUẬT */}
          <div
            ref={readerContentRef}
            onClick={handleContentClick}
            className="lg:col-span-8 space-y-5"
          >
            {/* Hộp Thể thức Hành chính Đầu Văn bản */}
            <div className="sl-surface rounded-2xl border overflow-hidden">
              <div className="bg-[#075985] text-white px-6 py-4 flex flex-wrap items-center justify-between gap-3 border-b border-[#bae6fd]/25">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="px-2.5 py-0.5 rounded-lg bg-[#bae6fd] text-[#082f49] text-xs font-extrabold">
                    {docDetail.document.doc_number}
                  </span>
                  <span className="px-2.5 py-0.5 rounded-lg bg-[#0ea5e9]/25 text-[#e0f2fe] text-xs font-bold border border-[#bae6fd]/35">
                    {docDetail.document.doc_type}
                  </span>
                  <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-lg bg-[#082f49] text-[#bae6fd] text-xs">
                    <Landmark className="w-3 h-3" />
                    {docDetail.document.issuing_body}
                  </span>
                </div>

                <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-[#bae6fd]/20 text-[#bae6fd] border border-[#bae6fd]/40 text-xs font-bold">
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  {docDetail.document.status}
                </span>
              </div>

              <div className="p-6 space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-center text-xs pb-4 border-b sl-border">
                  <div className="space-y-1">
                    <div className="font-extrabold uppercase sl-text-primary">
                      {docDetail.document.issuing_body}
                    </div>
                    <div className="w-20 h-0.5 bg-[#075985] dark:bg-[#bae6fd] mx-auto opacity-40" />
                    <div className="sl-text-secondary font-semibold">
                      Số: {docDetail.document.doc_number}
                    </div>
                  </div>
                  <div className="space-y-1">
                    <div className="font-extrabold uppercase sl-text-primary">
                      CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM
                    </div>
                    <div className="font-bold sl-text-secondary">
                      Độc lập - Tự do - Hạnh phúc
                    </div>
                    <div className="w-28 h-0.5 bg-[#075985] dark:bg-[#bae6fd] mx-auto opacity-40" />
                    <div className="sl-text-muted italic">
                      Ban hành: {formatDateVN(docDetail.document.issued_date)} •
                      Hiệu lực:{" "}
                      {formatDateVN(docDetail.document.effective_date)}
                    </div>
                  </div>
                </div>

                <div className="text-center space-y-1.5">
                  <div className="text-xs font-extrabold uppercase tracking-widest sl-text-secondary">
                    {docDetail.document.doc_type}
                  </div>
                  <h1 className="text-lg sm:text-xl font-extrabold sl-text-primary leading-snug max-w-3xl mx-auto">
                    {docDetail.document.title}
                  </h1>
                </div>

                {docDetail.document.summary && (
                  <p className="text-xs sm:text-sm sl-text-secondary leading-relaxed sl-elevated p-4 rounded-xl border">
                    {docDetail.document.summary}
                  </p>
                )}
              </div>
            </div>

            {/* Danh sách Chương & Điều */}
            {docDetail.chapters.map((chapter) => (
              <div key={chapter.chapter_number} className="space-y-4">
                <div className="bg-[#075985] text-white rounded-2xl px-5 py-3.5 shadow-sm border border-[#bae6fd]/30 flex items-center justify-between">
                  <div>
                    <div className="text-[11px] font-extrabold uppercase tracking-widest text-[#bae6fd]">
                      {chapter.chapter_number}
                    </div>
                    <div className="text-sm sm:text-base font-bold text-white">
                      {chapter.chapter_title}
                    </div>
                  </div>
                  <span className="text-xs text-[#bae6fd]/85 font-semibold">
                    {chapter.articles.length} Điều
                  </span>
                </div>

                {chapter.articles.map((article) => {
                  const isArticleHighlighted =
                    activeArticle === article.article_number;

                  return (
                    <section
                      key={article.article_number}
                      id={`article-${article.article_number}`}
                      className={`sl-surface rounded-2xl border transition p-5 sm:p-6 ${
                        isArticleHighlighted
                          ? "border-[#0ea5e9] dark:border-[#bae6fd] ring-2 ring-[#0ea5e9]/35"
                          : ""
                      }`}
                    >
                      <div className="border-b sl-border pb-3 mb-4 flex flex-wrap items-center justify-between gap-2">
                        <h2 className="text-base sm:text-lg font-extrabold sl-text-primary flex items-center gap-2">
                          <span className="px-2.5 py-0.5 rounded-lg bg-[#075985] text-[#bae6fd] text-xs sm:text-sm font-extrabold">
                            Điều {article.article_number}
                          </span>
                          <span>{article.article_title}</span>
                        </h2>
                        <span className="text-xs sl-text-muted font-semibold">
                          {article.clauses.length} khoản
                        </span>
                      </div>

                      <div className="space-y-3.5">
                        {article.clauses.map((clause) => {
                          const isClauseHighlighted =
                            highlightedArticle === article.article_number &&
                            highlightedClause === clause.clause_number;

                          return (
                            <div
                              key={clause.id}
                              id={`clause-${article.article_number}-${clause.clause_number}`}
                              className={`rounded-xl p-4 border transition ${
                                isClauseHighlighted
                                  ? "bg-amber-500/10 border-amber-500 ring-2 ring-amber-400/30"
                                  : "sl-elevated"
                              }`}
                            >
                              <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                                <span className="inline-flex items-center px-2.5 py-0.5 rounded-md sl-badge-ice font-bold text-xs">
                                  Khoản {clause.clause_number}
                                </span>

                                <div className="flex items-center gap-2">
                                  {clause.previous_version_text && (
                                    <button
                                      type="button"
                                      onClick={() => onOpenClauseInDiff(clause)}
                                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-bold bg-amber-500/15 text-amber-800 dark:text-amber-300 border border-amber-500/30 transition cursor-pointer"
                                    >
                                      <FileDiff className="w-3.5 h-3.5" />
                                      <span>Sửa đổi bổ sung</span>
                                    </button>
                                  )}
                                </div>
                              </div>

                              <div
                                className={`sl-text-primary ${fontClass} leading-relaxed font-serif`}
                                dangerouslySetInnerHTML={{
                                  __html: clause.content_html,
                                }}
                              />
                            </div>
                          );
                        })}
                      </div>
                    </section>
                  );
                })}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 3. POPUP XEM NHANH ĐIỀU KHOẢN DẪN CHIẾU CÓ MŨI TÊN CHỈ TRỰC TIẾP CẠNH ĐIỀU KHOẢN (.legal-ref) */}
      {floatingRef.visible && (
        <div
          ref={popoverRef}
          style={{
            top: `${floatingRef.top}px`,
            left: `${floatingRef.left}px`,
          }}
          className="fixed z-50 w-[380px] max-w-[92vw] sl-surface rounded-2xl shadow-2xl border-2 border-[#075985] dark:border-[#bae6fd] transition-all duration-150"
        >
          {/* Mũi tên nhỏ chỉ trực tiếp vào từ dẫn chiếu */}
          {floatingRef.placement === "right" && (
            <div
              style={{ top: `${floatingRef.arrowOffset - 7}px` }}
              className="absolute -left-[9px] w-4 h-4 rotate-45 bg-[#075985] border-l-2 border-b-2 border-[#075985] dark:border-[#bae6fd]"
            />
          )}
          {floatingRef.placement === "left" && (
            <div
              style={{ top: `${floatingRef.arrowOffset - 7}px` }}
              className="absolute -right-[9px] w-4 h-4 rotate-45 bg-[#075985] border-r-2 border-t-2 border-[#075985] dark:border-[#bae6fd]"
            />
          )}
          {floatingRef.placement === "bottom" && (
            <div
              style={{ left: `${floatingRef.arrowOffset - 7}px` }}
              className="absolute -top-[9px] w-4 h-4 rotate-45 bg-[#075985] border-l-2 border-t-2 border-[#075985] dark:border-[#bae6fd]"
            />
          )}
          {floatingRef.placement === "top" && (
            <div
              style={{ left: `${floatingRef.arrowOffset - 7}px` }}
              className="absolute -bottom-[9px] w-4 h-4 rotate-45 sl-surface border-r-2 border-b-2 border-[#075985] dark:border-[#bae6fd]"
            />
          )}

          {/* Header Popup */}
          <div className="relative bg-[#075985] text-white px-4 py-2.5 rounded-t-[14px] flex items-center justify-between gap-2 border-b border-[#bae6fd]/30">
            <div className="flex items-center gap-2">
              <span className="px-2 py-0.5 rounded-md bg-[#bae6fd] text-[#082f49] text-[11px] font-extrabold">
                {floatingRef.clauseNumber
                  ? `Khoản ${floatingRef.clauseNumber} `
                  : ""}
                Điều {floatingRef.articleNumber}
              </span>
              <span className="text-xs font-semibold text-[#bae6fd] truncate max-w-[170px]">
                {floatingRef.docNumber}
              </span>
            </div>
            <button
              type="button"
              onClick={closeFloatingRef}
              className="p-1 rounded-lg hover:bg-[#082f49]/40 text-[#bae6fd] transition cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="p-3.5 max-h-64 overflow-y-auto space-y-2.5">
            {floatingRef.loading ? (
              <div className="py-6 flex flex-col items-center justify-center gap-2 sl-text-muted">
                <Loader2 className="w-5 h-5 animate-spin sl-text-secondary" />
                <span className="text-xs">Đang tải điều khoản...</span>
              </div>
            ) : floatingRef.error ? (
              <div className="text-xs text-rose-600 bg-rose-500/10 p-3 rounded-xl">
                {floatingRef.error}
              </div>
            ) : floatingRef.data && floatingRef.data.found ? (
              <>
                <div className="border-b sl-border pb-2 flex items-start justify-between gap-2">
                  <div>
                    <div className="text-xs font-bold sl-text-primary">
                      Điều {floatingRef.data.article_number}.{" "}
                      {floatingRef.data.article_title}
                    </div>
                    <div className="text-[11px] sl-text-muted line-clamp-1">
                      {floatingRef.data.doc_title}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() =>
                      handleJumpToReferencedClause(
                        floatingRef.data!.doc_number,
                        floatingRef.data!.article_number
                      )
                    }
                    className="inline-flex items-center gap-1 px-2 py-1 rounded-lg bg-[#075985] text-[#bae6fd] text-[11px] font-bold shrink-0 cursor-pointer"
                  >
                    <span>Đi tới</span>
                    <ArrowUpRight className="w-3 h-3" />
                  </button>
                </div>

                <div className="space-y-2">
                  {floatingRef.data.clauses.map((c) => (
                    <div
                      key={c.id}
                      className="p-2.5 rounded-xl sl-elevated border text-xs sl-text-primary leading-relaxed font-serif"
                    >
                      <span className="font-sans font-bold sl-text-secondary mr-1.5">
                        Khoản {c.clause_number}:
                      </span>
                      <span>{c.content_raw}</span>
                    </div>
                  ))}
                </div>
              </>
            ) : (
              <div className="text-xs sl-text-muted sl-elevated p-3 rounded-xl">
                {floatingRef.data?.message ||
                  "Không tìm thấy dữ liệu cho điều khoản này."}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
