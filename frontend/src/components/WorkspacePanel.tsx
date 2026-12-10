import React, { useState } from "react";
import {
  Bookmark,
  FileDown,
  Trash2,
  Plus,
  Tag,
  Edit3,
  Check,
  X,
  Loader2,
  FileText,
} from "lucide-react";
import {
  createWorkspaceNote,
  deleteWorkspaceNote,
  exportWorkspaceDocx,
  updateWorkspaceNote,
} from "../api/client";
import type { WorkspaceNote } from "../types/legal";

interface WorkspacePanelProps {
  notes: WorkspaceNote[];
  loading: boolean;
  onRefreshNotes: () => Promise<void>;
}

export const WorkspacePanel: React.FC<WorkspacePanelProps> = ({
  notes,
  loading,
  onRefreshNotes,
}) => {
  const [exporting, setExporting] = useState<boolean>(false);
  const [showCreateForm, setShowCreateForm] = useState<boolean>(false);

  const [docNumber, setDocNumber] = useState<string>("45/2019/QH14");
  const [articleLabel, setArticleLabel] = useState<string>("");
  const [clauseExcerpt, setClauseExcerpt] = useState<string>("");
  const [userNote, setUserNote] = useState<string>("");
  const [tagsInput, setTagsInput] = useState<string>("Lao động, Tư vấn");
  const [submitting, setSubmitting] = useState<boolean>(false);

  const [editingId, setEditingId] = useState<number | null>(null);
  const [editingNoteText, setEditingNoteText] = useState<string>("");
  const [editingTagsText, setEditingTagsText] = useState<string>("");

  const handleExportWord = async () => {
    setExporting(true);
    try {
      await exportWorkspaceDocx();
    } catch (err) {
      console.error("Lỗi khi xuất tệp Word:", err);
      alert("Không thể xuất tệp Word. Vui lòng kiểm tra kết nối máy chủ.");
    } finally {
      setExporting(false);
    }
  };

  const handleCreateNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!articleLabel.trim() || !clauseExcerpt.trim() || !userNote.trim()) {
      return;
    }

    setSubmitting(true);
    try {
      const tags = tagsInput
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean);
      await createWorkspaceNote({
        doc_number: docNumber.trim(),
        article_label: articleLabel.trim(),
        clause_excerpt: clauseExcerpt.trim(),
        user_note: userNote.trim(),
        tags,
      });
      setArticleLabel("");
      setClauseExcerpt("");
      setUserNote("");
      setShowCreateForm(false);
      await onRefreshNotes();
    } catch (err) {
      console.error("Không thể tạo ghi chú:", err);
    } finally {
      setSubmitting(false);
    }
  };

  const handleStartEdit = (note: WorkspaceNote) => {
    setEditingId(note.id);
    setEditingNoteText(note.user_note);
    setEditingTagsText(note.tags.join(", "));
  };

  const handleSaveEdit = async (noteId: number) => {
    if (!editingNoteText.trim()) return;
    try {
      const tags = editingTagsText
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean);
      await updateWorkspaceNote(noteId, {
        user_note: editingNoteText.trim(),
        tags,
      });
      setEditingId(null);
      await onRefreshNotes();
    } catch (err) {
      console.error("Không thể cập nhật ghi chú:", err);
    }
  };

  const handleDelete = async (noteId: number) => {
    try {
      await deleteWorkspaceNote(noteId);
      await onRefreshNotes();
    } catch (err) {
      console.error("Không thể xóa ghi chú:", err);
    }
  };

  return (
    <div className="sl-surface rounded-3xl border overflow-hidden">
      {/* Header Sổ tay đồng bộ Sáng/Tối (#002941 & #B6DFED) */}
      <div className="sl-hero px-6 py-5 border-b flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-2 px-2.5 py-0.5 rounded-full bg-[#002941] text-[#B6DFED] text-[11px] font-extrabold uppercase tracking-wider">
            <Bookmark className="w-3.5 h-3.5" />
            <span>Sổ tay pháp lý cá nhân</span>
          </div>
          <h2 className="text-xl font-extrabold sl-text-primary">
            Sổ Tay Điều Khoản & Ghi Chú Nghiên Cứu ({notes.length})
          </h2>
          <p className="text-xs sl-text-secondary font-medium">
            Lưu trữ các điều luật quan trọng trong quá trình tra cứu và xuất hồ
            sơ báo cáo ra tệp Word
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => setShowCreateForm((prev) => !prev)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl sl-surface border sl-border-strong sl-text-primary hover:border-[#002941] text-xs font-bold transition cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            <span>Thêm ghi chú mới</span>
          </button>

          <button
            type="button"
            onClick={handleExportWord}
            disabled={exporting || notes.length === 0}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl sl-btn-primary disabled:opacity-40 text-xs font-extrabold shadow-xs transition cursor-pointer"
          >
            {exporting ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Đang tạo tệp Word...</span>
              </>
            ) : (
              <>
                <FileDown className="w-4 h-4" />
                <span>Tải báo cáo Word</span>
              </>
            )}
          </button>
        </div>
      </div>

      <div className="p-6 space-y-6">
        {showCreateForm && (
          <form
            onSubmit={handleCreateNote}
            className="sl-elevated border rounded-2xl p-5 space-y-4"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-extrabold sl-text-primary">
                Thêm điều khoản & nhận định pháp lý mới vào Sổ tay
              </h3>
              <button
                type="button"
                onClick={() => setShowCreateForm(false)}
                className="sl-text-muted hover:opacity-80 cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <div>
                <label className="block text-xs font-bold sl-text-primary mb-1">
                  Số hiệu văn bản
                </label>
                <input
                  type="text"
                  required
                  value={docNumber}
                  onChange={(e) => setDocNumber(e.target.value)}
                  placeholder="VD: 45/2019/QH14"
                  className="w-full px-3 py-2 rounded-xl border sl-input text-xs outline-none"
                />
              </div>
              <div className="md:col-span-2">
                <label className="block text-xs font-bold sl-text-primary mb-1">
                  Tiêu đề Điều / Khoản
                </label>
                <input
                  type="text"
                  required
                  value={articleLabel}
                  onChange={(e) => setArticleLabel(e.target.value)}
                  placeholder="VD: Khoản 2 Điều 35 - Quyền nghỉ việc không cần báo trước"
                  className="w-full px-3 py-2 rounded-xl border sl-input text-xs outline-none"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-bold sl-text-primary mb-1">
                Nội dung trích dẫn điều khoản
              </label>
              <textarea
                rows={2}
                required
                value={clauseExcerpt}
                onChange={(e) => setClauseExcerpt(e.target.value)}
                placeholder="Dán nội dung điều khoản pháp luật..."
                className="w-full p-3 rounded-xl border sl-input text-xs outline-none font-serif"
              />
            </div>

            <div>
              <label className="block text-xs font-bold sl-text-primary mb-1">
                Ghi chú phân tích / Ý kiến tư vấn pháp lý
              </label>
              <textarea
                rows={2}
                required
                value={userNote}
                onChange={(e) => setUserNote(e.target.value)}
                placeholder="Nhập phân tích, lưu ý áp dụng hoặc kết luận tư vấn..."
                className="w-full p-3 rounded-xl border sl-input text-xs outline-none"
              />
            </div>

            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex-1">
                <input
                  type="text"
                  value={tagsInput}
                  onChange={(e) => setTagsInput(e.target.value)}
                  placeholder="Các thẻ phân loại cách nhau bởi dấu phẩy (VD: Lao động, Tiền lương)"
                  className="w-full px-3 py-2 rounded-xl border sl-input text-xs outline-none"
                />
              </div>
              <button
                type="submit"
                disabled={submitting}
                className="px-5 py-2 rounded-xl sl-btn-primary text-xs font-bold transition cursor-pointer"
              >
                {submitting ? "Đang lưu..." : "Lưu ghi chú"}
              </button>
            </div>
          </form>
        )}

        {loading ? (
          <div className="py-12 flex flex-col items-center justify-center gap-2 sl-text-muted">
            <Loader2 className="w-6 h-6 animate-spin sl-text-secondary" />
            <span className="text-xs">Đang tải danh sách ghi chú...</span>
          </div>
        ) : notes.length === 0 ? (
          <div className="p-12 rounded-2xl border border-dashed sl-border text-center space-y-2">
            <FileText className="w-8 h-8 sl-text-muted mx-auto" />
            <div className="text-sm font-bold sl-text-primary">
              Sổ tay của bạn chưa có ghi chú điều luật nào
            </div>
            <p className="text-xs sl-text-muted max-w-md mx-auto">
              Hãy bấm nút <strong>“Lưu sổ tay”</strong> ở bất kỳ điều khoản nào
              trong mục Tra cứu hoặc Đọc văn bản để tập hợp hồ sơ.
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4">
            {notes.map((note) => {
              const isEditing = editingId === note.id;

              return (
                <div
                  key={note.id}
                  className="rounded-2xl border sl-elevated p-5 transition space-y-3"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="px-2.5 py-0.5 rounded-lg bg-[#002941] text-[#B6DFED] font-extrabold text-xs">
                        {note.doc_number}
                      </span>
                      <h3 className="text-sm font-extrabold sl-text-primary">
                        {note.article_label}
                      </h3>
                    </div>

                    <div className="flex items-center gap-1.5">
                      {!isEditing && (
                        <button
                          type="button"
                          onClick={() => handleStartEdit(note)}
                          className="p-1.5 rounded-lg sl-text-muted hover:opacity-100 cursor-pointer"
                          title="Chỉnh sửa ghi chú"
                        >
                          <Edit3 className="w-4 h-4" />
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => handleDelete(note.id)}
                        className="p-1.5 rounded-lg text-rose-500 hover:bg-rose-500/10 cursor-pointer"
                        title="Xóa khỏi Sổ tay"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </div>

                  <blockquote className="p-3.5 rounded-xl sl-surface border-l-4 border-[#002941] dark:border-[#B6DFED] text-xs sl-text-primary font-serif italic leading-relaxed">
                    “{note.clause_excerpt}”
                  </blockquote>

                  {isEditing ? (
                    <div className="space-y-2.5 sl-surface p-3.5 rounded-xl border">
                      <label className="block text-xs font-bold sl-text-primary">
                        Cập nhật nhận định pháp lý:
                      </label>
                      <textarea
                        rows={3}
                        value={editingNoteText}
                        onChange={(e) => setEditingNoteText(e.target.value)}
                        className="w-full p-2.5 rounded-xl border sl-input text-xs outline-none"
                      />
                      <input
                        type="text"
                        value={editingTagsText}
                        onChange={(e) => setEditingTagsText(e.target.value)}
                        placeholder="Nhãn phân loại cách nhau bởi dấu phẩy..."
                        className="w-full px-2.5 py-1.5 rounded-xl border sl-input text-xs outline-none"
                      />
                      <div className="flex justify-end gap-2">
                        <button
                          type="button"
                          onClick={() => setEditingId(null)}
                          className="inline-flex items-center gap-1 px-3 py-1 rounded-lg sl-muted-box border sl-text-primary text-xs font-bold cursor-pointer"
                        >
                          <X className="w-3.5 h-3.5" /> Hủy
                        </button>
                        <button
                          type="button"
                          onClick={() => handleSaveEdit(note.id)}
                          className="inline-flex items-center gap-1 px-3 py-1 rounded-lg sl-btn-primary text-xs font-bold cursor-pointer"
                        >
                          <Check className="w-3.5 h-3.5" /> Lưu thay đổi
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div className="sl-muted-box border rounded-xl p-3.5">
                      <div className="text-[11px] font-extrabold uppercase tracking-wider sl-text-secondary mb-1">
                        Ghi chú & Nhận định pháp lý:
                      </div>
                      <p className="text-xs sl-text-primary leading-relaxed">
                        {note.user_note}
                      </p>
                    </div>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      {note.tags.map((tag, idx) => (
                        <span
                          key={idx}
                          className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-lg sl-badge-ice text-[11px] font-semibold"
                        >
                          <Tag className="w-2.5 h-2.5" />
                          {tag}
                        </span>
                      ))}
                    </div>
                    <span className="text-[11px] sl-text-muted">
                      Lưu lúc:{" "}
                      {new Date(note.created_at).toLocaleString("vi-VN")}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};
