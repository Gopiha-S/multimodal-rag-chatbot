import { Globe, X } from "lucide-react";

export interface LinkPreview {
  attachmentId: string;
  url: string;
  title: string;
  snippet: string;
}

interface Props {
  preview: LinkPreview;
  onRemove: () => void;
}

export default function LinkPreviewCard({ preview, onRemove }: Props) {
  return (
    <div className="flex items-start justify-between gap-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/50 backdrop-blur-sm p-3 transition-all duration-200 hover:shadow-sm">
      <div className="flex gap-2.5 min-w-0">
        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-500/10 text-indigo-500 dark:text-indigo-400">
          <Globe className="h-4.5 w-4.5" />
        </div>
        <div className="min-w-0">
          <p className="truncate text-xs font-semibold text-slate-800 dark:text-slate-200">
            {preview.title || "Link Attachment"}
          </p>
          <a
            href={preview.url}
            target="_blank"
            rel="noopener noreferrer"
            className="truncate text-[10px] text-indigo-500 dark:text-indigo-400 block hover:underline"
          >
            {preview.url}
          </a>
          {preview.snippet && (
            <p className="mt-1 line-clamp-2 text-[10px] leading-relaxed text-slate-500 dark:text-slate-400">
              {preview.snippet}
            </p>
          )}
        </div>
      </div>
      <button
        type="button"
        onClick={onRemove}
        className="shrink-0 rounded-md p-1 text-slate-400 hover:bg-slate-200/50 dark:hover:bg-slate-800/50 hover:text-slate-600 dark:hover:text-slate-200 transition-colors"
        title="Remove link"
      >
        <X className="h-3.5 w-3.5" />
      </button>
    </div>
  );
}
