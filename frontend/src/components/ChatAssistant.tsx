import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  Bot,
  BookOpen,
  CheckCircle2,
  Headset,
  KeyRound,
  Loader2,
  Lock,
  LogOut,
  Maximize2,
  MessageSquareText,
  Minimize2,
  RefreshCw,
  Send,
  Settings,
  ShieldCheck,
  Sparkles,
  User,
  UserCheck,
  X,
} from "lucide-react";
import {
  fetchExpertConfig,
  fetchExpertSessionDetail,
  fetchExpertSessions,
  fetchVisitorChatSession,
  loginExpertConsole,
  requestExpertHandover,
  sendExpertDirectReply,
  sendVisitorChatMessage,
  switchSessionModeByExpert,
  updateExpertConfig,
} from "../api/client";
import type {
  ChatCitation,
  ChatMessage,
  ChatSessionDetail,
  ChatSessionSummary,
  ExpertConfigInfo,
} from "../types/legal";

interface ChatAssistantProps {
  isOpen: boolean;
  onToggleOpen: (open: boolean) => void;
  onOpenCitationInReader: (
    docId: number,
    articleNumber: number,
    clauseNumber: number
  ) => void;
  onNotify?: (msg: string) => void;
}

const STARTER_PROMPTS = [
  "Xe máy vượt đèn đỏ hiện nay bị phạt bao nhiêu?",
  "Người lao động nghỉ việc không báo trước có được không?",
  "Web hiện có bao nhiêu văn bản và có những chức năng gì?",
  "Tôi muốn liên hệ nhắn tin trực tiếp với Chuyên gia",
];

function getOrCreateSessionId(forceNew: boolean = false): string {
  const key = "smart_legal_chat_session_id";
  if (!forceNew) {
    const existing = window.localStorage.getItem(key);
    if (existing && existing.length >= 8) return existing;
  }
  const generated =
    "sl_" +
    Date.now().toString(36) +
    "_" +
    Math.random().toString(36).slice(2, 10);
  window.localStorage.setItem(key, generated);
  return generated;
}

function renderInlineSegments(line: string): React.ReactNode[] {
  const parts = line.split(/(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={idx} className="font-bold">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return (
        <code
          key={idx}
          className="px-1.5 py-0.5 rounded bg-[#002941]/10 dark:bg-[#B6DFED]/15 font-mono text-[11px]"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      return (
        <em key={idx} className="italic opacity-90">
          {part.slice(1, -1)}
        </em>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

function renderFormattedMessage(text: string): React.ReactNode {
  const lines = text.split("\n");
  return (
    <div className="space-y-1.5 leading-relaxed text-[13px]">
      {lines.map((rawLine, idx) => {
        const trimmed = rawLine.trim();
        if (!trimmed || trimmed === "---") {
          return <div key={idx} className="h-1" />;
        }
        const headingMatch = trimmed.match(/^#{1,4}\s+(.*)$/);
        if (headingMatch) {
          return (
            <div key={idx} className="font-extrabold pt-1 text-[13px]">
              {renderInlineSegments(headingMatch[1])}
            </div>
          );
        }
        const bulletMatch = trimmed.match(/^([-*•]|\d+\.)\s+(.*)$/);
        if (bulletMatch) {
          return (
            <div key={idx} className="flex items-start gap-2 pl-1">
              <span className="font-bold shrink-0 mt-0.5 opacity-80">
                {bulletMatch[1].length > 1 ? bulletMatch[1] : "•"}
              </span>
              <div className="flex-1">
                {renderInlineSegments(bulletMatch[2])}
              </div>
            </div>
          );
        }
        return <p key={idx}>{renderInlineSegments(trimmed)}</p>;
      })}
    </div>
  );
}

function formatTimeShort(iso: string): string {
  try {
    const d = new Date(iso);
    return d.toLocaleTimeString("vi-VN", {
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return "";
  }
}

export const ChatAssistant: React.FC<ChatAssistantProps> = ({
  isOpen,
  onToggleOpen,
  onOpenCitationInReader,
  onNotify,
}) => {
  const [sessionId, setSessionId] = useState<string>(() =>
    getOrCreateSessionId()
  );
  const [expanded, setExpanded] = useState<boolean>(false);
  const [viewMode, setViewMode] = useState<"visitor" | "expert">("visitor");

  // Visitor states
  const [visitorDetail, setVisitorDetail] = useState<ChatSessionDetail | null>(
    null
  );
  const [inputText, setInputText] = useState<string>("");
  const [sending, setSending] = useState<boolean>(false);
  const [showHandoverForm, setShowHandoverForm] = useState<boolean>(false);
  const [visitorName, setVisitorName] = useState<string>(
    () => window.localStorage.getItem("smart_legal_visitor_name") || ""
  );
  const [visitorContact, setVisitorContact] = useState<string>(
    () => window.localStorage.getItem("smart_legal_visitor_contact") || ""
  );
  const [handoverNote, setHandoverNote] = useState<string>("");
  const [unreadVisitorCount, setUnreadVisitorCount] = useState<number>(0);

  // Expert Console states
  const [expertToken, setExpertToken] = useState<string>(
    () => window.localStorage.getItem("smart_legal_expert_token") || ""
  );
  const [expertPasswordInput, setExpertPasswordInput] = useState<string>("");
  const [expertAuthError, setExpertAuthError] = useState<string>("");
  const [expertLoggingIn, setExpertLoggingIn] = useState<boolean>(false);
  const [expertTab, setExpertTab] = useState<"inbox" | "settings">("inbox");
  const [expertFilter, setExpertFilter] = useState<"all" | "needs_expert">(
    "all"
  );
  const [expertSessions, setExpertSessions] = useState<ChatSessionSummary[]>(
    []
  );
  const [selectedExpertSessionId, setSelectedExpertSessionId] = useState<
    string | null
  >(null);
  const [selectedExpertDetail, setSelectedExpertDetail] =
    useState<ChatSessionDetail | null>(null);
  const [expertReplyText, setExpertReplyText] = useState<string>("");
  const [expertSending, setExpertSending] = useState<boolean>(false);

  // Expert AI & Password config states
  const [expertConfig, setExpertConfig] = useState<ExpertConfigInfo | null>(
    null
  );
  const [apiKeyInput, setApiKeyInput] = useState<string>("");
  const [modelSelect, setModelSelect] = useState<string>("auto");
  const [newPasswordInput, setNewPasswordInput] = useState<string>("");
  const [savingConfig, setSavingConfig] = useState<boolean>(false);
  const [configFeedback, setConfigFeedback] = useState<string>("");

  const visitorEndRef = useRef<HTMLDivElement | null>(null);
  const expertEndRef = useRef<HTMLDivElement | null>(null);
  const lastVisitorMsgCountRef = useRef<number>(0);
  const lastExpertMsgCountRef = useRef<number>(0);

  // Load visitor session initially & poll for live Expert replies
  const loadVisitorSession = async (markRead: boolean) => {
    try {
      const data = await fetchVisitorChatSession(sessionId, markRead);
      setVisitorDetail(data);
      if (!markRead) {
        setUnreadVisitorCount(data.session.unread_for_visitor || 0);
      } else {
        setUnreadVisitorCount(0);
      }
    } catch (err) {
      console.error("Không thể đồng bộ phiên chat:", err);
    }
  };

  useEffect(() => {
    void loadVisitorSession(isOpen && viewMode === "visitor");
  }, [isOpen, viewMode, sessionId]);

  useEffect(() => {
    const mode = visitorDetail?.session.mode || "ai";
    const shouldPollFast =
      isOpen &&
      viewMode === "visitor" &&
      (mode === "waiting_expert" || mode === "expert_active");
    const shouldPollBackground =
      !isOpen && (mode === "waiting_expert" || mode === "expert_active");

    if (!shouldPollFast && !shouldPollBackground) return;

    const intervalMs = shouldPollFast ? 2500 : 5000;
    const timer = window.setInterval(() => {
      void loadVisitorSession(isOpen && viewMode === "visitor");
    }, intervalMs);
    return () => window.clearInterval(timer);
  }, [isOpen, viewMode, visitorDetail?.session.mode]);

  // Auto-scroll visitor chat when message count increases
  useEffect(() => {
    const count = visitorDetail?.messages.length ?? 0;
    if (count > lastVisitorMsgCountRef.current) {
      visitorEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }
    lastVisitorMsgCountRef.current = count;
  }, [visitorDetail?.messages.length]);

  // Expert Console polling (inbox + active conversation)
  const refreshExpertInbox = async (
    tokenToUse: string,
    activeId: string | null
  ) => {
    if (!tokenToUse) return;
    try {
      const list = await fetchExpertSessions(tokenToUse, expertFilter);
      setExpertSessions(list);
      const targetId =
        activeId && list.some((s) => s.session_id === activeId)
          ? activeId
          : list.length > 0
          ? list[0].session_id
          : null;
      if (targetId !== selectedExpertSessionId) {
        setSelectedExpertSessionId(targetId);
      }
      if (targetId && isOpen && viewMode === "expert" && expertTab === "inbox") {
        const detail = await fetchExpertSessionDetail(tokenToUse, targetId);
        setSelectedExpertDetail(detail);
      }
    } catch (err: unknown) {
      const status = (err as { response?: { status?: number } })?.response
        ?.status;
      if (status === 401) {
        setExpertToken("");
        window.localStorage.removeItem("smart_legal_expert_token");
      }
    }
  };

  useEffect(() => {
    if (!expertToken) return;
    void refreshExpertInbox(expertToken, selectedExpertSessionId);
    const intervalMs = isOpen && viewMode === "expert" ? 2500 : 8000;
    const timer = window.setInterval(() => {
      void refreshExpertInbox(expertToken, selectedExpertSessionId);
    }, intervalMs);
    return () => window.clearInterval(timer);
  }, [expertToken, isOpen, viewMode, expertTab, expertFilter, selectedExpertSessionId]);

  useEffect(() => {
    const count = selectedExpertDetail?.messages.length ?? 0;
    if (count > lastExpertMsgCountRef.current) {
      expertEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }
    lastExpertMsgCountRef.current = count;
  }, [selectedExpertDetail?.messages.length]);

  useEffect(() => {
    if (!expertToken || viewMode !== "expert" || expertTab !== "settings") {
      return;
    }
    fetchExpertConfig(expertToken)
      .then((cfg) => {
        setExpertConfig(cfg);
        setModelSelect(cfg.gemini_model || "auto");
      })
      .catch(() => {});
  }, [expertToken, viewMode, expertTab]);

  const totalExpertWaitingBadge = useMemo(() => {
    return expertSessions.reduce((acc, s) => {
      if (s.unread_for_expert > 0) return acc + s.unread_for_expert;
      if (s.mode === "waiting_expert") return acc + 1;
      return acc;
    }, 0);
  }, [expertSessions]);

  const handleSendVisitorMsg = async (overrideText?: string) => {
    const msg = (overrideText ?? inputText).trim();
    if (!msg || sending) return;
    if (!overrideText) setInputText("");
    setSending(true);
    try {
      const updated = await sendVisitorChatMessage({
        session_id: sessionId,
        message: msg,
        visitor_name: visitorName || undefined,
        visitor_contact: visitorContact || undefined,
      });
      setVisitorDetail(updated);
    } catch (err) {
      console.error("Gửi câu hỏi thất bại:", err);
      onNotify?.("Không thể gửi tin nhắn lúc này, vui lòng thử lại.");
    } finally {
      setSending(false);
    }
  };

  const handleConfirmHandover = async () => {
    setSending(true);
    try {
      if (visitorName.trim()) {
        window.localStorage.setItem(
          "smart_legal_visitor_name",
          visitorName.trim()
        );
      }
      if (visitorContact.trim()) {
        window.localStorage.setItem(
          "smart_legal_visitor_contact",
          visitorContact.trim()
        );
      }
      const updated = await requestExpertHandover({
        session_id: sessionId,
        action: "request_expert",
        visitor_name: visitorName.trim() || undefined,
        visitor_contact: visitorContact.trim() || undefined,
        note: handoverNote.trim() || undefined,
      });
      setVisitorDetail(updated);
      setShowHandoverForm(false);
      setHandoverNote("");
    } catch (err) {
      console.error("Không thể chuyển sang Chuyên gia:", err);
    } finally {
      setSending(false);
    }
  };

  const handleReturnToAI = async () => {
    setSending(true);
    try {
      const updated = await requestExpertHandover({
        session_id: sessionId,
        action: "return_to_ai",
      });
      setVisitorDetail(updated);
      setShowHandoverForm(false);
    } catch (err) {
      console.error("Không thể chuyển về AI:", err);
    } finally {
      setSending(false);
    }
  };

  const handleExpertLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!expertPasswordInput.trim() || expertLoggingIn) return;
    setExpertLoggingIn(true);
    setExpertAuthError("");
    try {
      const res = await loginExpertConsole(expertPasswordInput.trim());
      setExpertToken(res.token);
      window.localStorage.setItem("smart_legal_expert_token", res.token);
      setExpertPasswordInput("");
      setExpanded(true);
      await refreshExpertInbox(res.token, null);
    } catch {
      setExpertAuthError("Mật khẩu Chuyên gia chưa đúng.");
    } finally {
      setExpertLoggingIn(false);
    }
  };

  const handleSendExpertReply = async () => {
    if (
      !expertToken ||
      !selectedExpertSessionId ||
      !expertReplyText.trim() ||
      expertSending
    ) {
      return;
    }
    const textToSend = expertReplyText.trim();
    setExpertReplyText("");
    setExpertSending(true);
    try {
      const updated = await sendExpertDirectReply(expertToken, {
        session_id: selectedExpertSessionId,
        message: textToSend,
      });
      setSelectedExpertDetail(updated);
      await refreshExpertInbox(expertToken, selectedExpertSessionId);
      if (selectedExpertSessionId === sessionId) {
        setVisitorDetail(updated);
      }
    } catch (err) {
      console.error("Không thể gửi phản hồi Chuyên gia:", err);
      onNotify?.("Gửi phản hồi thất bại, vui lòng thử lại.");
    } finally {
      setExpertSending(false);
    }
  };

  const handleExpertSwitchMode = async (
    targetMode: "ai" | "expert_active"
  ) => {
    if (!expertToken || !selectedExpertSessionId) return;
    try {
      const updated = await switchSessionModeByExpert(expertToken, {
        session_id: selectedExpertSessionId,
        mode: targetMode,
      });
      setSelectedExpertDetail(updated);
      await refreshExpertInbox(expertToken, selectedExpertSessionId);
      if (selectedExpertSessionId === sessionId) {
        setVisitorDetail(updated);
      }
    } catch (err) {
      console.error("Không thể đổi chế độ hội thoại:", err);
    }
  };

  const handleSaveExpertConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!expertToken || savingConfig) return;
    setSavingConfig(true);
    setConfigFeedback("");
    try {
      const res = await updateExpertConfig(expertToken, {
        gemini_api_key: apiKeyInput.trim() || undefined,
        gemini_model: modelSelect,
        new_expert_password: newPasswordInput.trim() || undefined,
      });
      setExpertToken(res.token);
      window.localStorage.setItem("smart_legal_expert_token", res.token);
      setApiKeyInput("");
      setNewPasswordInput("");
      const refreshedCfg = await fetchExpertConfig(res.token);
      setExpertConfig(refreshedCfg);
      setConfigFeedback(res.message);
      onNotify?.(res.message);
    } catch (err: unknown) {
      const detail =
        (err as { response?: { data?: { detail?: string } } })?.response?.data
          ?.detail || "Không thể lưu cấu hình, vui lòng kiểm tra lại API Key.";
      setConfigFeedback(detail);
    } finally {
      setSavingConfig(false);
    }
  };

  const renderMessageItem = (
    msg: ChatMessage,
    allowExpertCTA: boolean
  ): React.ReactNode => {
    if (msg.sender_role === "system") {
      return (
        <div key={msg.id} className="flex justify-center my-2">
          <div className="px-3 py-1.5 rounded-xl bg-[#B6DFED]/35 border border-[#75bcd8]/40 text-[11px] sl-text-secondary text-center max-w-[92%]">
            {renderFormattedMessage(msg.content)}
          </div>
        </div>
      );
    }

    const isUser = msg.sender_role === "user";
    const isExpert = msg.sender_role === "expert";

    return (
      <div
        key={msg.id}
        className={`flex flex-col ${
          isUser ? "items-end" : "items-start"
        } space-y-1.5`}
      >
        {/* Nhãn người gửi */}
        <div className="flex items-center gap-1.5 px-1 text-[11px] sl-text-muted font-semibold">
          {isUser ? (
            <>
              <span>Bạn</span>
              <User className="w-3 h-3" />
            </>
          ) : isExpert ? (
            <>
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-600 text-white text-[10px] font-bold">
                <UserCheck className="w-3 h-3" />
                Chuyên gia Pháp lý
              </span>
              <span>{formatTimeShort(msg.created_at)}</span>
            </>
          ) : (
            <>
              <Bot className="w-3.5 h-3.5 text-[#0b4668] dark:text-[#B6DFED]" />
              <span>Trợ lý AI SmartLegal</span>
              <span>• {formatTimeShort(msg.created_at)}</span>
            </>
          )}
        </div>

        {/* Khung nội dung tin nhắn */}
        <div
          className={`max-w-[90%] rounded-2xl px-3.5 py-2.5 shadow-xs ${
            isUser
              ? "bg-[#002941] text-white rounded-tr-sm border border-[#B6DFED]/30"
              : isExpert
              ? "bg-emerald-50 dark:bg-emerald-950/50 text-emerald-950 dark:text-emerald-100 border-2 border-emerald-500/50 rounded-tl-sm"
              : "sl-surface border rounded-tl-sm"
          }`}
        >
          {renderFormattedMessage(msg.content)}

          {/* Danh sách căn cứ pháp lý trích xuất trực tiếp từ PostgreSQL */}
          {msg.citations && msg.citations.length > 0 && (
            <div className="mt-2.5 pt-2 border-t border-[#75bcd8]/35 space-y-1.5">
              <div className="text-[10px] font-extrabold uppercase tracking-wider sl-text-muted flex items-center gap-1">
                <BookOpen className="w-3 h-3" />
                Căn cứ trích xuất từ CSDL ({msg.citations.length}):
              </div>
              <div className="space-y-1">
                {msg.citations.map((cit: ChatCitation) => (
                  <button
                    key={cit.clause_id}
                    type="button"
                    onClick={() =>
                      onOpenCitationInReader(
                        cit.document_id,
                        cit.article_number,
                        cit.clause_number
                      )
                    }
                    className="w-full text-left p-2 rounded-xl sl-elevated border hover:border-[#002941] dark:hover:border-[#B6DFED] transition cursor-pointer group"
                    title="Bấm để mở đọc toàn văn điều khoản này trên web"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[11px] font-extrabold sl-text-primary group-hover:underline">
                        Điều {cit.article_number} Khoản {cit.clause_number} •{" "}
                        {cit.doc_number}
                      </span>
                      <span
                        className={`text-[10px] px-1.5 py-0.5 rounded font-bold shrink-0 ${
                          cit.status === "Còn hiệu lực"
                            ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
                            : "bg-amber-500/15 text-amber-700 dark:text-amber-300"
                        }`}
                      >
                        {cit.status}
                      </span>
                    </div>
                    <div className="text-[11px] sl-text-secondary line-clamp-1 mt-0.5">
                      {cit.article_title} — {cit.doc_title}
                    </div>
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Nút gợi ý chuyển sang nhắn tin trực tiếp với Chuyên gia khi gặp câu hỏi chuyên sâu */}
          {allowExpertCTA &&
            msg.suggest_expert &&
            visitorDetail?.session.mode === "ai" && (
              <div className="mt-2.5 pt-2 border-t border-[#75bcd8]/35">
                <button
                  type="button"
                  onClick={() => setShowHandoverForm(true)}
                  className="w-full flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl bg-[#002941] text-[#B6DFED] hover:opacity-95 text-xs font-bold transition cursor-pointer shadow-xs"
                >
                  <Headset className="w-3.5 h-3.5" />
                  <span>Nhắn tin trực tiếp với Chuyên gia ngay tại đây</span>
                </button>
              </div>
            )}
        </div>
      </div>
    );
  };

  const currentVisitorMode = visitorDetail?.session.mode || "ai";
  const combinedBadge = unreadVisitorCount + totalExpertWaitingBadge;

  // Nút nổi góc phải dưới khi đang đóng khung chat
  if (!isOpen) {
    return (
      <button
        type="button"
        onClick={() => onToggleOpen(true)}
        className="fixed bottom-5 right-5 z-50 flex items-center gap-2.5 px-4 py-3 rounded-2xl bg-[#002941] text-[#B6DFED] shadow-2xl border-2 border-[#B6DFED]/60 hover:scale-[1.02] transition cursor-pointer"
      >
        <div className="relative">
          <MessageSquareText className="w-5 h-5" />
          {combinedBadge > 0 && (
            <span className="absolute -top-2 -right-2 min-w-[18px] h-[18px] px-1 rounded-full bg-rose-500 text-white text-[10px] font-extrabold flex items-center justify-center">
              {combinedBadge}
            </span>
          )}
        </div>
        <div className="text-left">
          <div className="text-xs font-extrabold leading-tight text-white">
            Tư vấn Pháp luật & Chuyên gia
          </div>
          <div className="text-[10px] text-[#B6DFED]/90 font-medium">
            {currentVisitorMode === "ai"
              ? "AI tra cứu CSDL & Hỗ trợ trực tiếp"
              : "Đang kết nối trực tiếp Chuyên gia"}
          </div>
        </div>
      </button>
    );
  }

  return (
    <div
      className={`fixed bottom-4 right-4 z-50 flex flex-col rounded-2xl sl-surface border-2 border-[#75bcd8] shadow-2xl overflow-hidden transition-all duration-200 ${
        expanded || viewMode === "expert"
          ? "w-[calc(100vw-2rem)] sm:w-[820px] h-[min(86vh,680px)]"
          : "w-[calc(100vw-2rem)] sm:w-[430px] h-[min(82vh,610px)]"
      }`}
    >
      {/* HEADER CHUNG CỦA KHUNG CHATBOX */}
      <div className="bg-[#002941] text-white px-4 py-3 flex items-center justify-between gap-2 border-b border-[#B6DFED]/25 shrink-0">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="w-8 h-8 rounded-xl bg-[#B6DFED]/15 border border-[#B6DFED]/40 flex items-center justify-center text-[#B6DFED] shrink-0">
            {viewMode === "expert" ? (
              <ShieldCheck className="w-4 h-4" />
            ) : currentVisitorMode === "ai" ? (
              <Sparkles className="w-4 h-4" />
            ) : (
              <Headset className="w-4 h-4 text-emerald-300" />
            )}
          </div>
          <div className="min-w-0">
            <div className="text-xs sm:text-sm font-extrabold truncate flex items-center gap-1.5">
              {viewMode === "expert" ? (
                <span>Bàn Trực Tư vấn Chuyên gia</span>
              ) : currentVisitorMode === "expert_active" ? (
                <span>Chuyên gia đang tư vấn trực tiếp</span>
              ) : currentVisitorMode === "waiting_expert" ? (
                <span>Đang kết nối Chuyên gia...</span>
              ) : (
                <span>Trợ lý Tư vấn SmartLegal VN</span>
              )}
            </div>
            <div className="text-[10px] text-[#B6DFED]/85 truncate">
              {viewMode === "expert"
                ? "Nhắn tin trả lời khách trực tiếp ngay trên khung chat"
                : currentVisitorMode === "ai"
                ? "Phạm vi tư vấn sơ bộ từ dữ liệu PostgreSQL • Bấm Chuyên gia nếu cần chuyên sâu"
                : "Tin nhắn của bạn được gửi thẳng tới Chuyên gia Pháp lý"}
            </div>
          </div>
        </div>

        <div className="flex items-center gap-1 shrink-0">
          {/* Nút chuyển đổi sang Bàn làm việc của Chuyên gia (chủ web) */}
          <button
            type="button"
            onClick={() =>
              setViewMode((prev) => (prev === "visitor" ? "expert" : "visitor"))
            }
            className={`relative flex items-center gap-1 px-2.5 py-1.5 rounded-xl text-[11px] font-bold transition cursor-pointer border ${
              viewMode === "expert"
                ? "bg-[#B6DFED] text-[#002941] border-[#B6DFED]"
                : "bg-white/10 text-[#B6DFED] border-[#B6DFED]/30 hover:bg-white/20"
            }`}
            title={
              viewMode === "visitor"
                ? "Dành cho Chủ web / Chuyên gia vào trả lời trực tiếp"
                : "Quay lại khung chat của Khách"
            }
          >
            <ShieldCheck className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">
              {viewMode === "visitor" ? "Chuyên gia" : "Khung khách"}
            </span>
            {totalExpertWaitingBadge > 0 && viewMode === "visitor" && (
              <span className="ml-0.5 px-1.5 py-0.2 rounded-full bg-rose-500 text-white text-[10px] font-extrabold">
                {totalExpertWaitingBadge}
              </span>
            )}
          </button>

          <button
            type="button"
            onClick={() => setExpanded((prev) => !prev)}
            className="p-1.5 rounded-lg text-[#B6DFED] hover:bg-white/10 transition cursor-pointer hidden sm:inline-flex"
            title={expanded ? "Thu gọn khung chat" : "Mở rộng khung chat"}
          >
            {expanded ? (
              <Minimize2 className="w-4 h-4" />
            ) : (
              <Maximize2 className="w-4 h-4" />
            )}
          </button>

          <button
            type="button"
            onClick={() => onToggleOpen(false)}
            className="p-1.5 rounded-lg text-[#B6DFED] hover:bg-white/10 transition cursor-pointer"
            title="Đóng khung chat"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* ===================================================================== */}
      {/* CHẾ ĐỘ 1: GIAO DIỆN KHÁCH HỎI AI & CHAT TRỰC TIẾP VỚI CHUYÊN GIA       */}
      {/* ===================================================================== */}
      {viewMode === "visitor" && (
        <>
          {/* Thanh trạng thái tư vấn & nút chuyển nhanh AI <-> Chuyên gia */}
          <div className="px-3.5 py-2 sl-elevated border-b flex items-center justify-between gap-2 shrink-0">
            <div className="flex items-center gap-1.5 text-[11px] font-semibold sl-text-secondary">
              <span
                className={`w-2 h-2 rounded-full ${
                  currentVisitorMode === "expert_active"
                    ? "bg-emerald-500 animate-pulse"
                    : currentVisitorMode === "waiting_expert"
                    ? "bg-amber-500 animate-pulse"
                    : "bg-sky-500"
                }`}
              />
              <span>
                {currentVisitorMode === "expert_active"
                  ? "Chế độ: Chat trực tiếp cùng Chuyên gia"
                  : currentVisitorMode === "waiting_expert"
                  ? "Chế độ: Đang chờ Chuyên gia phản hồi trực tiếp"
                  : "Chế độ: Tư vấn AI sơ bộ (CSDL Web & PostgreSQL)"}
              </span>
            </div>

            <div className="flex items-center gap-1.5 shrink-0">
              {currentVisitorMode === "ai" && (
                <button
                  type="button"
                  onClick={() => {
                    const freshId = getOrCreateSessionId(true);
                    setSessionId(freshId);
                    setShowHandoverForm(false);
                  }}
                  disabled={sending}
                  className="p-1.5 rounded-lg sl-surface border sl-text-secondary hover:border-[#002941] transition cursor-pointer"
                  title="Tạo cuộc trò chuyện mới"
                >
                  <RefreshCw className="w-3 h-3" />
                </button>
              )}

              {currentVisitorMode === "ai" ? (
                <button
                  type="button"
                  onClick={() => setShowHandoverForm((prev) => !prev)}
                  className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#002941] text-[#B6DFED] text-[11px] font-bold hover:opacity-90 transition cursor-pointer shrink-0"
                >
                  <Headset className="w-3 h-3" />
                  <span>Liên hệ Chuyên gia</span>
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => void handleReturnToAI()}
                  disabled={sending}
                  className="flex items-center gap-1 px-2.5 py-1 rounded-lg sl-surface border text-[11px] font-bold sl-text-primary hover:border-[#002941] transition cursor-pointer shrink-0"
                >
                  <Bot className="w-3 h-3" />
                  <span>Quay về hỏi AI</span>
                </button>
              )}
            </div>
          </div>

          {/* Hộp thông tin kết nối Chuyên gia trực tiếp (mở khi bấm Liên hệ Chuyên gia) */}
          {showHandoverForm && currentVisitorMode === "ai" && (
            <div className="p-3.5 bg-[#002941] text-white border-b border-[#B6DFED]/30 space-y-2.5 shrink-0">
              <div className="flex items-center justify-between">
                <div className="text-xs font-extrabold text-[#B6DFED] flex items-center gap-1.5">
                  <Headset className="w-4 h-4" />
                  <span>Kết nối nhắn tin trực tiếp với Chuyên gia</span>
                </div>
                <button
                  type="button"
                  onClick={() => setShowHandoverForm(false)}
                  className="text-xs text-[#B6DFED]/70 hover:text-white cursor-pointer"
                >
                  Đóng
                </button>
              </div>
              <p className="text-[11px] text-[#B6DFED]/90 leading-relaxed">
                Dành cho hồ sơ/tình huống cần tư vấn chuyên sâu. Bạn có thể để
                lại Tên & SĐT/Zalo (không bắt buộc) và nhắn trực tiếp ngay trên
                khung chat này:
              </p>
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="text"
                  value={visitorName}
                  onChange={(e) => setVisitorName(e.target.value)}
                  placeholder="Tên của bạn (tùy chọn)"
                  className="px-2.5 py-1.5 rounded-lg bg-white/10 border border-[#B6DFED]/30 text-xs text-white placeholder:text-[#B6DFED]/55 outline-none focus:border-[#B6DFED]"
                />
                <input
                  type="text"
                  value={visitorContact}
                  onChange={(e) => setVisitorContact(e.target.value)}
                  placeholder="SĐT / Zalo (tùy chọn)"
                  className="px-2.5 py-1.5 rounded-lg bg-white/10 border border-[#B6DFED]/30 text-xs text-white placeholder:text-[#B6DFED]/55 outline-none focus:border-[#B6DFED]"
                />
              </div>
              <input
                type="text"
                value={handoverNote}
                onChange={(e) => setHandoverNote(e.target.value)}
                placeholder="Tóm tắt vấn đề bạn muốn Chuyên gia hỗ trợ sâu..."
                className="w-full px-2.5 py-1.5 rounded-lg bg-white/10 border border-[#B6DFED]/30 text-xs text-white placeholder:text-[#B6DFED]/55 outline-none focus:border-[#B6DFED]"
              />
              <button
                type="button"
                onClick={() => void handleConfirmHandover()}
                disabled={sending}
                className="w-full py-2 rounded-xl bg-[#B6DFED] text-[#002941] font-extrabold text-xs hover:opacity-95 transition cursor-pointer flex items-center justify-center gap-1.5"
              >
                {sending ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <Headset className="w-3.5 h-3.5" />
                )}
                <span>Bắt đầu chat trực tiếp với Chuyên gia</span>
              </button>
            </div>
          )}

          {/* Danh sách tin nhắn */}
          <div className="flex-1 overflow-y-auto p-3.5 space-y-3.5 sl-page">
            {visitorDetail?.messages.map((m) => renderMessageItem(m, true))}

            {/* Gợi ý câu hỏi mẫu khi mới mở khung chat */}
            {visitorDetail &&
              visitorDetail.messages.length <= 1 &&
              currentVisitorMode === "ai" && (
                <div className="pt-1 space-y-1.5">
                  <div className="text-[11px] font-bold sl-text-muted px-1">
                    Câu hỏi gợi ý nhanh:
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {STARTER_PROMPTS.map((prompt) => (
                      <button
                        key={prompt}
                        type="button"
                        onClick={() => void handleSendVisitorMsg(prompt)}
                        disabled={sending}
                        className="text-left text-[11px] px-2.5 py-1.5 rounded-xl sl-elevated border hover:border-[#002941] dark:hover:border-[#B6DFED] sl-text-primary font-medium transition cursor-pointer"
                      >
                        {prompt}
                      </button>
                    ))}
                  </div>
                </div>
              )}

            {sending && (
              <div className="flex items-center gap-2 text-xs sl-text-secondary px-2 py-1">
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                <span>
                  {currentVisitorMode === "ai"
                    ? "Đang đối chiếu dữ liệu PostgreSQL & phân tích câu trả lời..."
                    : "Đang gửi tin nhắn tới Chuyên gia..."}
                </span>
              </div>
            )}
            <div ref={visitorEndRef} />
          </div>

          {/* Ô nhập câu hỏi / nhắn tin trực tiếp */}
          <div className="p-3 sl-surface border-t shrink-0">
            <div className="flex items-end gap-2">
              <textarea
                rows={2}
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    void handleSendVisitorMsg();
                  }
                }}
                placeholder={
                  currentVisitorMode === "ai"
                    ? "Nhập câu hỏi pháp luật hoặc hỏi về dữ liệu/tính năng trên web..."
                    : "Nhập tin nhắn gửi trực tiếp cho Chuyên gia..."
                }
                className="flex-1 px-3 py-2 rounded-xl border sl-input text-xs resize-none outline-none leading-relaxed"
              />
              <button
                type="button"
                onClick={() => void handleSendVisitorMsg()}
                disabled={sending || !inputText.trim()}
                className="h-10 px-3.5 rounded-xl sl-btn-primary font-bold text-xs flex items-center justify-center gap-1.5 disabled:opacity-50 cursor-pointer shrink-0"
              >
                {sending ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <Send className="w-4 h-4" />
                )}
                <span>Gửi</span>
              </button>
            </div>
          </div>
        </>
      )}

      {/* ===================================================================== */}
      {/* CHẾ ĐỘ 2: BÀN TRỰC TƯ VẤN CHUYÊN GIA (CHỦ WEB NHẮN TIN TRỰC TIẾP)      */}
      {/* ===================================================================== */}
      {viewMode === "expert" && (
        <div className="flex-1 flex flex-col min-h-0 sl-page">
          {!expertToken ? (
            /* Màn hình đăng nhập Chuyên gia */
            <div className="flex-1 flex items-center justify-center p-6">
              <form
                onSubmit={(e) => void handleExpertLogin(e)}
                className="w-full max-w-sm p-6 rounded-2xl sl-surface border space-y-4 shadow-md"
              >
                <div className="flex items-center gap-2.5">
                  <div className="w-10 h-10 rounded-xl bg-[#002941] text-[#B6DFED] flex items-center justify-center">
                    <Lock className="w-5 h-5" />
                  </div>
                  <div>
                    <h3 className="text-sm font-extrabold sl-text-primary">
                      Đăng nhập Chế độ Chuyên gia
                    </h3>
                    <p className="text-[11px] sl-text-muted">
                      Nhắn tin tư vấn trực tiếp với người dùng & cấu hình Gemini
                      AI
                    </p>
                  </div>
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs font-bold sl-text-secondary block">
                    Mật khẩu Chuyên gia
                  </label>
                  <input
                    type="password"
                    value={expertPasswordInput}
                    onChange={(e) => setExpertPasswordInput(e.target.value)}
                    placeholder="Nhập mật khẩu quản trị chuyên gia..."
                    className="w-full px-3 py-2 rounded-xl border sl-input text-xs outline-none"
                    autoFocus
                  />
                  {expertAuthError && (
                    <p className="text-[11px] text-rose-600 font-semibold">
                      {expertAuthError}
                    </p>
                  )}
                </div>

                <button
                  type="submit"
                  disabled={expertLoggingIn || !expertPasswordInput.trim()}
                  className="w-full py-2.5 rounded-xl sl-btn-primary text-xs font-extrabold flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-50"
                >
                  {expertLoggingIn ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <ShieldCheck className="w-4 h-4" />
                  )}
                  <span>Mở Bàn Tư vấn Trực tiếp</span>
                </button>
              </form>
            </div>
          ) : (
            /* Đã đăng nhập Chuyên gia */
            <>
              {/* Thanh chuyển tab Hộp thư Trực tiếp <-> Cấu hình Gemini API */}
              <div className="px-3.5 py-2 sl-elevated border-b flex flex-wrap items-center justify-between gap-2 shrink-0">
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => setExpertTab("inbox")}
                    className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold transition cursor-pointer ${
                      expertTab === "inbox"
                        ? "sl-btn-primary"
                        : "sl-surface border sl-text-secondary"
                    }`}
                  >
                    <Headset className="w-3.5 h-3.5" />
                    <span>Hộp thư Khách ({expertSessions.length})</span>
                    {totalExpertWaitingBadge > 0 && (
                      <span className="px-1.5 py-0.2 rounded-full bg-rose-500 text-white text-[10px] font-extrabold">
                        {totalExpertWaitingBadge}
                      </span>
                    )}
                  </button>

                  <button
                    type="button"
                    onClick={() => setExpertTab("settings")}
                    className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold transition cursor-pointer ${
                      expertTab === "settings"
                        ? "sl-btn-primary"
                        : "sl-surface border sl-text-secondary"
                    }`}
                  >
                    <Settings className="w-3.5 h-3.5" />
                    <span>Cấu hình Gemini AI & Mật khẩu</span>
                  </button>
                </div>

                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() =>
                      void refreshExpertInbox(
                        expertToken,
                        selectedExpertSessionId
                      )
                    }
                    className="p-1.5 rounded-lg sl-surface border sl-text-secondary hover:sl-text-primary cursor-pointer"
                    title="Làm mới danh sách"
                  >
                    <RefreshCw className="w-3.5 h-3.5" />
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setExpertToken("");
                      window.localStorage.removeItem(
                        "smart_legal_expert_token"
                      );
                    }}
                    className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg sl-surface border text-[11px] font-bold text-rose-600 hover:bg-rose-50 cursor-pointer"
                  >
                    <LogOut className="w-3 h-3" />
                    <span>Đăng xuất</span>
                  </button>
                </div>
              </div>

              {expertTab === "inbox" ? (
                /* BỐ CỤC 2 CỘT: DANH SÁCH KHÁCH & KHUNG NHẮN TIN TRỰC TIẾP */
                <div className="flex-1 flex flex-col sm:flex-row min-h-0">
                  {/* Cột trái: Danh sách hội thoại */}
                  <div className="w-full sm:w-64 border-b sm:border-b-0 sm:border-r sl-surface flex flex-col shrink-0 max-h-44 sm:max-h-none">
                    <div className="p-2 border-b flex items-center gap-1">
                      <button
                        type="button"
                        onClick={() => setExpertFilter("all")}
                        className={`flex-1 py-1 rounded-lg text-[11px] font-bold cursor-pointer ${
                          expertFilter === "all"
                            ? "bg-[#002941] text-[#B6DFED]"
                            : "sl-elevated sl-text-secondary"
                        }`}
                      >
                        Tất cả
                      </button>
                      <button
                        type="button"
                        onClick={() => setExpertFilter("needs_expert")}
                        className={`flex-1 py-1 rounded-lg text-[11px] font-bold cursor-pointer ${
                          expertFilter === "needs_expert"
                            ? "bg-[#002941] text-[#B6DFED]"
                            : "sl-elevated sl-text-secondary"
                        }`}
                      >
                        Cần tư vấn
                      </button>
                    </div>

                    <div className="flex-1 overflow-y-auto divide-y">
                      {expertSessions.length === 0 ? (
                        <div className="p-4 text-center text-xs sl-text-muted">
                          Chưa có phiên hội thoại nào từ người dùng.
                        </div>
                      ) : (
                        expertSessions.map((sess) => {
                          const active =
                            sess.session_id === selectedExpertSessionId;
                          return (
                            <button
                              key={sess.session_id}
                              type="button"
                              onClick={() =>
                                setSelectedExpertSessionId(sess.session_id)
                              }
                              className={`w-full text-left p-2.5 transition cursor-pointer ${
                                active
                                  ? "bg-[#B6DFED]/45 dark:bg-[#B6DFED]/15"
                                  : "hover:bg-[#B6DFED]/20"
                              }`}
                            >
                              <div className="flex items-center justify-between gap-1">
                                <span className="text-xs font-extrabold sl-text-primary truncate">
                                  {sess.visitor_name}
                                </span>
                                {sess.unread_for_expert > 0 && (
                                  <span className="px-1.5 py-0.2 rounded-full bg-rose-500 text-white text-[10px] font-extrabold">
                                    {sess.unread_for_expert}
                                  </span>
                                )}
                              </div>
                              {sess.visitor_contact && (
                                <div className="text-[10px] font-semibold text-emerald-700 dark:text-emerald-300 truncate">
                                  LH: {sess.visitor_contact}
                                </div>
                              )}
                              <div className="flex items-center justify-between gap-1 mt-1">
                                <span
                                  className={`text-[10px] px-1.5 py-0.5 rounded font-bold ${
                                    sess.mode === "waiting_expert"
                                      ? "bg-rose-500/15 text-rose-700 dark:text-rose-300"
                                      : sess.mode === "expert_active"
                                      ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
                                      : "sl-badge-ice"
                                  }`}
                                >
                                  {sess.mode === "waiting_expert"
                                    ? "Chờ Chuyên gia"
                                    : sess.mode === "expert_active"
                                    ? "Đang tư vấn"
                                    : "Chat AI"}
                                </span>
                                <span className="text-[10px] sl-text-muted">
                                  {formatTimeShort(sess.updated_at)}
                                </span>
                              </div>
                              {sess.last_message_preview && (
                                <div className="text-[11px] sl-text-muted line-clamp-1 mt-1">
                                  {sess.last_message_preview}
                                </div>
                              )}
                            </button>
                          );
                        })
                      )}
                    </div>
                  </div>

                  {/* Cột phải: Toàn bộ nội dung chat & ô Chuyên gia gõ trả lời trực tiếp */}
                  <div className="flex-1 flex flex-col min-h-0">
                    {selectedExpertDetail ? (
                      <>
                        <div className="px-3.5 py-2 sl-surface border-b flex items-center justify-between gap-2 shrink-0">
                          <div className="min-w-0">
                            <div className="text-xs font-extrabold sl-text-primary truncate">
                              {selectedExpertDetail.session.visitor_name}
                              {selectedExpertDetail.session.visitor_contact
                                ? ` • ${selectedExpertDetail.session.visitor_contact}`
                                : ""}
                            </div>
                            <div className="text-[10px] sl-text-muted">
                              Mã phiên: {selectedExpertDetail.session.session_id}
                            </div>
                          </div>

                          {selectedExpertDetail.session.mode !== "ai" ? (
                            <button
                              type="button"
                              onClick={() => void handleExpertSwitchMode("ai")}
                              className="px-2.5 py-1 rounded-lg sl-elevated border text-[11px] font-bold sl-text-primary hover:border-[#002941] cursor-pointer shrink-0"
                            >
                              Hoàn tất (Chuyển lại AI)
                            </button>
                          ) : (
                            <button
                              type="button"
                              onClick={() =>
                                void handleExpertSwitchMode("expert_active")
                              }
                              className="px-2.5 py-1 rounded-lg bg-emerald-600 text-white text-[11px] font-bold hover:opacity-90 cursor-pointer shrink-0"
                            >
                              Tham gia tư vấn trực tiếp
                            </button>
                          )}
                        </div>

                        <div className="flex-1 overflow-y-auto p-3.5 space-y-3">
                          {selectedExpertDetail.messages.map((m) =>
                            renderMessageItem(m, false)
                          )}
                          <div ref={expertEndRef} />
                        </div>

                        <div className="p-3 sl-surface border-t shrink-0">
                          <div className="flex items-end gap-2">
                            <textarea
                              rows={2}
                              value={expertReplyText}
                              onChange={(e) =>
                                setExpertReplyText(e.target.value)
                              }
                              onKeyDown={(e) => {
                                if (e.key === "Enter" && !e.shiftKey) {
                                  e.preventDefault();
                                  void handleSendExpertReply();
                                }
                              }}
                              placeholder="Gõ nội dung tư vấn chuyên sâu gửi trực tiếp tới khách hàng..."
                              className="flex-1 px-3 py-2 rounded-xl border sl-input text-xs resize-none outline-none"
                            />
                            <button
                              type="button"
                              onClick={() => void handleSendExpertReply()}
                              disabled={
                                expertSending || !expertReplyText.trim()
                              }
                              className="h-10 px-4 rounded-xl bg-emerald-600 text-white font-extrabold text-xs flex items-center gap-1.5 hover:bg-emerald-700 disabled:opacity-50 cursor-pointer shrink-0"
                            >
                              {expertSending ? (
                                <Loader2 className="w-4 h-4 animate-spin" />
                              ) : (
                                <Send className="w-4 h-4" />
                              )}
                              <span>Trả lời khách</span>
                            </button>
                          </div>
                        </div>
                      </>
                    ) : (
                      <div className="flex-1 flex items-center justify-center p-6 text-xs sl-text-muted text-center">
                        Chọn một cuộc hội thoại ở cột bên trái để xem lịch sử và
                        nhắn tin trực tiếp với khách.
                      </div>
                    )}
                  </div>
                </div>
              ) : (
                /* TAB CẤU HÌNH GEMINI API MODEL CAO NHẤT & MẬT KHẨU CHUYÊN GIA */
                <div className="flex-1 overflow-y-auto p-5">
                  <form
                    onSubmit={(e) => void handleSaveExpertConfig(e)}
                    className="max-w-lg mx-auto p-5 rounded-2xl sl-surface border space-y-4"
                  >
                    <div className="flex items-center justify-between gap-2 pb-2 border-b">
                      <div>
                        <h4 className="text-sm font-extrabold sl-text-primary flex items-center gap-1.5">
                          <KeyRound className="w-4 h-4" />
                          <span>Cấu hình Gemini API & Model cao nhất</span>
                        </h4>
                        <p className="text-[11px] sl-text-muted mt-0.5">
                          Tự động ưu tiên Model Gemini mạnh nhất trên khóa API
                          của bạn
                        </p>
                      </div>
                      <span
                        className={`px-2.5 py-1 rounded-full text-[11px] font-bold ${
                          expertConfig?.ai_ready
                            ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
                            : "bg-amber-500/15 text-amber-700 dark:text-amber-300"
                        }`}
                      >
                        {expertConfig?.ai_ready
                          ? `Đang chạy: ${
                              expertConfig.resolved_top_model || "Gemini AI"
                            }`
                          : "Chưa gắn API Key"}
                      </span>
                    </div>

                    <div className="space-y-1.5">
                      <label className="text-xs font-bold sl-text-secondary block">
                        Khóa Gemini API (`GEMINI_API_KEY`)
                        {expertConfig?.masked_api_key
                          ? ` — Hiện tại: ${expertConfig.masked_api_key}`
                          : ""}
                      </label>
                      <input
                        type="password"
                        value={apiKeyInput}
                        onChange={(e) => setApiKeyInput(e.target.value)}
                        placeholder="Dán mã AIza... lấy từ https://aistudio.google.com/apikey"
                        className="w-full px-3 py-2 rounded-xl border sl-input text-xs outline-none"
                      />
                      <p className="text-[11px] sl-text-muted">
                        Lấy khóa miễn phí tại{" "}
                        <a
                          href="https://aistudio.google.com/apikey"
                          target="_blank"
                          rel="noreferrer"
                          className="underline font-bold sl-text-primary"
                        >
                          Google AI Studio (aistudio.google.com/apikey)
                        </a>
                        . Khóa được lưu bảo mật riêng trên máy chủ.
                      </p>
                    </div>

                    <div className="space-y-1.5">
                      <label className="text-xs font-bold sl-text-secondary block">
                        Chế độ Model Gemini
                      </label>
                      <select
                        value={modelSelect}
                        onChange={(e) => setModelSelect(e.target.value)}
                        className="w-full px-3 py-2 rounded-xl border sl-input text-xs font-semibold outline-none cursor-pointer"
                      >
                        <option value="auto">
                          Tự động chọn Model cao nhất khả dụng (Khuyên dùng)
                        </option>
                        {(
                          expertConfig?.supported_models.filter(
                            (m) => m !== "auto"
                          ) ?? [
                            "gemini-4-carbon",
                            "gemini-4-neon",
                            "gemini-4-hydrogen",
                            "gemini-3.1-pro-preview",
                            "gemini-3.8-flash",
                            "gemini-2.5-pro",
                            "gemini-2.5-flash",
                          ]
                        ).map((m) => (
                          <option key={m} value={m}>
                            {m}
                          </option>
                        ))}
                      </select>
                    </div>

                    <div className="space-y-1.5 pt-2 border-t">
                      <label className="text-xs font-bold sl-text-secondary block">
                        Đổi mật khẩu Chuyên gia (bỏ trống nếu giữ nguyên)
                      </label>
                      <input
                        type="password"
                        value={newPasswordInput}
                        onChange={(e) => setNewPasswordInput(e.target.value)}
                        placeholder="Nhập mật khẩu mới cho Bàn trực Chuyên gia..."
                        className="w-full px-3 py-2 rounded-xl border sl-input text-xs outline-none"
                      />
                    </div>

                    {configFeedback && (
                      <div className="p-2.5 rounded-xl sl-elevated border text-xs font-semibold sl-text-primary flex items-center gap-2">
                        <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                        <span>{configFeedback}</span>
                      </div>
                    )}

                    <button
                      type="submit"
                      disabled={savingConfig}
                      className="w-full py-2.5 rounded-xl sl-btn-primary text-xs font-extrabold flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-50"
                    >
                      {savingConfig ? (
                        <Loader2 className="w-4 h-4 animate-spin" />
                      ) : (
                        <CheckCircle2 className="w-4 h-4" />
                      )}
                      <span>Lưu cấu hình</span>
                    </button>
                  </form>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
};
