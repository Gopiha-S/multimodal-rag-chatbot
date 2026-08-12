import { useState, useRef, ChangeEvent, KeyboardEvent, DragEvent } from "react";
import { Paperclip, Send, Loader2, Trash2 } from "lucide-react";
import LinkPreviewCard, { LinkPreview } from "./LinkPreviewCard";
import VoiceRecorder from "./VoiceRecorder";
import ImageGenerator from "./ImageGenerator";
import PDFGenerator from "./PDFGenerator";

const URL_REGEX = /https?:\/\/[^\s]+/g;

export interface PendingAttachment {
  id: string;
  filename: string;
  modality: string;
  previewUrl?: string;
}

interface ChatInputProps {
  conversationId: string;
  onSend: (message: string, attachmentIds: string[]) => void;
  apiBase: string;
}

export default function ChatInput({ conversationId, onSend, apiBase }: ChatInputProps) {
  const [text, setText] = useState("");
  const [linkPreviews, setLinkPreviews] = useState<LinkPreview[]>([]);
  const [pendingAttachments, setPendingAttachments] = useState<PendingAttachment[]>([]);
  const [extractingCount, setExtractingCount] = useState(0);
  const isExtractingLink = extractingCount > 0;
  const extractingUrlsRef = useRef<Set<string>>(new Set());
  const [isUploading, setIsUploading] = useState(false);
  const [isDragging, setIsDragging] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  async function extractLink(url: string) {
    if (extractingUrlsRef.current.has(url)) return;
    extractingUrlsRef.current.add(url);
    setExtractingCount((c) => c + 1);
    try {
      const res = await fetch(`${apiBase}/link/extract?conversation_id=${conversationId}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url }),
      });
      if (!res.ok) throw new Error("Link extraction failed");
      const data = await res.json();
      
      const newPreview = {
        attachmentId: data.attachment_id,
        url: data.url,
        title: data.title,
        snippet: data.snippet,
      };
      
      setLinkPreviews((prev) => {
        if (prev.some((p) => p.url === url)) return prev;
        return [...prev, newPreview];
      });
      setPendingAttachments((prev) => [
        ...prev,
        { id: data.attachment_id, filename: data.title, modality: "link" },
      ]);
    } catch (err) {
      console.error(err);
      extractingUrlsRef.current.delete(url);
    } finally {
      setExtractingCount((c) => Math.max(0, c - 1));
    }
  }

  async function handleTextChange(e: ChangeEvent<HTMLTextAreaElement>) {
    const value = e.target.value;
    setText(value);

    // Auto-resize textarea height
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 180)}px`;
    }

    const matches = value.match(URL_REGEX);
    if (matches) {
      const existingUrls = linkPreviews.map((p) => p.url);
      const newUrls = matches.filter((url) => !existingUrls.includes(url) && !extractingUrlsRef.current.has(url));
      for (const url of newUrls) {
        extractLink(url);
      }
    }
  }

  async function uploadFile(file: File) {
    setIsUploading(true);
    try {
      const form = new FormData();
      form.append("conversation_id", conversationId);
      form.append("file", file);

      const res = await fetch(`${apiBase}/upload`, {
        method: "POST",
        body: form,
      });
      if (!res.ok) throw new Error("Upload failed");
      const data = await res.json();

      let previewUrl = undefined;
      if (data.modality === "image") {
        previewUrl = `${apiBase}/files/uploads/${data.attachment_id}`; // Fallback preview
      }

      setPendingAttachments((prev) => [
        ...prev,
        { id: data.attachment_id, filename: data.filename, modality: data.modality, previewUrl },
      ]);
    } catch (err) {
      console.error(err);
      alert("Failed to upload attachment. Please try again.");
    } finally {
      setIsUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  function handleFileSelect(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) uploadFile(file);
  }

  function handleSend() {
    if (!text.trim() && pendingAttachments.length === 0) return;
    onSend(
      text,
      pendingAttachments.map((a) => a.id)
    );
    setText("");
    setLinkPreviews([]);
    extractingUrlsRef.current.clear();
    setPendingAttachments([]);
    if (textareaRef.current) textareaRef.current.style.height = "auto";
  }

  function handleKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }

  // Drag and drop handlers
  function handleDragOver(e: DragEvent) {
    e.preventDefault();
    setIsDragging(true);
  }

  function handleDragLeave() {
    setIsDragging(false);
  }

  function handleDrop(e: DragEvent) {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (file) {
      const ext = file.name.split(".").pop()?.toLowerCase();
      const allowed = ["png", "jpg", "jpeg", "webp", "gif", "wav", "mp3", "flac", "m4a", "ogg", "mp4", "mov", "avi", "mkv", "pdf"];
      if (ext && allowed.includes(ext)) {
        uploadFile(file);
      } else {
        alert("Unsupported file type dropped.");
      }
    }
  }

  const removeAttachment = (id: string) => {
    setPendingAttachments((prev) => prev.filter((a) => a.id !== id));
    setLinkPreviews((prev) => {
      const removed = prev.find((p) => p.attachmentId === id);
      if (removed) {
        extractingUrlsRef.current.delete(removed.url);
      }
      return prev.filter((p) => p.attachmentId !== id);
    });
  };

  return (
    <div 
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
      className={`flex flex-col gap-3 border-t border-slate-100 dark:border-slate-800 bg-white/80 dark:bg-slate-900/80 backdrop-blur-md p-4 transition-all duration-200 ${
        isDragging ? "ring-2 ring-indigo-500 ring-offset-2 dark:ring-offset-slate-900" : ""
      }`}
    >
      {/* Attachments preview tray */}
      {(linkPreviews.length > 0 || pendingAttachments.length > 0) && (
        <div className="flex flex-col gap-2">
          {linkPreviews.map((preview) => (
            <LinkPreviewCard
              key={preview.attachmentId}
              preview={preview}
              onRemove={() => removeAttachment(preview.attachmentId)}
            />
          ))}

          {pendingAttachments.filter((a) => a.modality !== "link").length > 0 && (
            <div className="flex flex-wrap gap-2 max-h-28 overflow-y-auto py-1">
              {pendingAttachments
                .filter((a) => a.modality !== "link")
                .map((a) => (
                  <div
                    key={a.id}
                    className="group relative flex items-center gap-2 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 pl-3 pr-2.5 py-1.5 text-xs text-slate-700 dark:text-slate-300 hover:border-slate-300 dark:hover:border-slate-700 transition-all duration-150"
                  >
                    <span className="text-[10px] opacity-70">
                      {a.modality === "image" ? "🖼️" : a.modality === "audio" ? "🎵" : a.modality === "video" ? "🎥" : "📄"}
                    </span>
                    <span className="truncate max-w-[150px] font-semibold text-[11px]">
                      {a.filename}
                    </span>
                    <button
                      type="button"
                      onClick={() => removeAttachment(a.id)}
                      className="ml-1 text-slate-400 hover:text-red-500 rounded p-0.5 transition-colors"
                      title="Remove attachment"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
            </div>
          )}
        </div>
      )}

      {/* Input row */}
      <div className="flex items-end gap-2.5">
        {/* Actions Tray */}
        <div className="flex items-center gap-0.5 bg-slate-50 dark:bg-slate-950 rounded-full border border-slate-200/50 dark:border-slate-800/50 p-0.5">
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="rounded-full p-2.5 text-slate-500 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 hover:text-indigo-500 dark:hover:text-indigo-400 transition-all duration-200"
            title="Attach image, audio, video, or PDF"
            disabled={isUploading}
          >
            {isUploading ? (
              <Loader2 className="h-5 w-5 animate-spin text-indigo-500" />
            ) : (
              <Paperclip className="h-5 w-5" />
            )}
          </button>
          
          <input
            ref={fileInputRef}
            type="file"
            className="hidden"
            accept="image/*,audio/*,video/*,.pdf"
            onChange={handleFileSelect}
          />

          <VoiceRecorder
            conversationId={conversationId}
            apiBase={apiBase}
            onTranscriptReady={(transcript, attachment) => {
              setText((prev) => prev ? `${prev} ${transcript}` : transcript);
              setPendingAttachments((prev) => [...prev, attachment]);
            }}
          />

          <ImageGenerator
            conversationId={conversationId}
            apiBase={apiBase}
            onImageGenerated={(attachment) => {
              setPendingAttachments((prev) => [...prev, attachment]);
            }}
          />

          <PDFGenerator
            conversationId={conversationId}
            apiBase={apiBase}
            onPdfGenerated={(attachment) => {
              setPendingAttachments((prev) => [...prev, attachment]);
            }}
          />
        </div>

        {/* Text Area */}
        <div className="relative flex-1">
          <textarea
            ref={textareaRef}
            value={text}
            onChange={handleTextChange}
            onKeyDown={handleKeyDown}
            placeholder="Message the assistant, paste a link, or drag & drop files..."
            rows={1}
            style={{ minHeight: "44px" }}
            className="w-full resize-none rounded-2xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 px-4 py-3 text-sm text-slate-800 dark:text-slate-200 placeholder-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 disabled:opacity-60 transition-all duration-150"
          />
          {isExtractingLink && (
            <div className="absolute right-3.5 top-3 flex items-center gap-1.5 text-[10px] text-indigo-500 dark:text-indigo-400 font-medium">
              <Loader2 className="h-3 w-3 animate-spin" />
              <span>Analyzing url...</span>
            </div>
          )}
        </div>

        {/* Send Button */}
        <button
          type="button"
          onClick={handleSend}
          disabled={isUploading || isExtractingLink || (!text.trim() && pendingAttachments.length === 0)}
          className="flex h-11 w-11 items-center justify-center rounded-full bg-indigo-600 text-white hover:bg-indigo-700 shadow-md shadow-indigo-600/20 active:scale-95 disabled:opacity-40 disabled:scale-100 disabled:shadow-none transition-all duration-200"
        >
          <Send className="h-4.5 w-4.5" />
        </button>
      </div>
    </div>
  );
}
