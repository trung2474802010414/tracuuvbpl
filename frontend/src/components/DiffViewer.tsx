import React, { useMemo, useState, useEffect, useRef } from "react";
import {
  diff_match_patch,
  DIFF_DELETE,
  DIFF_INSERT,
  DIFF_EQUAL,
} from "diff-match-patch";
import {
  FileDiff,
  ArrowLeftRight,
  RotateCcw,
  PlusCircle,
  MinusCircle,
  Equal,
  Search,
  X,
  Loader2,
  History,
} from "lucide-react";
import {
  fetchDiffHistoryDocIds,
  fetchDocumentDetail,
  searchLegalClauses,
} from "../api/client";
import type {
  LegalClause,
  LegalDocument,
  SearchResultItem,
} from "../types/legal";

interface DiffViewerProps {
  allClauses: LegalClause[];
  documents: LegalDocument[];
  initialClause: LegalClause | null;
}

const EXCLUDED_DOC_TYPES = new Set([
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

const BASIC_DOC_TYPES = [
  "Hiến pháp",
  "Bộ luật",
  "Luật",
  "Nghị định",
  "Nghị quyết",
  "Nghị quyết liên tịch",
  "Quyết định",
  "Thông tư",
  "Thông tư liên tịch",
  "Thông tư liên bộ",
  "Chỉ thị",
  "Công văn",
];

const BASIC_STATUSES = [
  "Còn hiệu lực",
  "Hết hiệu lực",
  "Hết hiệu lực một phần",
  "Chưa có hiệu lực",
];

function foldVN(text: string): string {
  return (text || "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[đĐ]/g, "d")
    .toLowerCase()
    .trim();
}

export const DiffViewer: React.FC<DiffViewerProps> = ({
  allClauses,
  documents,
  initialClause,
}) => {
  const clausesWithHistory = useMemo(
    () => allClauses.filter((c) => Boolean(c.previous_version_text)),
    [allClauses]
  );

  const defaultSelectedClause =
    initialClause ??
    (clausesWithHistory.length > 0
      ? clausesWithHistory[0]
      : allClauses[0] ?? null);

  const [selectedPresetId, setSelectedPresetId] = useState<number>(
    defaultSelectedClause?.id ?? 0
  );
  const [activeClause, setActiveClause] = useState<LegalClause | null>(
    defaultSelectedClause
  );

  // Tìm kiếm & bộ lọc cơ bản
  const [searchText, setSearchText] = useState<string>("");
  const [filterDocType, setFilterDocType] = useState<string>("");
  const [filterStatus, setFilterStatus] = useState<string>("");
  const [onlyWithHistory, setOnlyWithHistory] = useState<boolean>(false);
  const [selectedDocId, setSelectedDocId] = useState<string>("");
  const [docClauses, setDocClauses] = useState<LegalClause[]>([]);
  const [loadingDocClauses, setLoadingDocClauses] = useState<boolean>(false);
  const [remoteHistoryDocIds, setRemoteHistoryDocIds] = useState<number[]>([]);
  const [totalHistoryClauses, setTotalHistoryClauses] = useState<number>(0);

  useEffect(() => {
    let active = true;
    fetchDiffHistoryDocIds()
      .then((res) => {
        if (!active) return;
        setRemoteHistoryDocIds(res.document_ids || []);
        setTotalHistoryClauses(res.total_clauses || 0);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [documents.length]);

  // Kết quả tìm kiếm sâu theo nội dung điều khoản
  const [clauseSearchResults, setClauseSearchResults] = useState<
    SearchResultItem[]
  >([]);
  const [searchingClauses, setSearchingClauses] = useState<boolean>(false);
  const [searchedKeyword, setSearchedKeyword] = useState<string>("");

  const [onlyChangedLines, setOnlyChangedLines] = useState<boolean>(false);
  const oldTextareaRef = useRef<HTMLTextAreaElement | null>(null);
  const newTextareaRef = useRef<HTMLTextAreaElement | null>(null);
  const activeDragSideRef = useRef<"old" | "new" | null>(null);

  useEffect(() => {
    const clearDrag = () => {
      activeDragSideRef.current = null;
    };
    window.addEventListener("pointerup", clearDrag);
    window.addEventListener("pointercancel", clearDrag);

    const leftEl = oldTextareaRef.current;
    const rightEl = newTextareaRef.current;
    if (!leftEl || !rightEl || typeof ResizeObserver === "undefined") {
      return () => {
        window.removeEventListener("pointerup", clearDrag);
        window.removeEventListener("pointercancel", clearDrag);
      };
    }

    const observer = new ResizeObserver((entries) => {
      for (const entry of entries) {
        const target = entry.target as HTMLTextAreaElement;
        const side: "old" | "new" = target === leftEl ? "old" : "new";
        if (activeDragSideRef.current && activeDragSideRef.current !== side) {
          continue;
        }
        const peer = side === "old" ? rightEl : leftEl;
        const targetH = Math.round(target.offsetHeight);
        if (targetH > 0 && Math.abs(peer.offsetHeight - targetH) >= 2) {
          peer.style.height = `${targetH}px`;
        }
      }
    });

    observer.observe(leftEl);
    observer.observe(rightEl);

    return () => {
      observer.disconnect();
      window.removeEventListener("pointerup", clearDrag);
      window.removeEventListener("pointercancel", clearDrag);
    };
  }, []);

  const [oldLabel, setOldLabel] = useState<string>(
    "Quy định trước sửa đổi (Phiên bản cũ)"
  );
  const [newLabel, setNewLabel] = useState<string>(
    "Quy định sửa đổi, bổ sung (Phiên bản hiện hành)"
  );
  const [oldText, setOldText] = useState<string>(
    defaultSelectedClause?.previous_version_text || ""
  );
  const [newText, setNewText] = useState<string>(
    defaultSelectedClause?.content_raw ||
      "Nhập nội dung quy định sửa đổi, bổ sung tại đây..."
  );

  const resolveOldLabel = (target: LegalClause): string => {
    if (target.doc_number === "168/2024/NĐ-CP") {
      return "Quy định trước sửa đổi: Nghị định 100/2019/NĐ-CP (NĐ 123/2021/NĐ-CP)";
    }
    const parentDoc = docById.get(target.document_id);
    const replaced = parentDoc?.replaced_documents?.filter(Boolean) || [];
    if (target.previous_version_text && replaced.length > 0) {
      return `Quy định trước sửa đổi (từ ${replaced.slice(0, 2).join(", ")})`;
    }
    return "Quy định trước sửa đổi";
  };

  const applyClauseToDiff = (target: LegalClause) => {
    setSelectedPresetId(target.id);
    setActiveClause(target);
    setOldText(target.previous_version_text || "");
    setNewText(target.content_raw);
    setOldLabel(resolveOldLabel(target));
    setNewLabel(
      `Quy định sửa đổi, bổ sung: [${target.doc_number}] Khoản ${target.clause_number} Điều ${target.article_number}`
    );
  };

  useEffect(() => {
    if (initialClause) {
      setSelectedPresetId(initialClause.id);
      setActiveClause(initialClause);
      setOldText(initialClause.previous_version_text || "");
      setNewText(initialClause.content_raw);
      setOldLabel(
        initialClause.doc_number === "168/2024/NĐ-CP"
          ? "Quy định trước sửa đổi: Nghị định 100/2019/NĐ-CP (NĐ 123/2021/NĐ-CP)"
          : "Quy định trước sửa đổi"
      );
      setNewLabel(
        `Quy định sửa đổi, bổ sung: [${initialClause.doc_number}] Khoản ${initialClause.clause_number} Điều ${initialClause.article_number}`
      );
    } else if (!activeClause && defaultSelectedClause) {
      applyClauseToDiff(defaultSelectedClause);
    }
  }, [initialClause, defaultSelectedClause, activeClause]);

  const docById = useMemo(() => {
    const map = new Map<number, LegalDocument>();
    for (const d of documents) {
      map.set(d.id, d);
    }
    return map;
  }, [documents]);

  const historyDocIds = useMemo(() => {
    const ids = new Set<number>(remoteHistoryDocIds);
    for (const c of clausesWithHistory) {
      ids.add(c.document_id);
    }
    return ids;
  }, [clausesWithHistory, remoteHistoryDocIds]);

  const availableDocTypes = useMemo(() => {
    const set = new Set<string>(BASIC_DOC_TYPES);
    for (const d of documents) {
      const dt = (d.doc_type || "").trim();
      if (dt && !EXCLUDED_DOC_TYPES.has(dt)) set.add(dt);
    }
    return Array.from(set);
  }, [documents]);

  const { filteredDocuments, totalMatchedDocuments } = useMemo(() => {
    const kw = foldVN(searchText);
    const matched: LegalDocument[] = [];
    let totalMatched = 0;
    for (const d of documents) {
      if (EXCLUDED_DOC_TYPES.has((d.doc_type || "").trim())) continue;
      if (filterDocType && d.doc_type !== filterDocType) continue;
      if (filterStatus) {
        const stLower = (d.status || "").toLowerCase();
        if (!stLower.includes(filterStatus.toLowerCase())) continue;
      }
      if (onlyWithHistory && !historyDocIds.has(d.id)) continue;
      if (kw) {
        const hay = foldVN(`${d.doc_number} ${d.title}`);
        if (!hay.includes(kw)) continue;
      }
      totalMatched += 1;
      if (matched.length < 250) {
        matched.push(d);
      }
    }
    return { filteredDocuments: matched, totalMatchedDocuments: totalMatched };
  }, [
    documents,
    filterDocType,
    filterStatus,
    onlyWithHistory,
    historyDocIds,
    searchText,
  ]);

  const filteredPresets = useMemo(() => {
    const kw = foldVN(searchText);
    return allClauses.filter((c) => {
      if (onlyWithHistory && !c.previous_version_text) return false;
      const doc = docById.get(c.document_id);
      if (filterDocType && doc && doc.doc_type !== filterDocType) return false;
      if (filterStatus && doc) {
        const stLower = (doc.status || "").toLowerCase();
        if (!stLower.includes(filterStatus.toLowerCase())) return false;
      }
      if (kw) {
        const hay = foldVN(
          `${c.doc_number} ${c.doc_title} dieu ${c.article_number} khoan ${c.clause_number} ${c.article_title} ${c.content_raw.slice(0, 300)}`
        );
        if (!hay.includes(kw)) return false;
      }
      return true;
    });
  }, [
    allClauses,
    docById,
    filterDocType,
    filterStatus,
    onlyWithHistory,
    searchText,
  ]);

  const displayedDocClauses = useMemo(() => {
    const base = selectedDocId ? docClauses : filteredPresets;
    if (!selectedDocId) return base;
    const kw = foldVN(searchText);
    const narrowed = base.filter((c) => {
      if (onlyWithHistory && !c.previous_version_text) return false;
      if (!kw) return true;
      const hay = foldVN(
        `dieu ${c.article_number} khoan ${c.clause_number} ${c.article_title} ${c.content_raw}`
      );
      return hay.includes(kw);
    });
    return narrowed.length > 0 ? narrowed : base;
  }, [selectedDocId, docClauses, filteredPresets, searchText, onlyWithHistory]);

  const handleSelectDocument = async (docIdStr: string) => {
    setSelectedDocId(docIdStr);
    if (!docIdStr) {
      setDocClauses([]);
      return;
    }
    const docIdNum = Number(docIdStr);
    if (!docIdNum) return;
    setLoadingDocClauses(true);
    try {
      const detail = await fetchDocumentDetail(docIdNum);
      const flat = detail.flat_clauses || [];
      setDocClauses(flat);
      if (flat.length > 0) {
        const preferred =
          flat.find((c) => Boolean(c.previous_version_text)) ?? flat[0];
        applyClauseToDiff(preferred);
      }
    } catch {
      setDocClauses([]);
    } finally {
      setLoadingDocClauses(false);
    }
  };

  const handleSelectPreset = (clauseId: number) => {
    const sourceList = selectedDocId ? docClauses : allClauses;
    const target =
      sourceList.find((c) => c.id === clauseId) ??
      allClauses.find((c) => c.id === clauseId) ??
      (activeClause?.id === clauseId ? activeClause : undefined);
    if (!target) return;
    applyClauseToDiff(target);
  };

  const handleDeepClauseSearch = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    const trimmed = searchText.trim();
    if (!trimmed) {
      setClauseSearchResults([]);
      setSearchedKeyword("");
      return;
    }
    setSearchingClauses(true);
    setSearchedKeyword(trimmed);
    try {
      const res = await searchLegalClauses({
        q: trimmed,
        doc_type: filterDocType || undefined,
        status: filterStatus || undefined,
        match_mode: "contains_words",
        sort_by: "relevance",
        limit: 25,
      });
      const list = onlyWithHistory
        ? res.results.filter((r) => Boolean(r.previous_version_text))
        : res.results;
      setClauseSearchResults(list);
    } catch {
      setClauseSearchResults([]);
    } finally {
      setSearchingClauses(false);
    }
  };

  const handleSelectSearchResult = (item: SearchResultItem) => {
    const converted: LegalClause = {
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
    applyClauseToDiff(converted);
  };

  const hasAnyBasicFilter = Boolean(
    searchText.trim() ||
      filterDocType ||
      filterStatus ||
      onlyWithHistory ||
      selectedDocId ||
      searchedKeyword
  );

  const handleResetFilters = () => {
    setSearchText("");
    setFilterDocType("");
    setFilterStatus("");
    setOnlyWithHistory(false);
    setSelectedDocId("");
    setDocClauses([]);
    setClauseSearchResults([]);
    setSearchedKeyword("");
  };

  const hasComparableOld =
    Boolean(oldText.trim()) &&
    !oldText.trim().startsWith("(Điều khoản này chưa có bản lưu quy định cũ");

  const { diffs, stats } = useMemo(() => {
    if (!hasComparableOld) {
      const newCount = (newText || "")
        .trim()
        .split(/\s+/)
        .filter(Boolean).length;
      return {
        diffs: [[DIFF_EQUAL, newText || ""]] as Array<[number, string]>,
        stats: {
          addedWords: 0,
          deletedWords: 0,
          unchangedWords: newCount,
          changedRate: 0,
        },
      };
    }

    // So khớp theo ranh giới từ (Word-level diff) để không bao giờ cắt đôi tiếng Việt (VD: "th" + "ực")
    const tokenToChar = new Map<string, string>();
    const charToToken: string[] = [];
    const encodeTokens = (text: string): string => {
      const tokens = text.match(/\S+|\s+/g) || [];
      let encoded = "";
      for (const tok of tokens) {
        let ch = tokenToChar.get(tok);
        if (!ch) {
          const code = 0x100 + charToToken.length;
          ch = String.fromCharCode(code);
          tokenToChar.set(tok, ch);
          charToToken.push(tok);
        }
        encoded += ch;
      }
      return encoded;
    };

    const chars1 = encodeTokens(oldText || "");
    const chars2 = encodeTokens(newText || "");

    const dmp = new diff_match_patch();
    const rawWordDiffs = dmp.diff_main(chars1, chars2, false);
    dmp.diff_cleanupSemantic(rawWordDiffs);

    const wordDiffs: Array<[number, string]> = rawWordDiffs.map(([op, chs]) => {
      let decoded = "";
      for (let i = 0; i < chs.length; i++) {
        const idx = chs.charCodeAt(i) - 0x100;
        decoded += charToToken[idx] ?? chs[i];
      }
      return [op, decoded];
    });

    // Gộp các khoảng trắng nhỏ nằm giữa 2 cụm thêm/xóa liên tiếp để highlight liền mạch, đỡ chớp nháy rối mắt
    const smoothed: Array<[number, string]> = [];
    for (let i = 0; i < wordDiffs.length; i++) {
      const [op, txt] = wordDiffs[i];
      const prev = smoothed[smoothed.length - 1];
      if (prev && prev[0] === op) {
        prev[1] += txt;
      } else {
        smoothed.push([op, txt]);
      }
    }

    let addedWords = 0;
    let deletedWords = 0;
    let unchangedWords = 0;

    for (const [op, text] of smoothed) {
      const count = text
        .trim()
        .split(/\s+/)
        .filter(Boolean).length;
      if (op === DIFF_INSERT) addedWords += count;
      else if (op === DIFF_DELETE) deletedWords += count;
      else if (op === DIFF_EQUAL) unchangedWords += count;
    }

    const total = Math.max(1, addedWords + deletedWords + unchangedWords);
    const changedRate = Math.round(((addedWords + deletedWords) / total) * 100);

    return {
      diffs: smoothed,
      stats: { addedWords, deletedWords, unchangedWords, changedRate },
    };
  }, [oldText, newText, hasComparableOld]);

  // Tách nội dung từng cột theo đoạn (\n) để ngắt dòng thoáng, dễ đọc hơn và hỗ trợ lọc chỉ đoạn có thay đổi
  const splitSideParagraphs = (side: "old" | "new") => {
    const paragraphs: Array<{
      hasChanges: boolean;
      segments: Array<{ op: number; text: string }>;
    }> = [{ hasChanges: false, segments: [] }];

    for (const [op, text] of diffs) {
      if (side === "old" && op === DIFF_INSERT) continue;
      if (side === "new" && op === DIFF_DELETE) continue;

      const lines = text.split("\n");
      lines.forEach((linePart, idx) => {
        if (idx > 0) {
          paragraphs.push({ hasChanges: false, segments: [] });
        }
        if (!linePart) return;
        const cur = paragraphs[paragraphs.length - 1];
        if (op !== DIFF_EQUAL && linePart.trim().length > 0) {
          cur.hasChanges = true;
        }
        cur.segments.push({ op, text: linePart });
      });
    }

    return paragraphs.filter(
      (p) => p.segments.length > 0 || paragraphs.length === 1
    );
  };

  const oldParagraphs = useMemo(
    () => (hasComparableOld ? splitSideParagraphs("old") : []),
    [diffs, hasComparableOld]
  );
  const newParagraphs = useMemo(
    () => splitSideParagraphs("new"),
    [diffs]
  );

  const presetWithHistoryFiltered = useMemo(
    () => displayedDocClauses.filter((c) => Boolean(c.previous_version_text)),
    [displayedDocClauses]
  );
  const presetOtherFiltered = useMemo(
    () =>
      displayedDocClauses
        .filter((c) => !c.previous_version_text)
        .slice(0, selectedDocId ? 250 : 60),
    [displayedDocClauses, selectedDocId]
  );

  return (
    <div className="sl-surface rounded-3xl border overflow-hidden">
      {/* HEADER SỬA ĐỔI BỔ SUNG ĐỒNG BỘ SÁNG/TỐI (#002941 & #B6DFED) */}
      <div className="sl-hero px-6 py-5 border-b space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
          <div className="space-y-1">
            <div className="inline-flex items-center gap-2 px-2.5 py-0.5 rounded-full bg-[#002941] text-[#B6DFED] text-[11px] font-extrabold uppercase tracking-wider">
              <FileDiff className="w-3.5 h-3.5" />
              <span>Theo dõi sửa đổi bổ sung</span>
            </div>
            <h2 className="text-xl font-extrabold sl-text-primary">
              Sửa Đổi, Bổ Sung Điều Khoản Pháp Luật
            </h2>
            <p className="text-xs sl-text-secondary font-medium">
              Hiển thị song song 2 cột nội dung đã bãi bỏ và nội dung được sửa
              đổi, bổ sung giữa hai thời kỳ hiệu lực
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => {
                const tempText = oldText;
                setOldText(newText);
                setNewText(tempText);
              }}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl sl-surface border sl-border-strong text-xs font-bold sl-text-primary hover:border-[#002941] transition cursor-pointer"
            >
              <ArrowLeftRight className="w-3.5 h-3.5" />
              <span>Đảo chiều</span>
            </button>

            <button
              type="button"
              onClick={() => {
                if (activeClause) applyClauseToDiff(activeClause);
                else handleSelectPreset(selectedPresetId);
              }}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl sl-surface border sl-border-strong text-xs font-bold sl-text-primary hover:border-[#002941] transition cursor-pointer"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              <span>Khôi phục gốc</span>
            </button>
          </div>
        </div>

        {/* TÌM KIẾM & BỘ LỌC CƠ BẢN */}
        <div className="sl-surface rounded-2xl border p-3.5 space-y-3 shadow-xs">
          <form
            onSubmit={handleDeepClauseSearch}
            className="grid grid-cols-1 md:grid-cols-12 gap-2.5 items-center"
          >
            <div className="md:col-span-5 flex items-center sl-input border rounded-xl px-3 py-1.5 gap-2">
              <Search className="w-4 h-4 sl-text-muted shrink-0" />
              <input
                type="text"
                value={searchText}
                onChange={(e) => setSearchText(e.target.value)}
                placeholder="Tìm số hiệu, tên văn bản, Điều/Khoản hoặc từ khóa..."
                className="w-full bg-transparent text-xs font-semibold sl-text-primary outline-none placeholder:opacity-65"
              />
              {searchText && (
                <button
                  type="button"
                  onClick={() => {
                    setSearchText("");
                    setClauseSearchResults([]);
                    setSearchedKeyword("");
                  }}
                  className="p-0.5 sl-text-muted hover:opacity-100 cursor-pointer"
                  title="Xóa từ khóa"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
              <button
                type="submit"
                disabled={searchingClauses}
                className="px-2.5 py-1 rounded-lg sl-btn-primary text-[11px] font-bold shrink-0 inline-flex items-center gap-1 cursor-pointer"
              >
                {searchingClauses ? (
                  <Loader2 className="w-3 h-3 animate-spin" />
                ) : null}
                <span>Tìm</span>
              </button>
            </div>

            <div className="md:col-span-2">
              <select
                value={filterDocType}
                onChange={(e) => setFilterDocType(e.target.value)}
                aria-label="Loại văn bản"
                className="w-full sl-input border rounded-xl px-2.5 py-2 text-xs font-bold outline-none cursor-pointer"
              >
                <option value="">Tất cả loại văn bản</option>
                {availableDocTypes.map((dt) => (
                  <option key={dt} value={dt}>
                    {dt}
                  </option>
                ))}
              </select>
            </div>

            <div className="md:col-span-2">
              <select
                value={filterStatus}
                onChange={(e) => setFilterStatus(e.target.value)}
                aria-label="Hiệu lực văn bản"
                className="w-full sl-input border rounded-xl px-2.5 py-2 text-xs font-bold outline-none cursor-pointer"
              >
                <option value="">Tất cả hiệu lực</option>
                {BASIC_STATUSES.map((st) => (
                  <option key={st} value={st}>
                    {st}
                  </option>
                ))}
              </select>
            </div>

            <div className="md:col-span-3 flex items-center gap-2">
              <button
                type="button"
                onClick={() => setOnlyWithHistory((prev) => !prev)}
                className={`flex-1 inline-flex items-center justify-center gap-1.5 px-2.5 py-2 rounded-xl text-xs font-bold border transition cursor-pointer ${
                  onlyWithHistory
                    ? "bg-[#002941] text-[#B6DFED] border-[#002941]"
                    : "sl-elevated sl-text-secondary sl-border hover:border-[#002941]"
                }`}
                title="Chỉ hiển thị các điều khoản đã có sẵn văn bản trước sửa đổi"
              >
                <History className="w-3.5 h-3.5 shrink-0" />
                <span className="truncate">Có bản trước sửa đổi</span>
              </button>

              {hasAnyBasicFilter && (
                <button
                  type="button"
                  onClick={handleResetFilters}
                  className="px-2.5 py-2 rounded-xl sl-elevated border sl-border text-xs font-bold sl-text-secondary hover:text-rose-600 transition cursor-pointer shrink-0"
                  title="Đặt lại bộ lọc"
                >
                  Đặt lại
                </button>
              )}
            </div>
          </form>

          {/* Chọn văn bản & Điều/Khoản */}
          <div className="grid grid-cols-1 md:grid-cols-12 gap-2.5 items-center">
            <div className="md:col-span-6 min-w-0">
              <select
                value={selectedDocId}
                onChange={(e) => handleSelectDocument(e.target.value)}
                aria-label="Chọn văn bản"
                className="w-full px-3 py-2 rounded-xl sl-input border text-xs font-bold outline-none cursor-pointer"
              >
                <option value="">
                  {onlyWithHistory
                    ? `Chọn văn bản có bản trước sửa đổi (${totalMatchedDocuments.toLocaleString("vi-VN")} văn bản${
                        totalHistoryClauses > 0
                          ? ` • ${totalHistoryClauses.toLocaleString("vi-VN")} điều khoản`
                          : ""
                      })`
                    : `Danh sách gợi ý (${filteredPresets.length} điều khoản) — hoặc chọn trong ${totalMatchedDocuments.toLocaleString("vi-VN")} văn bản`}
                </option>
                {filteredDocuments.map((d) => (
                  <option key={d.id} value={String(d.id)}>
                    [{d.doc_number}] {d.title}
                    {historyDocIds.has(d.id) ? " ★" : ""}
                  </option>
                ))}
              </select>
            </div>

            <div className="md:col-span-6 min-w-0 flex items-center gap-2">
              <select
                value={selectedPresetId}
                onChange={(e) => handleSelectPreset(Number(e.target.value))}
                aria-label="Chọn điều khoản"
                disabled={loadingDocClauses}
                className="w-full px-3 py-2 rounded-xl sl-input border text-xs font-bold outline-none cursor-pointer disabled:opacity-60"
              >
                {selectedDocId ? (
                  displayedDocClauses.length > 0 ? (
                    displayedDocClauses.map((c) => (
                      <option key={c.id} value={c.id}>
                        Điều {c.article_number} Khoản {c.clause_number} —{" "}
                        {c.article_title}
                        {c.previous_version_text ? " ★" : ""}
                      </option>
                    ))
                  ) : (
                    <option value={selectedPresetId}>
                      (Văn bản này chưa có điều khoản khớp)
                    </option>
                  )
                ) : (
                  <>
                    {activeClause &&
                      !displayedDocClauses.some(
                        (c) => c.id === activeClause.id
                      ) && (
                        <option value={activeClause.id}>
                          [{activeClause.doc_number}] Điều{" "}
                          {activeClause.article_number} Khoản{" "}
                          {activeClause.clause_number} —{" "}
                          {activeClause.article_title}
                        </option>
                      )}
                    {presetWithHistoryFiltered.length > 0 && (
                      <optgroup label="Điều khoản có lịch sử sửa đổi bổ sung">
                        {presetWithHistoryFiltered.map((c) => (
                          <option key={c.id} value={c.id}>
                            [{c.doc_number}] Điều {c.article_number} Khoản{" "}
                            {c.clause_number} — {c.article_title}
                          </option>
                        ))}
                      </optgroup>
                    )}
                    {presetOtherFiltered.length > 0 && (
                      <optgroup label="Các điều khoản khác trong hệ thống">
                        {presetOtherFiltered.map((c) => (
                          <option key={c.id} value={c.id}>
                            [{c.doc_number}] Điều {c.article_number} Khoản{" "}
                            {c.clause_number} — {c.article_title}
                          </option>
                        ))}
                      </optgroup>
                    )}
                    {presetWithHistoryFiltered.length === 0 &&
                      presetOtherFiltered.length === 0 && (
                        <option value={selectedPresetId}>
                          (Không có điều khoản gợi ý khớp — bấm Tìm để tra cứu
                          toàn kho)
                        </option>
                      )}
                  </>
                )}
              </select>
              {loadingDocClauses && (
                <Loader2 className="w-4 h-4 animate-spin sl-text-secondary shrink-0" />
              )}
            </div>
          </div>

          {/* Danh sách kết quả tìm sâu theo nội dung (khi người dùng bấm Tìm) */}
          {searchedKeyword && (
            <div className="pt-1 border-t sl-border space-y-2">
              <div className="flex items-center justify-between text-[11px] font-bold sl-text-secondary">
                <span>
                  {searchingClauses
                    ? `Đang tìm điều khoản chứa "${searchedKeyword}"...`
                    : `Tìm thấy ${clauseSearchResults.length} điều khoản phù hợp cho "${searchedKeyword}"`}
                </span>
                <button
                  type="button"
                  onClick={() => {
                    setClauseSearchResults([]);
                    setSearchedKeyword("");
                  }}
                  className="inline-flex items-center gap-1 sl-text-muted hover:opacity-100 cursor-pointer"
                >
                  <X className="w-3 h-3" />
                  <span>Đóng kết quả</span>
                </button>
              </div>
              {!searchingClauses && clauseSearchResults.length > 0 && (
                <div className="max-h-48 overflow-y-auto space-y-1.5 pr-1">
                  {clauseSearchResults.map((item) => {
                    const isCurrent = activeClause?.id === item.clause_id;
                    return (
                      <button
                        key={item.clause_id}
                        type="button"
                        onClick={() => handleSelectSearchResult(item)}
                        className={`w-full text-left px-3 py-2 rounded-xl border text-xs transition cursor-pointer flex items-start justify-between gap-2 ${
                          isCurrent
                            ? "bg-[#002941] text-[#B6DFED] border-[#002941]"
                            : "sl-elevated sl-border sl-text-primary hover:border-[#002941]"
                        }`}
                      >
                        <div className="min-w-0">
                          <div className="font-bold truncate">
                            [{item.doc_number}] Điều {item.article_number} Khoản{" "}
                            {item.clause_number} — {item.article_title}
                          </div>
                          <div
                            className={`text-[11px] truncate ${
                              isCurrent ? "text-[#B6DFED]/80" : "sl-text-muted"
                            }`}
                          >
                            {item.content_raw}
                          </div>
                        </div>
                        {item.previous_version_text && (
                          <span className="shrink-0 px-2 py-0.5 rounded-full text-[10px] font-extrabold bg-emerald-500/20 text-emerald-700 dark:text-emerald-300 border border-emerald-500/30">
                            Có bản cũ
                          </span>
                        )}
                      </button>
                    );
                  })}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      <div className="p-6 space-y-5">
        {/* THANH THỐNG KÊ MỨC ĐỘ SỬA ĐỔI BỔ SUNG */}
        <div className="sl-elevated border rounded-2xl p-3.5 flex flex-wrap items-center justify-between gap-2.5 text-xs font-bold">
          <div className="flex flex-wrap items-center gap-2.5">
            {hasComparableOld ? (
              <>
                <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl bg-[#002941] text-[#B6DFED]">
                  <span>Tỷ lệ thay đổi: {stats.changedRate}%</span>
                </div>
                <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-xl bg-rose-500/10 text-rose-700 dark:text-rose-300 border border-rose-500/25">
                  <MinusCircle className="w-3.5 h-3.5" />
                  <span>Lược bỏ: {stats.deletedWords} từ</span>
                </span>
                <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-xl bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border border-emerald-500/25">
                  <PlusCircle className="w-3.5 h-3.5" />
                  <span>Bổ sung mới: {stats.addedWords} từ</span>
                </span>
                <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-xl sl-muted-box border sl-text-secondary">
                  <Equal className="w-3.5 h-3.5" />
                  <span>Giữ nguyên: {stats.unchangedWords} từ</span>
                </span>
              </>
            ) : (
              <span className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl sl-muted-box border sl-text-secondary">
                Chưa có văn bản cũ để đối chiếu ({stats.unchangedWords} từ ở bản hiện hành)
              </span>
            )}
          </div>

          {hasComparableOld && (
            <button
              type="button"
              onClick={() => setOnlyChangedLines((p) => !p)}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold border transition cursor-pointer ${
                onlyChangedLines
                  ? "bg-[#002941] text-[#B6DFED] border-[#002941]"
                  : "sl-surface sl-border sl-text-secondary hover:border-[#002941]"
              }`}
            >
              <span>
                {onlyChangedLines
                  ? "Đang hiện riêng đoạn sửa đổi"
                  : "Chỉ hiện đoạn có thay đổi"}
              </span>
            </button>
          )}
        </div>

        {/* KHUNG NHẬP LIỆU 2 CỘT */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="rounded-2xl border sl-border overflow-hidden sl-elevated flex flex-col">
            <div className="px-4 py-2.5 bg-rose-500/10 border-b sl-border flex items-center justify-between">
              <span className="text-xs font-extrabold text-rose-700 dark:text-rose-300">
                {oldLabel}
              </span>
              <span className="text-[11px] sl-text-muted">
                Có thể sửa trực tiếp
              </span>
            </div>
            <textarea
              ref={oldTextareaRef}
              onPointerDown={() => {
                activeDragSideRef.current = "old";
              }}
              rows={5}
              value={oldText}
              onChange={(e) => setOldText(e.target.value)}
              className="w-full min-h-[130px] p-4 sl-input text-xs sm:text-sm leading-relaxed outline-none resize-y"
              placeholder="Điều khoản này chưa có bản lưu quy định cũ — dán nội dung quy định trước sửa đổi vào đây để đối chiếu..."
            />
          </div>

          <div className="rounded-2xl border sl-border overflow-hidden sl-elevated flex flex-col">
            <div className="px-4 py-2.5 bg-emerald-500/10 border-b sl-border flex items-center justify-between">
              <span className="text-xs font-extrabold text-emerald-700 dark:text-emerald-300">
                {newLabel}
              </span>
              <span className="text-[11px] sl-text-muted">
                Có thể sửa trực tiếp
              </span>
            </div>
            <textarea
              ref={newTextareaRef}
              onPointerDown={() => {
                activeDragSideRef.current = "new";
              }}
              rows={5}
              value={newText}
              onChange={(e) => setNewText(e.target.value)}
              className="w-full min-h-[130px] p-4 sl-input text-xs sm:text-sm leading-relaxed outline-none resize-y"
              placeholder="Nhập nội dung quy định sau sửa đổi, bổ sung..."
            />
          </div>
        </div>

        {/* KẾT QUẢ HIỂN THỊ SONG SONG 2 CỘT — DỊU MẮT, NGẮT ĐOẠN THOÁNG */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="rounded-2xl border sl-border overflow-hidden flex flex-col">
            <div className="bg-[#002941] text-rose-200 px-4 py-2.5 text-xs font-bold uppercase flex items-center justify-between">
              <span>Nội dung trước sửa đổi</span>
              <span className="text-[10px] font-medium normal-case text-rose-200/80">
                Màu đỏ gạch ngang = đã lược bỏ
              </span>
            </div>
            <div className="p-5 sl-elevated text-[14px] leading-7 flex-1">
              {!hasComparableOld ? (
                <p className="text-xs sl-text-muted italic leading-relaxed">
                  Điều khoản này chưa có bản lưu quy định cũ trong CSDL. Hãy dán
                  văn bản cũ vào ô nhập liệu bên trái phía trên để hệ thống tự
                  động đánh dấu các điểm đã lược bỏ và sửa đổi.
                </p>
              ) : (
                oldParagraphs
                  .filter((p) => !onlyChangedLines || p.hasChanges)
                  .map((para, pIdx) => (
                    <p
                      key={pIdx}
                      className={`mb-2.5 last:mb-0 ${
                        para.hasChanges
                          ? "pl-2.5 border-l-2 border-rose-400/50"
                          : ""
                      }`}
                    >
                      {para.segments.map((seg, sIdx) =>
                        seg.op === DIFF_DELETE ? (
                          <del
                            key={sIdx}
                            className="bg-rose-500/12 dark:bg-rose-500/20 text-rose-800 dark:text-rose-200 line-through decoration-rose-500/60 rounded px-0.5"
                          >
                            {seg.text}
                          </del>
                        ) : (
                          <span key={sIdx} className="sl-text-primary">
                            {seg.text}
                          </span>
                        )
                      )}
                    </p>
                  ))
              )}
              {hasComparableOld &&
                onlyChangedLines &&
                oldParagraphs.every((p) => !p.hasChanges) && (
                  <p className="text-xs sl-text-muted italic">
                    Không có đoạn nào bị lược bỏ.
                  </p>
                )}
            </div>
          </div>

          <div className="rounded-2xl border sl-border overflow-hidden flex flex-col">
            <div className="bg-[#002941] text-emerald-200 px-4 py-2.5 text-xs font-bold uppercase flex items-center justify-between">
              <span>Nội dung sửa đổi, bổ sung</span>
              <span className="text-[10px] font-medium normal-case text-emerald-200/80">
                {hasComparableOld
                  ? "Nền xanh dịu = phần bổ sung / sửa mới"
                  : "Văn bản hiện hành"}
              </span>
            </div>
            <div className="p-5 sl-elevated text-[14px] leading-7 flex-1">
              {newParagraphs
                .filter(
                  (p) => !hasComparableOld || !onlyChangedLines || p.hasChanges
                )
                .map((para, pIdx) => (
                  <p
                    key={pIdx}
                    className={`mb-2.5 last:mb-0 ${
                      hasComparableOld && para.hasChanges
                        ? "pl-2.5 border-l-2 border-emerald-500/50"
                        : ""
                    }`}
                  >
                    {para.segments.map((seg, sIdx) =>
                      hasComparableOld && seg.op === DIFF_INSERT ? (
                        <ins
                          key={sIdx}
                          className="bg-emerald-500/12 dark:bg-emerald-500/20 text-emerald-950 dark:text-emerald-100 rounded px-0.5 border-b border-emerald-500/45 no-underline"
                        >
                          {seg.text}
                        </ins>
                      ) : (
                        <span key={sIdx} className="sl-text-primary">
                          {seg.text}
                        </span>
                      )
                    )}
                  </p>
                ))}
              {hasComparableOld &&
                onlyChangedLines &&
                newParagraphs.every((p) => !p.hasChanges) && (
                  <p className="text-xs sl-text-muted italic">
                    Không có đoạn nào được bổ sung mới.
                  </p>
                )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
