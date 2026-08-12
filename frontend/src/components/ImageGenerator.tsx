import { useState, useRef, useEffect } from "react";
import { Sparkles, Loader2, ArrowRight, Check, Image as ImageIcon } from "lucide-react";

interface ImageGeneratorProps {
  conversationId: string;
  onImageGenerated: (attachment: { id: string; filename: string; modality: string; previewUrl: string }) => void;
  apiBase: string;
}

export default function ImageGenerator({ conversationId, onImageGenerated, apiBase }: ImageGeneratorProps) {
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
      const res = await fetch(`${apiBase}/generate-image`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          conversation_id: conversationId,
          prompt: prompt.trim(),
        }),
      });

      if (!res.ok) throw new Error("Image generation failed");
      const data = await res.json();

      setSuccess(true);
      setTimeout(() => {
        onImageGenerated({
          id: data.attachment_id,
          filename: `AI Generated: ${prompt.trim()}`,
          modality: "image",
          previewUrl: data.image_url,
        });
        setIsOpen(false);
        setPrompt("");
        setSuccess(false);
      }, 1000);
    } catch (err) {
      console.error(err);
      alert("Failed to generate image. Please verify Hugging Face Token is configured on the server.");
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
            ? "bg-indigo-500 text-white shadow-md shadow-indigo-500/20"
            : "text-slate-500 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 hover:text-indigo-500 dark:hover:text-indigo-400"
        }`}
        title="Generate AI Image"
      >
        <Sparkles className="h-5 w-5" />
      </button>

      {isOpen && (
        <div className="absolute bottom-14 left-0 md:left-auto md:right-0 z-50 w-72 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4 shadow-xl shadow-slate-200/50 dark:shadow-black/50 animate-in fade-in slide-in-from-bottom-2 duration-200">
          <div className="flex items-center gap-2 mb-3">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-500/10 text-indigo-500 dark:text-indigo-400">
              <ImageIcon className="h-4 w-4" />
            </div>
            <h4 className="text-xs font-bold text-slate-800 dark:text-slate-200">
              Generate AI Image (FLUX)
            </h4>
          </div>

          <div className="relative">
            <textarea
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder="Describe the image you want to generate..."
              disabled={isGenerating || success}
              rows={3}
              className="w-full resize-none rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 p-2.5 text-xs text-slate-800 dark:text-slate-200 placeholder-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 disabled:opacity-60 transition-all"
            />
            {prompt && !isGenerating && !success && (
              <button
                type="button"
                onClick={handleGenerate}
                className="absolute bottom-2.5 right-2.5 flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-500 text-white hover:bg-indigo-600 shadow-md shadow-indigo-500/20 active:scale-95 transition-all"
              >
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            )}
          </div>

          {isGenerating && (
            <div className="mt-3 flex items-center justify-center gap-2 rounded-xl bg-indigo-500/5 dark:bg-indigo-400/5 py-4 text-xs font-semibold text-indigo-500 dark:text-indigo-400 border border-dashed border-indigo-500/20">
              <Loader2 className="h-4 w-4 animate-spin" />
              <span>Generating masterpiece...</span>
            </div>
          )}

          {success && (
            <div className="mt-3 flex items-center justify-center gap-2 rounded-xl bg-emerald-500/10 py-4 text-xs font-semibold text-emerald-600 dark:text-emerald-400 border border-emerald-500/20">
              <Check className="h-4 w-4" />
              <span>Attaching image!</span>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
