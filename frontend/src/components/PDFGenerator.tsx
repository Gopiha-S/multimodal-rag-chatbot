import { useState, useRef, useEffect } from "react";
import { FileText, Loader2, ArrowRight, Check } from "lucide-react";

interface PDFGeneratorProps {
  conversationId: string;
  onPdfGenerated: (attachment: { id: string; filename: string; modality: string; previewUrl: string }) => void;
  apiBase: string;
}

export default function PDFGenerator({ conversationId, onPdfGenerated, apiBase }: PDFGeneratorProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [prompt, setPrompt] = useState("");
  const [isGenerating, setIsGenerating] = useState(false);
  const [success, setSuccess] = useState(false);
  const popoverRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (popoverRef.current && !popoverRef.current.contains(event.target as Node)) {
        setIsOpen(false);
        setPrompt("");
        setSuccess(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  async function handleGenerate() {
    if (!prompt.trim()) return;
    setIsGenerating(true);
    setSuccess(false);
    try {
      const res = await fetch(`${apiBase}/generate-pdf`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          conversation_id: conversationId,
          prompt: prompt.trim(),
        }),
      });

      if (!res.ok) throw new Error("PDF generation failed");
      const data = await res.json();

      setSuccess(true);
      
      // Programmatically trigger immediate browser download
      try {
        const filename = `${prompt.trim().slice(0, 30)}.pdf`;
        const dlResponse = await fetch(data.pdf_url);
        const blob = await dlResponse.blob();
        const blobUrl = window.URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = blobUrl;
        link.download = filename;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        window.URL.revokeObjectURL(blobUrl);
      } catch (dlErr) {
        console.error("Auto-download failed, opening in new tab:", dlErr);
        window.open(data.pdf_url, "_blank");
      }

      setTimeout(() => {
        onPdfGenerated({
          id: data.attachment_id,
          filename: `${prompt.trim().slice(0, 30)}.pdf`,
          modality: "pdf",
          previewUrl: data.pdf_url,
        });
        setIsOpen(false);
        setPrompt("");
        setSuccess(false);
      }, 1000);
    } catch (err) {
      console.error(err);
      alert("Failed to generate PDF. Please verify Gemini/ChatGPT is configured properly on the server.");
    } finally {
      setIsGenerating(false);
    }
  }

  return (
    <div className="relative" ref={popoverRef}>
      <button
        type="button"
        onClick={() => setIsOpen(!isOpen)}
        className={`rounded-full p-2.5 transition-all duration-200 ${
          isOpen
            ? "bg-rose-500 text-white shadow-md shadow-rose-500/20"
            : "text-slate-500 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 hover:text-rose-500 dark:hover:text-rose-400"
        }`}
        title="Generate AI PDF"
      >
        <FileText className="h-5 w-5" />
      </button>

      {isOpen && (
        <div className="absolute bottom-14 left-0 md:left-auto md:right-0 z-50 w-72 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-xl shadow-slate-200/50 dark:shadow-black/50 animate-in fade-in slide-in-from-bottom-2 duration-200">
          <div className="flex items-center gap-2 mb-3">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-rose-500/10 text-rose-500 dark:text-rose-400">
              <FileText className="h-4 w-4" />
            </div>
            <h4 className="text-xs font-bold text-slate-800 dark:text-slate-200">
              Generate AI PDF Document
            </h4>
          </div>

          <div className="relative">
            <textarea
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder="Describe the PDF you want to generate (e.g. Study guide for quantum mechanics)..."
              disabled={isGenerating || success}
              rows={3}
              className="w-full resize-none rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 p-2.5 text-xs text-slate-800 dark:text-slate-200 placeholder-slate-400 focus:border-rose-500 focus:outline-none focus:ring-1 focus:ring-rose-500 disabled:opacity-60 transition-all"
            />
            {prompt && !isGenerating && !success && (
              <button
                type="button"
                onClick={handleGenerate}
                className="absolute bottom-2.5 right-2.5 flex h-7 w-7 items-center justify-center rounded-lg bg-rose-500 text-white hover:bg-rose-600 shadow-md shadow-rose-500/20 active:scale-95 transition-all"
              >
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            )}
          </div>

          {isGenerating && (
            <div className="mt-3 flex items-center justify-center gap-2 rounded-xl bg-rose-500/5 dark:bg-rose-400/5 py-4 text-xs font-semibold text-rose-500 dark:text-rose-400 border border-dashed border-rose-500/20">
              <Loader2 className="h-4 w-4 animate-spin" />
              <span>Generating document...</span>
            </div>
          )}

          {success && (
            <div className="mt-3 flex items-center justify-center gap-2 rounded-xl bg-emerald-500/10 py-4 text-xs font-semibold text-emerald-600 dark:text-emerald-400 border border-emerald-500/20">
              <Check className="h-4 w-4" />
              <span>Attaching PDF!</span>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
