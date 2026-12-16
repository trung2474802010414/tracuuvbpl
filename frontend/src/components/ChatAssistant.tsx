import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  Bot,
  BookOpen,
  Check,
  CheckCircle2,
  Headset,
  KeyRound,
  Loader2,
  Lock,
  LogOut,
  Maximize2,
  MessageSquareText,
  Minimize2,
  Pencil,
  RefreshCw,
  Scale,
  Send,
  Settings,
  ShieldCheck,
  Sparkles,
  UserCheck,
  X,
} from "lucide-react";
import {
  fetchExpertConfig,
  fetchExpertSessionDetail,
  fetchExpertSessions,
  fetchVisitorChatSession,
  loginExpertConsole,
  renameExpertSession,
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
  "Xe máy vượt đèn đỏ phạt bao nhiêu?",
  "Nghỉ việc không báo trước có được không?",
  "Website của bạn là gì?",
  "Tôi cần tư vấn trực tiếp với Luật sư",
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
          className="px-1.5 py-0.5 rounded bg-[#075985]/12 dark:bg-[#bae6fd]/15 font-mono text-[11.5px]"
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
  const rawLines = text.split("\n");
  const blocks: React.ReactNode[] = [];
  let bulletBuffer: string[] = [];
  let orderedBuffer: string[] = [];

  const flushLists = (keyPrefix: number) => {
    if (bulletBuffer.length > 0) {
      blocks.push(
        <ul
          key={`ul-${keyPrefix}`}
          className="list-disc pl-4 space-y-1.5 marker:opacity-70"
        >
          {bulletBuffer.map((item, i) => (
            <li key={i} className="pl-0.5">
              {renderInlineSegments(item)}
            </li>
          ))}
        </ul>
      );
      bulletBuffer = [];
    }
    if (orderedBuffer.length > 0) {
      blocks.push(
        <ol
          key={`ol-${keyPrefix}`}
          className="list-decimal pl-4 space-y-1.5 marker:font-semibold"
        >
          {orderedBuffer.map((item, i) => (
            <li key={i} className="pl-0.5">
              {renderInlineSegments(item)}
            </li>
          ))}
        </ol>
      );
      orderedBuffer = [];
    }
  };

  rawLines.forEach((rawLine, idx) => {
    const trimmed = rawLine.trim();
    if (!trimmed || trimmed === "---") {
      flushLists(idx);
      return;
    }

    const headingMatch = trimmed.match(/^#{1,4}\s+(.*)$/);
    if (headingMatch) {
      flushLists(idx);
      blocks.push(
        <div key={`h-${idx}`} className="font-bold pt-1 text-[13.5px]">
          {renderInlineSegments(headingMatch[1])}
        </div>
      );
      return;
    }

    const ulMatch = trimmed.match(/^[-*•]\s+(.*)$/);
    if (ulMatch) {
      if (orderedBuffer.length > 0) flushLists(idx);
      bulletBuffer.push(ulMatch[1]);
      return;
    }

    const olMatch = trimmed.match(/^\d+\.\s+(.*)$/);
    if (olMatch) {
      if (bulletBuffer.length > 0) flushLists(idx);
      orderedBuffer.push(olMatch[1]);
      return;
    }

    flushLists(idx);
    blocks.push(
      <p key={`p-${idx}`} className="leading-relaxed">
        {renderInlineSegments(trimmed)}
      </p>
    );
  });

  flushLists(rawLines.length + 1);

  return <div className="space-y-2 text-[13px] leading-relaxed">{blocks}</div>;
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

  // Lawyer / Expert Console states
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
  const [lawyerDisplayName, setLawyerDisplayName] = useState<string>(
    () =>
      window.localStorage.getItem("smart_legal_lawyer_name") ||
      "Luật sư Tư vấn"
  );
  const [lawyerNameSaved, setLawyerNameSaved] = useState<boolean>(false);
  const [expertSending, setExpertSending] = useState<boolean>(false);

  // Rename customer inline states
  const [editingCustomer, setEditingCustomer] = useState<boolean>(false);
  const [editCustomerName, setEditCustomerName] = useState<string>("");
  const [editCustomerContact, setEditCustomerContact] = useState<string>("");
  const [savingCustomerName, setSavingCustomerName] = useState<boolean>(false);

  // Config states
  const [expertConfig, setExpertConfig] = useState<ExpertConfigInfo | null>(
    null
  );
  const [apiKeyInput, setApiKeyInput] = useState<string>("");
  const [modelSelect, setModelSelect] = useState<string>("auto");
  const [defaultLawyerInput, setDefaultLawyerInput] = useState<string>("");
  const [newPasswordInput, setNewPasswordInput] = useState<string>("");
  const [savingConfig, setSavingConfig] = useState<boolean>(false);
  const [configFeedback, setConfigFeedback] = useState<string>("");

  const visitorEndRef = useRef<HTMLDivElement | null>(null);
  const expertEndRef = useRef<HTMLDivElement | null>(null);
  const lastVisitorMsgCountRef = useRef<number>(0);
  const lastExpertMsgCountRef = useRef<number>(0);
  const loadedLawyerForSessionRef = useRef<string | null>(null);
  const lawyerInputFocusedRef = useRef<boolean>(false);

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
  }, [isOpen, viewMode, visitorDetail?.session.mode, sessionId]);

  useEffect(() => {
    const count = visitorDetail?.messages.length ?? 0;
    if (count > lastVisitorMsgCountRef.current) {
      visitorEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }
    lastVisitorMsgCountRef.current = count;
  }, [visitorDetail?.messages.length]);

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
        setEditingCustomer(false);
      }
      if (targetId && isOpen && viewMode === "expert" && expertTab === "inbox") {
        const detail = await fetchExpertSessionDetail(tokenToUse, targetId);
        setSelectedExpertDetail(detail);
        // CHỈ nạp tên Luật sư 1 lần duy nhất khi mới chuyển sang phiên hội thoại khác,
        // TUYỆT ĐỐI không ghi đè khi vòng lặp 2.5s đang chạy để không làm nhảy chữ lúc người dùng đang xoá/gõ tên mới!
        if (
          loadedLawyerForSessionRef.current !== targetId &&
          !lawyerInputFocusedRef.current
        ) {
          loadedLawyerForSessionRef.current = targetId;
          if (detail.session.assigned_lawyer_name) {
            setLawyerDisplayName(detail.session.assigned_lawyer_name);
          }
        }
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
  }, [
    expertToken,
    isOpen,
    viewMode,
    expertTab,
    expertFilter,
    selectedExpertSessionId,
  ]);

  useEffect(() => {
    const count = selectedExpertDetail?.messages.length ?? 0;
    if (count > lastExpertMsgCountRef.current) {
      expertEndRef.current?.scrollIntoView({ behavior: "smooth" });
    }
    lastExpertMsgCountRef.current = count;
  }, [selectedExpertDetail?.messages.length]);

  useEffect(() => {
    if (!expertToken) return;
    fetchExpertConfig(expertToken)
      .then((cfg) => {
        setExpertConfig(cfg);
        setModelSelect(cfg.gemini_model || "auto");
        setDefaultLawyerInput(cfg.default_lawyer_name || "Luật sư Tư vấn");
        if (
          cfg.default_lawyer_name &&
          !lawyerInputFocusedRef.current &&
          !loadedLawyerForSessionRef.current
        ) {
          setLawyerDisplayName(cfg.default_lawyer_name);
          window.localStorage.setItem(
            "smart_legal_lawyer_name",
            cfg.default_lawyer_name
          );
        }
      })
      .catch(() => {});
  }, [expertToken, expertTab]);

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
    } catch {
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
      console.error("Không thể chuyển sang Luật sư:", err);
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
      if (res.default_lawyer_name) {
        setLawyerDisplayName(res.default_lawyer_name);
        setDefaultLawyerInput(res.default_lawyer_name);
        window.localStorage.setItem(
          "smart_legal_lawyer_name",
          res.default_lawyer_name
        );
      }
      setExpertPasswordInput("");
      setExpanded(true);
      await refreshExpertInbox(res.token, null);
    } catch {
      setExpertAuthError("Mật khẩu không chính xác.");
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
    const cleanLawyer = lawyerDisplayName.trim() || "Luật sư Tư vấn";
    window.localStorage.setItem("smart_legal_lawyer_name", cleanLawyer);
    setExpertReplyText("");
    setExpertSending(true);
    try {
      const updated = await sendExpertDirectReply(expertToken, {
        session_id: selectedExpertSessionId,
        message: textToSend,
        lawyer_name: cleanLawyer,
      });
      setSelectedExpertDetail(updated);
      await refreshExpertInbox(expertToken, selectedExpertSessionId);
      if (selectedExpertSessionId === sessionId) {
        setVisitorDetail(updated);
      }
    } catch {
      onNotify?.("Gửi phản hồi thất bại, vui lòng thử lại.");
    } finally {
      setExpertSending(false);
    }
  };

  const handleSaveLawyerDisplayName = async () => {
    const cleanLawyer = lawyerDisplayName.trim();
    if (!expertToken || !cleanLawyer) return;
    window.localStorage.setItem("smart_legal_lawyer_name", cleanLawyer);
    setDefaultLawyerInput(cleanLawyer);
    try {
      if (selectedExpertSessionId) {
        const updated = await renameExpertSession(expertToken, {
          session_id: selectedExpertSessionId,
          assigned_lawyer_name: cleanLawyer,
        });
        setSelectedExpertDetail(updated);
        if (selectedExpertSessionId === sessionId) {
          setVisitorDetail(updated);
        }
      } else {
        await updateExpertConfig(expertToken, {
          default_lawyer_name: cleanLawyer,
        });
      }
      setLawyerNameSaved(true);
      window.setTimeout(() => setLawyerNameSaved(false), 2000);
    } catch {
      // ignore transient error
    }
  };

  const handleStartEditCustomer = () => {
    if (!selectedExpertDetail) return;
    setEditCustomerName(selectedExpertDetail.session.visitor_name || "");
    setEditCustomerContact(selectedExpertDetail.session.visitor_contact || "");
    setEditingCustomer(true);
  };

  const handleSaveCustomerRename = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!expertToken || !selectedExpertSessionId || savingCustomerName) return;
    setSavingCustomerName(true);
    try {
      const cleanLawyer = lawyerDisplayName.trim() || undefined;
      const updated = await renameExpertSession(expertToken, {
        session_id: selectedExpertSessionId,
        visitor_name: editCustomerName.trim() || undefined,
        visitor_contact: editCustomerContact.trim(),
        assigned_lawyer_name: cleanLawyer,
      });
      setSelectedExpertDetail(updated);
      setEditingCustomer(false);
      await refreshExpertInbox(expertToken, selectedExpertSessionId);
      if (selectedExpertSessionId === sessionId) {
        setVisitorDetail(updated);
      }
      onNotify?.("Đã cập nhật tên người trao đổi.");
    } catch {
      onNotify?.("Không thể lưu tên mới.");
    } finally {
      setSavingCustomerName(false);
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
        lawyer_name: lawyerDisplayName.trim() || undefined,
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
      const cleanDefaultLawyer = defaultLawyerInput.trim() || "Luật sư Tư vấn";
      const res = await updateExpertConfig(expertToken, {
        gemini_api_key: apiKeyInput.trim() || undefined,
        gemini_model: modelSelect,
        default_lawyer_name: cleanDefaultLawyer,
        new_expert_password: newPasswordInput.trim() || undefined,
      });
      setExpertToken(res.token);
      window.localStorage.setItem("smart_legal_expert_token", res.token);
      setLawyerDisplayName(res.default_lawyer_name || cleanDefaultLawyer);
      window.localStorage.setItem(
        "smart_legal_lawyer_name",
        res.default_lawyer_name || cleanDefaultLawyer
      );
      setApiKeyInput("");
      setNewPasswordInput("");
      const refreshedCfg = await fetchExpertConfig(res.token);
      setExpertConfig(refreshedCfg);
      setConfigFeedback(res.message);
      onNotify?.(res.message);
    } catch (err: unknown) {
      const detail =
        (err as { response?: { data?: { detail?: string } } })?.response?.data
          ?.detail || "Không thể lưu cài đặt, vui lòng kiểm tra lại.";
      setConfigFeedback(detail);
    } finally {
      setSavingConfig(false);
    }
  };

  const renderMessageItem = (
    msg: ChatMessage,
    allowExpertCTA: boolean,
    sessionLawyerFallback?: string | null
  ): React.ReactNode => {
    if (msg.sender_role === "system") {
      return (
        <div key={msg.id} className="flex justify-center my-1.5 px-2">
          <div className="max-w-[92%] px-3 py-1.5 rounded-xl bg-[#bae6fd]/40 border border-[#075985]/30 text-[11px] sl-text-secondary text-center leading-snug break-words">
            {renderInlineSegments(msg.content)}
          </div>
        </div>
      );
    }

    const isUser = msg.sender_role === "user";
    const isExpert = msg.sender_role === "expert";
    const displayedLawyerName =
      msg.sender_name || sessionLawyerFallback || "Luật sư Tư vấn";

    return (
      <div
        key={msg.id}
        className={`flex flex-col ${
          isUser ? "items-end" : "items-start"
        } space-y-1`}
      >
        {/* Nhãn tên người gửi tối giản (hiện đúng Tên Luật sư khi Luật sư trả lời) */}
        {!isUser && (
          <div className="flex items-center gap-1.5 px-1 text-[11px] sl-text-muted">
            {isExpert ? (
              <>
                <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-emerald-600 text-white text-[11px] font-bold shadow-2xs">
                  <Scale className="w-3 h-3" />
                  <span>{displayedLawyerName}</span>
                </span>
                <span>{formatTimeShort(msg.created_at)}</span>
              </>
            ) : (
              <>
                <Bot className="w-3.5 h-3.5 text-[#0ea5e9] dark:text-[#bae6fd]" />
                <span className="font-semibold">Trợ lý SmartLegal</span>
                <span>• {formatTimeShort(msg.created_at)}</span>
              </>
            )}
          </div>
        )}

        {/* Bong bóng nội dung thoáng, dễ đọc */}
        <div
          className={`max-w-[88%] rounded-2xl px-4 py-2.5 shadow-2xs ${
            isUser
              ? "bg-[#075985] text-white rounded-tr-xs"
              : isExpert
              ? "bg-emerald-50/90 dark:bg-emerald-950/45 text-emerald-950 dark:text-emerald-100 border border-emerald-500/45 rounded-tl-xs"
              : "sl-surface border rounded-tl-xs"
          }`}
        >
          {renderFormattedMessage(msg.content)}

          {/* Thẻ Căn cứ pháp lý tinh gọn */}
          {msg.citations && msg.citations.length > 0 && (
            <div className="mt-2.5 pt-2 border-t border-[#075985]/25 space-y-1">
              <div className="text-[10.5px] font-bold sl-text-muted flex items-center gap-1">
                <BookOpen className="w-3 h-3" />
                <span>Căn cứ pháp lý:</span>
              </div>
              <div className="flex flex-wrap gap-1.5">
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
                    className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg sl-elevated border hover:border-[#0ea5e9] dark:hover:border-[#bae6fd] text-[11px] font-semibold sl-text-primary transition cursor-pointer"
                    title={`${cit.article_title} — ${cit.doc_title} (${cit.status})`}
                  >
                    <span
                      className={`w-1.5 h-1.5 rounded-full shrink-0 ${
                        cit.status === "Còn hiệu lực"
                          ? "bg-emerald-500"
                          : "bg-amber-500"
                      }`}
                    />
                    <span>
                      Điều {cit.article_number} K{cit.clause_number} •{" "}
                      {cit.doc_number}
                    </span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Nút chuyển sang chat trực tiếp với Luật sư khi tình huống chuyên sâu */}
          {allowExpertCTA &&
            msg.suggest_expert &&
            visitorDetail?.session.mode === "ai" && (
              <div className="mt-2.5 pt-2 border-t border-[#075985]/25">
                <button
                  type="button"
                  onClick={() => setShowHandoverForm(true)}
                  className="w-full flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl bg-[#075985] text-[#bae6fd] hover:opacity-95 text-xs font-bold transition cursor-pointer"
                >
                  <Headset className="w-3.5 h-3.5" />
                  <span>Nhắn tin trực tiếp với Luật sư</span>
                </button>
              </div>
            )}
        </div>
      </div>
    );
  };

  const currentVisitorMode = visitorDetail?.session.mode || "ai";
  const activeLawyerTitle =
    visitorDetail?.session.assigned_lawyer_name || "Luật sư Tư vấn";
  const combinedBadge = unreadVisitorCount + totalExpertWaitingBadge;

  // Nút nổi góc phải dưới
  if (!isOpen) {
    return (
      <button
        type="button"
        onClick={() => onToggleOpen(true)}
        className="fixed bottom-5 right-5 z-50 flex items-center gap-2.5 px-4 py-3 rounded-2xl bg-[#075985] text-[#bae6fd] shadow-2xl border border-[#bae6fd]/50 hover:scale-[1.02] transition cursor-pointer"
      >
        <div className="relative">
          <MessageSquareText className="w-5 h-5" />
          {combinedBadge > 0 && (
            <span className="absolute -top-2 -right-2 min-w-[18px] h-[18px] px-1 rounded-full bg-rose-500 text-white text-[10px] font-extrabold flex items-center justify-center">
              {combinedBadge}
            </span>
          )}
        </div>
        <span className="text-xs font-extrabold text-white">
          Tư vấn Pháp luật
        </span>
      </button>
    );
  }

  return (
    <div
      className={`fixed bottom-4 right-4 z-50 flex flex-col rounded-2xl sl-surface border border-[#075985]/45 shadow-2xl overflow-hidden transition-all duration-200 ${
        expanded || viewMode === "expert"
          ? "w-[calc(100vw-2rem)] sm:w-[820px] h-[min(86vh,670px)]"
          : "w-[calc(100vw-2rem)] sm:w-[420px] h-[min(82vh,590px)]"
      }`}
    >
      {/* THANH HEADER DUY NHẤT, TINH GỌN, DỄ NHÌN */}
      <div className="bg-[#075985] text-white px-4 py-2.5 flex items-center justify-between gap-2 shrink-0">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="w-8 h-8 rounded-xl bg-[#bae6fd]/15 border border-[#bae6fd]/35 flex items-center justify-center text-[#bae6fd] shrink-0">
            {viewMode === "expert" ? (
              <ShieldCheck className="w-4 h-4" />
            ) : currentVisitorMode === "ai" ? (
              <Sparkles className="w-4 h-4" />
            ) : (
              <Scale className="w-4 h-4 text-emerald-300" />
            )}
          </div>
          <div className="min-w-0">
            <div className="text-xs sm:text-[13.5px] font-extrabold truncate">
              {viewMode === "expert"
                ? "Bàn Trực Tư vấn Luật sư"
                : currentVisitorMode === "expert_active"
                ? activeLawyerTitle
                : currentVisitorMode === "waiting_expert"
                ? "Đang kết nối Luật sư..."
                : "Tư vấn Pháp luật"}
            </div>
            <div className="text-[10.5px] text-[#bae6fd]/85 truncate flex items-center gap-1.5">
              <span
                className={`w-1.5 h-1.5 rounded-full shrink-0 ${
                  currentVisitorMode === "expert_active"
                    ? "bg-emerald-400"
                    : currentVisitorMode === "waiting_expert"
                    ? "bg-amber-400 animate-pulse"
                    : "bg-sky-400"
                }`}
              />
              <span>
                {viewMode === "expert"
                  ? "Quản lý hội thoại & trả lời trực tiếp"
                  : currentVisitorMode === "ai"
                  ? "Hỗ trợ tra cứu & tư vấn sơ bộ"
                  : "Trò chuyện trực tiếp cùng Luật sư"}
              </span>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-1 shrink-0">
          {/* Nút hành động chính cho Khách ngay trên Header (bỏ hẳn thanh phụ rườm rà) */}
          {viewMode === "visitor" &&
            (currentVisitorMode === "ai" ? (
              <button
                type="button"
                onClick={() => setShowHandoverForm((prev) => !prev)}
                className="flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-[#bae6fd] text-[#082f49] text-[11px] font-extrabold hover:opacity-95 transition cursor-pointer"
              >
                <Headset className="w-3.5 h-3.5" />
                <span>Gặp Luật sư</span>
              </button>
            ) : (
              <button
                type="button"
                onClick={() => void handleReturnToAI()}
                disabled={sending}
                className="flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-white/15 text-white text-[11px] font-bold hover:bg-white/25 transition cursor-pointer"
              >
                <Bot className="w-3.5 h-3.5" />
                <span>Quay về AI</span>
              </button>
            ))}

          {viewMode === "visitor" && currentVisitorMode === "ai" && (
            <button
              type="button"
              onClick={() => {
                const freshId = getOrCreateSessionId(true);
                setSessionId(freshId);
                setShowHandoverForm(false);
              }}
              disabled={sending}
              className="p-1.5 rounded-lg text-[#bae6fd]/85 hover:bg-white/10 transition cursor-pointer"
              title="Tạo cuộc trò chuyện mới"
            >
              <RefreshCw className="w-3.5 h-3.5" />
            </button>
          )}

          {/* Biểu tượng ổ khóa gọn gàng dành riêng cho Chủ web / Luật sư mở Bàn trực */}
          <button
            type="button"
            onClick={() =>
              setViewMode((prev) => (prev === "visitor" ? "expert" : "visitor"))
            }
            className={`relative p-1.5 rounded-lg transition cursor-pointer ${
              viewMode === "expert"
                ? "bg-[#bae6fd] text-[#082f49]"
                : "text-[#bae6fd]/85 hover:bg-white/10"
            }`}
            title={
              viewMode === "visitor"
                ? "Mở Bàn trực dành cho Luật sư / Quản trị"
                : "Quay về giao diện Khách"
            }
          >
            <Lock className="w-3.5 h-3.5" />
            {totalExpertWaitingBadge > 0 && viewMode === "visitor" && (
              <span className="absolute -top-1 -right-1 min-w-[15px] h-[15px] px-0.5 rounded-full bg-rose-500 text-white text-[9px] font-extrabold flex items-center justify-center">
                {totalExpertWaitingBadge}
              </span>
            )}
          </button>

          <button
            type="button"
            onClick={() => setExpanded((prev) => !prev)}
            className="p-1.5 rounded-lg text-[#bae6fd]/85 hover:bg-white/10 transition cursor-pointer hidden sm:inline-flex"
            title={expanded ? "Thu gọn" : "Mở rộng"}
          >
            {expanded ? (
              <Minimize2 className="w-3.5 h-3.5" />
            ) : (
              <Maximize2 className="w-3.5 h-3.5" />
            )}
          </button>

          <button
            type="button"
            onClick={() => onToggleOpen(false)}
            className="p-1.5 rounded-lg text-[#bae6fd]/85 hover:bg-white/10 transition cursor-pointer"
            title="Đóng"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* ===================================================================== */}
      {/* CHẾ ĐỘ 1: KHUNG CHAT CỦA NGƯỜI DÙNG (TỐI GIẢN, THOÁNG MẮT)             */}
      {/* ===================================================================== */}
      {viewMode === "visitor" && (
        <>
          {/* Khung nhập nhanh thông tin khi khách bấm Gặp Luật sư */}
          {showHandoverForm && currentVisitorMode === "ai" && (
            <div className="p-3.5 sl-elevated border-b space-y-2.5 shrink-0">
              <div className="flex items-center justify-between">
                <span className="text-xs font-extrabold sl-text-primary flex items-center gap-1.5">
                  <Scale className="w-3.5 h-3.5" />
                  Kết nối trực tiếp với Luật sư
                </span>
                <button
                  type="button"
                  onClick={() => setShowHandoverForm(false)}
                  className="text-[11px] sl-text-muted hover:underline cursor-pointer"
                >
                  Đóng
                </button>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="text"
                  value={visitorName}
                  onChange={(e) => setVisitorName(e.target.value)}
                  placeholder="Tên của bạn (tùy chọn)"
                  className="px-2.5 py-1.5 rounded-lg border sl-input text-xs outline-none"
                />
                <input
                  type="text"
                  value={visitorContact}
                  onChange={(e) => setVisitorContact(e.target.value)}
                  placeholder="SĐT / Zalo (tùy chọn)"
                  className="px-2.5 py-1.5 rounded-lg border sl-input text-xs outline-none"
                />
              </div>
              <input
                type="text"
                value={handoverNote}
                onChange={(e) => setHandoverNote(e.target.value)}
                placeholder="Nội dung cần Luật sư tư vấn chuyên sâu..."
                className="w-full px-2.5 py-1.5 rounded-lg border sl-input text-xs outline-none"
              />
              <button
                type="button"
                onClick={() => void handleConfirmHandover()}
                disabled={sending}
                className="w-full py-2 rounded-xl sl-btn-primary font-bold text-xs transition cursor-pointer flex items-center justify-center gap-1.5"
              >
                {sending ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <Headset className="w-3.5 h-3.5" />
                )}
                <span>Bắt đầu trò chuyện với Luật sư</span>
              </button>
            </div>
          )}

          {/* Vùng hội thoại */}
          <div className="flex-1 overflow-y-auto p-4 space-y-3.5 sl-page">
            {visitorDetail?.messages.map((m) =>
              renderMessageItem(
                m,
                true,
                visitorDetail.session.assigned_lawyer_name
              )
            )}

            {/* Gợi ý nhanh gọn gàng khi mới mở chat */}
            {visitorDetail &&
              visitorDetail.messages.length <= 1 &&
              currentVisitorMode === "ai" && (
                <div className="pt-1 flex flex-wrap gap-1.5">
                  {STARTER_PROMPTS.map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      onClick={() => void handleSendVisitorMsg(prompt)}
                      disabled={sending}
                      className="text-left text-[11.5px] px-3 py-1.5 rounded-full sl-surface border hover:border-[#0ea5e9] dark:hover:border-[#bae6fd] sl-text-primary font-medium transition cursor-pointer"
                    >
                      {prompt}
                    </button>
                  ))}
                </div>
              )}

            {sending && (
              <div className="flex items-center gap-2 text-xs sl-text-muted px-1">
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                <span>
                  {currentVisitorMode === "ai"
                    ? "Đang tra cứu quy định..."
                    : "Đang gửi tới Luật sư..."}
                </span>
              </div>
            )}
            <div ref={visitorEndRef} />
          </div>

          {/* Thanh nhập câu hỏi gọn đẹp */}
          <div className="p-3 sl-surface border-t shrink-0">
            <div className="flex items-center gap-2">
              <input
                type="text"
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
                    ? "Nhập câu hỏi pháp luật cần tư vấn..."
                    : `Nhắn trực tiếp cho ${activeLawyerTitle}...`
                }
                className="flex-1 h-10 px-3.5 rounded-xl border sl-input text-xs outline-none"
              />
              <button
                type="button"
                onClick={() => void handleSendVisitorMsg()}
                disabled={sending || !inputText.trim()}
                className="h-10 px-3.5 rounded-xl sl-btn-primary font-bold text-xs flex items-center justify-center gap-1.5 disabled:opacity-45 cursor-pointer shrink-0"
              >
                {sending ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <Send className="w-3.5 h-3.5" />
                )}
                <span>Gửi</span>
              </button>
            </div>
          </div>
        </>
      )}

      {/* ===================================================================== */}
      {/* CHẾ ĐỘ 2: BÀN TRỰC LUẬT SƯ (ĐẶT TÊN LUẬT SƯ & ĐẶT TÊN KHÁCH TRẢ LỜI)   */}
      {/* ===================================================================== */}
      {viewMode === "expert" && (
        <div className="flex-1 flex flex-col min-h-0 sl-page">
          {!expertToken ? (
            <div className="flex-1 flex items-center justify-center p-6">
              <form
                onSubmit={(e) => void handleExpertLogin(e)}
                className="w-full max-w-sm p-6 rounded-2xl sl-surface border space-y-4 shadow-md"
              >
                <div className="flex items-center gap-2.5">
                  <div className="w-10 h-10 rounded-xl bg-[#075985] text-[#bae6fd] flex items-center justify-center">
                    <Scale className="w-5 h-5" />
                  </div>
                  <div>
                    <h3 className="text-sm font-extrabold sl-text-primary">
                      Đăng nhập Bàn Trực Luật sư
                    </h3>
                    <p className="text-[11px] sl-text-muted">
                      Trả lời trực tiếp khách hàng & cài đặt tên Luật sư
                    </p>
                  </div>
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs font-bold sl-text-secondary block">
                    Mật khẩu quản trị
                  </label>
                  <input
                    type="password"
                    value={expertPasswordInput}
                    onChange={(e) => setExpertPasswordInput(e.target.value)}
                    placeholder="Nhập mật khẩu..."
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
                  <span>Vào Bàn Trực</span>
                </button>
              </form>
            </div>
          ) : (
            <>
              {/* Thanh công cụ Bàn trực */}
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
                    <span>Hội thoại ({expertSessions.length})</span>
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
                    <span>Cài đặt Luật sư & AI</span>
                  </button>
                </div>

                <button
                  type="button"
                  onClick={() => {
                    setExpertToken("");
                    window.localStorage.removeItem("smart_legal_expert_token");
                  }}
                  className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg sl-surface border text-[11px] font-bold text-rose-600 hover:bg-rose-50 cursor-pointer"
                >
                  <LogOut className="w-3 h-3" />
                  <span>Đăng xuất</span>
                </button>
              </div>

              {expertTab === "inbox" ? (
                <div className="flex-1 flex flex-col sm:flex-row min-h-0">
                  {/* Cột trái: Danh sách khách */}
                  <div className="w-full sm:w-60 border-b sm:border-b-0 sm:border-r sl-surface flex flex-col shrink-0 max-h-40 sm:max-h-none">
                    <div className="p-2 border-b flex items-center gap-1">
                      <button
                        type="button"
                        onClick={() => setExpertFilter("all")}
                        className={`flex-1 py-1 rounded-lg text-[11px] font-bold cursor-pointer ${
                          expertFilter === "all"
                            ? "bg-[#075985] text-[#bae6fd]"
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
                            ? "bg-[#075985] text-[#bae6fd]"
                            : "sl-elevated sl-text-secondary"
                        }`}
                      >
                        Chờ Luật sư
                      </button>
                    </div>

                    <div className="flex-1 overflow-y-auto divide-y">
                      {expertSessions.length === 0 ? (
                        <div className="p-4 text-center text-xs sl-text-muted">
                          Chưa có hội thoại nào.
                        </div>
                      ) : (
                        expertSessions.map((sess) => {
                          const active =
                            sess.session_id === selectedExpertSessionId;
                          return (
                            <button
                              key={sess.session_id}
                              type="button"
                              onClick={() => {
                                setSelectedExpertSessionId(sess.session_id);
                                setEditingCustomer(false);
                              }}
                              className={`w-full text-left p-2.5 transition cursor-pointer ${
                                active
                                  ? "bg-[#bae6fd]/55 dark:bg-[#bae6fd]/15"
                                  : "hover:bg-[#bae6fd]/25"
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
                                <div className="text-[10.5px] font-semibold text-emerald-700 dark:text-emerald-300 truncate">
                                  {sess.visitor_contact}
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
                                    ? "Chờ Luật sư"
                                    : sess.mode === "expert_active"
                                    ? "Đang tư vấn"
                                    : "AI"}
                                </span>
                                <span className="text-[10px] sl-text-muted">
                                  {formatTimeShort(sess.updated_at)}
                                </span>
                              </div>
                            </button>
                          );
                        })
                      )}
                    </div>
                  </div>

                  {/* Cột phải: Hội thoại & Đặt tên khách + Đặt tên Luật sư trả lời */}
                  <div className="flex-1 flex flex-col min-h-0">
                    {selectedExpertDetail ? (
                      <>
                        {/* Đầu khung hội thoại: Cho phép đặt tên cho người khách đang trả lời ngay tại chỗ */}
                        <div className="px-3.5 py-2 sl-surface border-b shrink-0">
                          {!editingCustomer ? (
                            <div className="flex items-center justify-between gap-2">
                              <div className="flex items-center gap-2 min-w-0">
                                <div className="min-w-0">
                                  <div className="text-xs font-extrabold sl-text-primary truncate flex items-center gap-1.5">
                                    <span>
                                      {selectedExpertDetail.session.visitor_name}
                                    </span>
                                    {selectedExpertDetail.session
                                      .visitor_contact && (
                                      <span className="font-semibold sl-text-muted">
                                        •{" "}
                                        {
                                          selectedExpertDetail.session
                                            .visitor_contact
                                        }
                                      </span>
                                    )}
                                  </div>
                                </div>
                                <button
                                  type="button"
                                  onClick={handleStartEditCustomer}
                                  className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md sl-elevated border text-[10.5px] font-bold sl-text-secondary hover:border-[#0ea5e9] cursor-pointer shrink-0"
                                  title="Đặt tên hoặc ghi chú cho người khách này"
                                >
                                  <Pencil className="w-2.5 h-2.5" />
                                  <span>Đặt tên khách</span>
                                </button>
                              </div>

                              {selectedExpertDetail.session.mode !== "ai" ? (
                                <button
                                  type="button"
                                  onClick={() =>
                                    void handleExpertSwitchMode("ai")
                                  }
                                  className="px-2.5 py-1 rounded-lg sl-elevated border text-[11px] font-bold sl-text-primary hover:border-[#0ea5e9] cursor-pointer shrink-0"
                                >
                                  Hoàn tất (Trả về AI)
                                </button>
                              ) : (
                                <button
                                  type="button"
                                  onClick={() =>
                                    void handleExpertSwitchMode("expert_active")
                                  }
                                  className="px-2.5 py-1 rounded-lg bg-emerald-600 text-white text-[11px] font-bold hover:opacity-90 cursor-pointer shrink-0"
                                >
                                  Tham gia tư vấn
                                </button>
                              )}
                            </div>
                          ) : (
                            <form
                              onSubmit={(e) => void handleSaveCustomerRename(e)}
                              className="flex flex-wrap items-center gap-1.5"
                            >
                              <input
                                type="text"
                                value={editCustomerName}
                                onChange={(e) =>
                                  setEditCustomerName(e.target.value)
                                }
                                placeholder="Đặt tên khách (VD: Anh Nam - Đất đai)"
                                className="flex-1 min-w-[150px] px-2.5 py-1 rounded-lg border sl-input text-xs outline-none"
                                autoFocus
                              />
                              <input
                                type="text"
                                value={editCustomerContact}
                                onChange={(e) =>
                                  setEditCustomerContact(e.target.value)
                                }
                                placeholder="SĐT / Ghi chú"
                                className="w-32 px-2.5 py-1 rounded-lg border sl-input text-xs outline-none"
                              />
                              <button
                                type="submit"
                                disabled={savingCustomerName}
                                className="px-2.5 py-1 rounded-lg bg-emerald-600 text-white text-xs font-bold flex items-center gap-1 cursor-pointer"
                              >
                                <Check className="w-3.5 h-3.5" />
                                <span>Lưu</span>
                              </button>
                              <button
                                type="button"
                                onClick={() => setEditingCustomer(false)}
                                className="px-2 py-1 rounded-lg sl-elevated border text-xs sl-text-muted cursor-pointer"
                              >
                                Hủy
                              </button>
                            </form>
                          )}
                        </div>

                        {/* Nội dung tin nhắn */}
                        <div className="flex-1 overflow-y-auto p-3.5 space-y-3">
                          {selectedExpertDetail.messages.map((m) =>
                            renderMessageItem(
                              m,
                              false,
                              selectedExpertDetail.session.assigned_lawyer_name
                            )
                          )}
                          <div ref={expertEndRef} />
                        </div>

                        {/* Khung gõ trả lời kèm ô chọn/đặt Tên Luật sư hiển thị trực tiếp bên máy khách */}
                        <div className="p-3 sl-surface border-t space-y-2 shrink-0">
                          <div className="flex items-center gap-2 text-[11px]">
                            <span className="font-bold sl-text-muted flex items-center gap-1 shrink-0">
                              <UserCheck className="w-3.5 h-3.5 text-emerald-600" />
                              Tên Luật sư hiển thị:
                            </span>
                            <input
                              type="text"
                              value={lawyerDisplayName}
                              onFocus={() => {
                                lawyerInputFocusedRef.current = true;
                              }}
                              onBlur={() => {
                                lawyerInputFocusedRef.current = false;
                                void handleSaveLawyerDisplayName();
                              }}
                              onChange={(e) => {
                                setLawyerDisplayName(e.target.value);
                                setLawyerNameSaved(false);
                              }}
                              onKeyDown={(e) => {
                                if (e.key === "Enter") {
                                  e.preventDefault();
                                  (e.target as HTMLInputElement).blur();
                                }
                              }}
                              placeholder="Nhập tên Luật sư..."
                              className="flex-1 max-w-[230px] px-2.5 py-1 rounded-lg border sl-input text-xs font-bold outline-none"
                            />
                            <button
                              type="button"
                              onClick={() => void handleSaveLawyerDisplayName()}
                              disabled={!lawyerDisplayName.trim()}
                              className="px-2.5 py-1 rounded-lg sl-elevated border text-[11px] font-bold sl-text-primary hover:border-[#0ea5e9] cursor-pointer disabled:opacity-45 shrink-0 flex items-center gap-1"
                            >
                              {lawyerNameSaved ? (
                                <>
                                  <Check className="w-3 h-3 text-emerald-600" />
                                  <span className="text-emerald-700 dark:text-emerald-300">
                                    Đã lưu
                                  </span>
                                </>
                              ) : (
                                <span>Lưu tên</span>
                              )}
                            </button>
                          </div>

                          <div className="flex items-center gap-2">
                            <input
                              type="text"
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
                              placeholder={`Trả lời cho ${selectedExpertDetail.session.visitor_name}...`}
                              className="flex-1 h-10 px-3.5 rounded-xl border sl-input text-xs outline-none"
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
                                <Send className="w-3.5 h-3.5" />
                              )}
                              <span>Gửi</span>
                            </button>
                          </div>
                        </div>
                      </>
                    ) : (
                      <div className="flex-1 flex items-center justify-center p-6 text-xs sl-text-muted text-center">
                        Chọn một cuộc hội thoại bên trái để bắt đầu tư vấn.
                      </div>
                    )}
                  </div>
                </div>
              ) : (
                /* TAB CÀI ĐẶT TÊN LUẬT SƯ MẶC ĐỊNH, GEMINI API & MẬT KHẨU */
                <div className="flex-1 overflow-y-auto p-5">
                  <form
                    onSubmit={(e) => void handleSaveExpertConfig(e)}
                    className="max-w-lg mx-auto p-5 rounded-2xl sl-surface border space-y-4"
                  >
                    <div className="flex items-center justify-between gap-2 pb-2 border-b">
                      <h4 className="text-sm font-extrabold sl-text-primary flex items-center gap-1.5">
                        <KeyRound className="w-4 h-4" />
                        <span>Cài đặt Tên Luật sư & Gemini AI</span>
                      </h4>
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold ${
                          expertConfig?.ai_ready
                            ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
                            : "bg-amber-500/15 text-amber-700 dark:text-amber-300"
                        }`}
                      >
                        {expertConfig?.ai_ready
                          ? `AI: ${expertConfig.resolved_top_model || "Đã bật"}`
                          : "Chưa gắn API Key"}
                      </span>
                    </div>

                    <div className="space-y-1.5">
                      <label className="text-xs font-bold sl-text-secondary block">
                        Tên Luật sư mặc định khi trả lời khách
                      </label>
                      <input
                        type="text"
                        value={defaultLawyerInput}
                        onChange={(e) => setDefaultLawyerInput(e.target.value)}
                        placeholder="VD: Luật sư Thành Trung"
                        className="w-full px-3 py-2 rounded-xl border sl-input text-xs font-bold outline-none"
                      />
                    </div>

                    <div className="space-y-1.5">
                      <label className="text-xs font-bold sl-text-secondary block">
                        Khóa Gemini API
                        {expertConfig?.masked_api_key
                          ? ` (${expertConfig.masked_api_key})`
                          : ""}
                      </label>
                      <input
                        type="password"
                        value={apiKeyInput}
                        onChange={(e) => setApiKeyInput(e.target.value)}
                        placeholder="Bỏ trống nếu giữ nguyên khóa hiện tại..."
                        className="w-full px-3 py-2 rounded-xl border sl-input text-xs outline-none"
                      />
                    </div>

                    <div className="space-y-1.5">
                      <label className="text-xs font-bold sl-text-secondary block">
                        Model Gemini ưu tiên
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
                            "gemini-3.8-flash",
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
                        Đổi mật khẩu Bàn trực (bỏ trống nếu giữ nguyên)
                      </label>
                      <input
                        type="password"
                        value={newPasswordInput}
                        onChange={(e) => setNewPasswordInput(e.target.value)}
                        placeholder="Nhập mật khẩu mới..."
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
                      <span>Lưu cài đặt</span>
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
