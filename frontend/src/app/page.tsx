"use client";

import { useState, useEffect, useRef } from "react";
import { 
  Plus, Trash2, Bot, User, Server, Moon, Sun, 
  ChevronDown, ChevronUp, FileText, Video, Music, 
  Image as ImageIcon, Globe, MessageSquare, Sparkles,
  Download, Eye
} from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import ChatInput from "../components/ChatInput";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

interface ConversationSummary {
  conversation_id: string;
  last_updated: number;
  last_message: string | null;
}

interface RetrievedChunk {
  modality: "image" | "audio" | "video" | "text";
  source_ref: string;
  score: number;
  snippet?: string | null;
}

interface Message {
  role: "user" | "assistant";
  content: string;
  created_at: number;
  sources?: RetrievedChunk[];
  image_url?: string;
  pdf_url?: string;
  audio_url?: string;
}

const getFileUrl = (sourceRef: string, apiBase: string) => {
  if (!sourceRef) return "";
  if (sourceRef.startsWith("http://") || sourceRef.startsWith("https://")) {
    return sourceRef;
  }
  if (sourceRef.startsWith("files/")) {
    return `${apiBase}/${sourceRef}`;
  }
  return `${apiBase}/files/${sourceRef}`;
};

export default function Home() {
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeId, setActiveId] = useState<string>("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [isSending, setIsSending] = useState(false);
  const [theme, setTheme] = useState<"light" | "dark">("dark");
  const [selectedModel, setSelectedModel] = useState<"gemini" | "openai">("gemini");
  const [serverOnline, setServerOnline] = useState<boolean | null>(null);
  const [expandedSourcesIdx, setExpandedSourcesIdx] = useState<number | null>(null);

  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Initialize and check health
  useEffect(() => {
    // Apply default dark theme to HTML element
    document.documentElement.setAttribute("data-theme", "dark");
    checkHealth();
    loadConversations();
  }, []);

  // Scroll to bottom when messages change
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const toggleTheme = () => {
    const newTheme = theme === "dark" ? "light" : "dark";
    setTheme(newTheme);
    document.documentElement.setAttribute("data-theme", newTheme);
  };

  const downloadImage = async (url: string, filename: string) => {
    try {
      const response = await fetch(url);
      const blob = await response.blob();
      const blobUrl = window.URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = blobUrl;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.URL.revokeObjectURL(blobUrl);
    } catch (error) {
      console.error("Failed to download image:", error);
      window.open(url, "_blank");
    }
  };

  async function checkHealth() {
    try {
      const res = await fetch(`${API_BASE}/health`);
      if (res.ok) setServerOnline(true);
      else setServerOnline(false);
    } catch {
      setServerOnline(false);
    }
  }

  async function loadConversations() {
    try {
      const res = await fetch(`${API_BASE}/chat/conversations`);
      if (!res.ok) throw new Error("Could not load conversations");
      const data = await res.json();
      setConversations(data);
      
      if (data.length > 0 && !activeId) {
        // Switch to the latest conversation
        switchConversation(data[0].conversation_id);
      } else if (data.length === 0 && !activeId) {
        // Start fresh
        startNewConversation();
      }
    } catch (err) {
      console.error(err);
      if (!activeId) startNewConversation();
    }
  }

  async function switchConversation(id: string) {
    setActiveId(id);
    setExpandedSourcesIdx(null);
    try {
      const res = await fetch(`${API_BASE}/chat/history/${id}`);
      if (!res.ok) throw new Error("Failed to load message history");
      const data = await res.json();
      setMessages(data);
    } catch (err) {
      console.error(err);
      setMessages([]);
    }
  }

  function startNewConversation() {
    const newId = `chat_${Math.random().toString(36).substring(2, 11)}`;
    setActiveId(newId);
    setMessages([]);
    setExpandedSourcesIdx(null);
  }

  async function handleDeleteConversation(id: string, e: React.MouseEvent) {
    e.stopPropagation();
    if (!confirm("Are you sure you want to delete this conversation?")) return;
    try {
      const res = await fetch(`${API_BASE}/chat/conversation/${id}`, {
        method: "DELETE",
      });
      if (!res.ok) throw new Error("Failed to delete chat");
      
      const updatedConversations = conversations.filter((c) => c.conversation_id !== id);
      setConversations(updatedConversations);

      if (activeId === id) {
        if (updatedConversations.length > 0) {
          switchConversation(updatedConversations[0].conversation_id);
        } else {
          startNewConversation();
        }
      }
    } catch (err) {
      console.error(err);
      alert("Error deleting conversation");
    }
  }

  async function handleSendMessage(message: string, attachmentIds: string[]) {
    // 1. Add user message locally
    const userMsg: Message = {
      role: "user",
      content: message,
      created_at: Date.now() / 1000,
    };
    setMessages((prev) => [...prev, userMsg]);
    setIsSending(true);

    try {
      // 2. Query FastAPI
      const res = await fetch(`${API_BASE}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          conversation_id: activeId,
          message: message,
          model: selectedModel,
          attachment_ids: attachmentIds,
        }),
      });

      if (!res.ok) throw new Error("FastAPI Chat response error");
      const data = await res.json();

      // Programmatically trigger immediate browser download if pdf_url is returned
      if (data.pdf_url) {
        try {
          const filename = data.pdf_url.split("/").pop() || "Document.pdf";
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
      }

      // 3. Add assistant message with FAISS sources context
      const assistantMsg: Message = {
        role: "assistant",
        content: data.answer,
        created_at: Date.now() / 1000,
        sources: data.sources,
        image_url: data.image_url,
        pdf_url: data.pdf_url,
        audio_url: data.audio_url,
      };
      setMessages((prev) => [...prev, assistantMsg]);
      
      // 4. Reload conversations list to show newest snippet
      loadConversations();
    } catch (err) {
      console.error(err);
      const errorMsg: Message = {
        role: "assistant",
        content: "⚠️ I encountered an error communicating with the FastAPI RAG server. Please verify the service is running.",
        created_at: Date.now() / 1000,
      };
      setMessages((prev) => [...prev, errorMsg]);
    } finally {
      setIsSending(false);
    }
  }

  const formatLastActive = (timestamp: number) => {
    const date = new Date(timestamp * 1000);
    return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  };

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-slate-50 dark:bg-slate-900 text-slate-800 dark:text-slate-100">
      
      {/* Sidebar */}
      <aside className="hidden md:flex flex-col w-72 glass-sidebar">
        {/* Brand */}
        <div className="flex items-center justify-between p-5 border-b border-slate-200/60 dark:border-slate-800/60">
          <div className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-md shadow-indigo-600/30">
              <Sparkles className="h-4.5 w-4.5 fill-white" />
            </div>
            <span className="font-extrabold text-sm tracking-wide bg-gradient-to-r from-indigo-500 to-violet-500 bg-clip-text text-transparent">
              MULTIMODAL MIND
            </span>
          </div>
          
          {/* Light/Dark Toggle */}
          <button
            onClick={toggleTheme}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-200/50 dark:hover:bg-slate-800/50 hover:text-slate-700 dark:hover:text-slate-200 transition-colors"
            title={theme === "dark" ? "Switch to Light Mode" : "Switch to Dark Mode"}
          >
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>
        </div>

        {/* New Chat Action */}
        <div className="p-4">
          <button
            onClick={startNewConversation}
            className="flex items-center justify-center gap-2 w-full rounded-xl bg-indigo-600 px-4 py-2.5 text-xs font-semibold text-white hover:bg-indigo-700 shadow-md shadow-indigo-600/10 active:scale-[0.98] transition-all duration-150"
          >
            <Plus className="h-4 w-4" />
            New Chat
          </button>
        </div>

        {/* Model Selection */}
        <div className="px-4 pb-4 border-b border-slate-200/60 dark:border-slate-800/60">
          <label className="block text-[10px] font-bold text-slate-400 dark:text-slate-500 uppercase tracking-wider mb-2">
            RAG Grounding Model
          </label>
          <div className="relative">
            <select
              value={selectedModel}
              onChange={(e) => setSelectedModel(e.target.value as "gemini" | "openai")}
              className="w-full appearance-none rounded-xl bg-slate-100 dark:bg-slate-950 px-3.5 py-2.5 pr-10 text-xs font-semibold text-slate-700 dark:text-slate-200 border border-slate-200/50 dark:border-slate-850/50 focus:outline-none focus:ring-2 focus:ring-indigo-500 transition-all duration-200"
            >
              <option value="gemini">Gemini 3.5 Flash</option>
              <option value="openai">OpenAI GPT-4o-mini</option>
            </select>
            <ChevronDown className="absolute right-3.5 top-3.5 h-3.5 w-3.5 pointer-events-none text-slate-400" />
          </div>
        </div>

        {/* History Scroll List */}
        <div className="flex-1 overflow-y-auto px-3 space-y-1.5 pb-4">
          <div className="px-3 mb-2 text-[10px] font-bold text-slate-400 dark:text-slate-500 uppercase tracking-wider">
            Conversations
          </div>
          
          {conversations.length === 0 ? (
            <div className="text-center py-8 text-xs text-slate-400 dark:text-slate-500 font-medium">
              No chat logs yet
            </div>
          ) : (
            conversations.map((c) => {
              const isActive = c.conversation_id === activeId;
              return (
                <div
                  key={c.conversation_id}
                  onClick={() => switchConversation(c.conversation_id)}
                  className={`group relative flex items-center justify-between rounded-xl px-3 py-2.5 cursor-pointer transition-all duration-150 ${
                    isActive
                      ? "bg-slate-200/50 dark:bg-slate-800/60 text-slate-900 dark:text-white font-medium border border-slate-200 dark:border-slate-800"
                      : "hover:bg-slate-100/50 dark:hover:bg-slate-800/20 text-slate-600 dark:text-slate-400 border border-transparent"
                  }`}
                >
                  <div className="flex items-center gap-2.5 min-w-0 pr-6">
                    <MessageSquare className={`h-4 w-4 shrink-0 ${isActive ? "text-indigo-500" : "text-slate-400"}`} />
                    <div className="min-w-0">
                      <p className="truncate text-xs font-semibold">
                        {c.last_message || `Chat #${c.conversation_id.split("_")[1]}`}
                      </p>
                      <span className="text-[9px] opacity-60">
                        {formatLastActive(c.last_updated)}
                      </span>
                    </div>
                  </div>
                  
                  <button
                    onClick={(e) => handleDeleteConversation(c.conversation_id, e)}
                    className="absolute right-2 opacity-0 group-hover:opacity-100 rounded-md p-1 hover:bg-red-500/10 hover:text-red-500 text-slate-400 transition-all duration-150"
                    title="Delete chat"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              );
            })
          )}
        </div>

        {/* Server Status Indicator */}
        <div className="p-4 border-t border-slate-200/60 dark:border-slate-800/60 bg-slate-100/20 dark:bg-slate-950/20">
          <div className="flex items-center justify-between rounded-xl bg-slate-100 dark:bg-slate-950 p-2.5 border border-slate-200/50 dark:border-slate-850/50">
            <div className="flex items-center gap-2">
              <Server className="h-3.5 w-3.5 text-slate-400" />
              <span className="text-[10px] font-semibold text-slate-500 dark:text-slate-400">RAG Server Status</span>
            </div>
            <div className="flex items-center gap-1.5">
              <span className={`h-1.5 w-1.5 rounded-full ${
                serverOnline === true 
                  ? "bg-emerald-500 animate-pulse" 
                  : serverOnline === false 
                  ? "bg-red-500" 
                  : "bg-amber-500"
              }`} />
              <span className="text-[9px] font-bold text-slate-600 dark:text-slate-300">
                {serverOnline === true ? "Online" : serverOnline === false ? "Offline" : "Checking"}
              </span>
            </div>
          </div>
        </div>
      </aside>

      {/* Main chat window */}
      <main className="flex-1 flex flex-col h-full min-w-0">
        
        {/* Mobile Header */}
        <header className="flex md:hidden items-center justify-between px-4 py-3 border-b border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 z-10">
          <div className="flex items-center gap-2">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-600 text-white">
              <Sparkles className="h-3.5 w-3.5 fill-white" />
            </div>
            <span className="font-extrabold text-xs tracking-wider text-indigo-500">MULTIMODAL MIND</span>
          </div>
          <div className="flex gap-2">
            <button
              onClick={startNewConversation}
              className="rounded-lg bg-indigo-500/10 p-1.5 text-indigo-500 hover:bg-indigo-500/20"
              title="New Chat"
            >
              <Plus className="h-4 w-4" />
            </button>
            <button
              onClick={toggleTheme}
              className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
          </div>
        </header>

        {/* Message Log */}
        <div className="flex-1 overflow-y-auto px-4 py-6 md:px-8 space-y-6">
          {messages.length === 0 ? (
            /* Welcome Landing Grid */
            <div className="flex flex-col items-center justify-center min-h-[70vh] max-w-2xl mx-auto text-center space-y-8 animate-in fade-in duration-500">
              <div className="space-y-3">
                <h1 className="text-3xl md:text-4xl font-extrabold tracking-tight bg-gradient-to-r from-indigo-500 via-purple-500 to-pink-500 bg-clip-text text-transparent">
                  How can I help you today?
                </h1>
                <p className="text-sm text-slate-500 dark:text-slate-400 max-w-md mx-auto leading-relaxed">
                  Upload files, drag documents, record voice notes, or generate AI images to chat about them using grounded RAG models.
                </p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 w-full pt-4">
                <div className="flex gap-3.5 text-left p-4 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white/40 dark:bg-slate-900/40 backdrop-blur-sm transition-all hover:scale-[1.02] hover:shadow-sm">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-500/10 text-indigo-500 shrink-0">
                    <FileText className="h-5 w-5" />
                  </div>
                  <div>
                    <h3 className="text-xs font-bold text-slate-800 dark:text-slate-200">Analyze PDF Documents</h3>
                    <p className="text-[10px] text-slate-500 dark:text-slate-400 mt-1 leading-relaxed">
                      Attach PDFs in the input tray. Gemini extracts content and sentence-transformers indexes it.
                    </p>
                  </div>
                </div>

                <div className="flex gap-3.5 text-left p-4 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white/40 dark:bg-slate-900/40 backdrop-blur-sm transition-all hover:scale-[1.02] hover:shadow-sm">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-500/10 text-emerald-500 shrink-0">
                    <Music className="h-5 w-5" />
                  </div>
                  <div>
                    <h3 className="text-xs font-bold text-slate-800 dark:text-slate-200">Record & Index Audio</h3>
                    <p className="text-[10px] text-slate-500 dark:text-slate-400 mt-1 leading-relaxed">
                      Record raw voice logs. Backend transcribes and indexes the voice via CLAP vector space.
                    </p>
                  </div>
                </div>

                <div className="flex gap-3.5 text-left p-4 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white/40 dark:bg-slate-900/40 backdrop-blur-sm transition-all hover:scale-[1.02] hover:shadow-sm">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-purple-500/10 text-purple-500 shrink-0">
                    <ImageIcon className="h-5 w-5" />
                  </div>
                  <div>
                    <h3 className="text-xs font-bold text-slate-800 dark:text-slate-200">Generate AI Images</h3>
                    <p className="text-[10px] text-slate-500 dark:text-slate-400 mt-1 leading-relaxed">
                      Use the sparkles tray to prompt FLUX model. Generated images are appended and searchable.
                    </p>
                  </div>
                </div>

                <div className="flex gap-3.5 text-left p-4 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white/40 dark:bg-slate-900/40 backdrop-blur-sm transition-all hover:scale-[1.02] hover:shadow-sm">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-amber-500/10 text-amber-500 shrink-0">
                    <Globe className="h-5 w-5" />
                  </div>
                  <div>
                    <h3 className="text-xs font-bold text-slate-800 dark:text-slate-200">Scrape Web Links</h3>
                    <p className="text-[10px] text-slate-500 dark:text-slate-400 mt-1 leading-relaxed">
                      Paste urls into the chat block. Link service scraps content to support factual context grounding.
                    </p>
                  </div>
                </div>
              </div>
            </div>
          ) : (
            /* Chat bubble flow */
            <div className="max-w-3xl mx-auto space-y-6">
              {messages.map((m, idx) => {
                const isUser = m.role === "user";
                return (
                  <div
                    key={idx}
                    className={`flex gap-3.5 ${isUser ? "justify-end" : "justify-start"}`}
                  >
                    {/* Avatar for bot */}
                    {!isUser && (
                      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-indigo-500/15 text-indigo-500 border border-indigo-500/20">
                        <Bot className="h-4.5 w-4.5" />
                      </div>
                    )}

                    <div className="flex flex-col gap-1.5 max-w-[85%]">
                      {/* Bubble */}
                      <div
                        className={`rounded-2xl px-4 py-3 text-sm shadow-sm leading-relaxed ${
                          isUser
                            ? "bg-indigo-600 text-white font-medium rounded-tr-none"
                            : "bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-200 border border-slate-200/60 dark:border-slate-800/60 rounded-tl-none prose-chat"
                        }`}
                      >
                        {isUser ? (
                          <p className="whitespace-pre-wrap">{m.content}</p>
                        ) : (
                          <>
                            <ReactMarkdown
                              remarkPlugins={[remarkGfm]}
                              components={{
                                a: ({ href, children, ...props }) => {
                                  let resolvedHref = href;
                                  if (href && !href.startsWith("http://") && !href.startsWith("https://")) {
                                    if (href.startsWith("uploads/") || href.startsWith("/uploads/")) {
                                      const cleanHref = href.startsWith("/") ? href.slice(1) : href;
                                      resolvedHref = `${API_BASE}/files/${cleanHref}`;
                                    } else if (href.startsWith("files/") || href.startsWith("/files/")) {
                                      const cleanHref = href.startsWith("/") ? href.slice(1) : href;
                                      resolvedHref = `${API_BASE}/${cleanHref}`;
                                    } else {
                                      resolvedHref = `${API_BASE}/files/${href}`;
                                    }
                                  }
                                  return (
                                    <a
                                      href={resolvedHref}
                                      target="_blank"
                                      rel="noopener noreferrer"
                                      {...props}
                                    >
                                      {children}
                                    </a>
                                  );
                                }
                              }}
                            >
                              {m.content}
                            </ReactMarkdown>
                            {m.image_url && (
                              <div className="mt-3 relative group/img rounded-xl overflow-hidden border border-slate-100 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 max-w-md shadow-inner">
                                <img
                                  src={m.image_url}
                                  alt="AI Generated"
                                  className="w-full h-auto object-cover max-h-[350px] transition-transform duration-300 group-hover/img:scale-[1.02]"
                                />
                                <div className="absolute inset-0 bg-black/40 opacity-0 group-hover/img:opacity-100 transition-opacity duration-200 flex items-center justify-center gap-2">
                                  <a
                                    href={m.image_url}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    className="flex items-center gap-1.5 px-3 py-2 bg-slate-100 hover:bg-slate-200 text-slate-800 text-xs font-semibold rounded-lg shadow-lg active:scale-95 transition-all"
                                  >
                                    <Eye className="h-3.5 w-3.5" />
                                    View Image
                                  </a>
                                  <button
                                    onClick={() => downloadImage(m.image_url!, `generated_${Date.now()}.png`)}
                                    className="flex items-center gap-1.5 px-3 py-2 bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold rounded-lg shadow-lg active:scale-95 transition-all"
                                  >
                                    <Download className="h-3.5 w-3.5" />
                                    Download Image
                                  </button>
                                </div>
                              </div>
                            )}
                            {m.pdf_url && (
                              <div className="mt-3 flex items-center justify-between gap-3 p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 max-w-sm hover:border-indigo-500/30 transition-all duration-200 shadow-sm">
                                <div className="flex items-center gap-3 min-w-0">
                                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-rose-500/10 text-rose-500 dark:text-rose-400">
                                    <FileText className="h-5.5 w-5.5" />
                                  </div>
                                  <div className="min-w-0">
                                    <p className="text-xs font-bold text-slate-800 dark:text-slate-200 truncate">
                                      {m.pdf_url.split("/").pop() || "Document.pdf"}
                                    </p>
                                    <p className="text-[10px] text-slate-400 dark:text-slate-500 mt-0.5">
                                      Generated PDF Study Guide
                                    </p>
                                  </div>
                                </div>
                                <div className="flex gap-2">
                                  <a
                                    href={m.pdf_url}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-200 dark:bg-slate-800 hover:bg-slate-300 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 active:scale-95 transition-all"
                                    title="View PDF"
                                  >
                                    <Eye className="h-4 w-4" />
                                  </a>
                                  <button
                                    onClick={() => downloadImage(m.pdf_url!, m.pdf_url!.split("/").pop() || "Document.pdf")}
                                    className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white shadow-md shadow-indigo-600/10 active:scale-95 transition-all"
                                    title="Download PDF"
                                  >
                                    <Download className="h-4 w-4" />
                                  </button>
                                </div>
                              </div>
                            )}
                            {m.audio_url && (
                              <div className="mt-3 flex items-center justify-between gap-3 p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 max-w-sm hover:border-indigo-500/30 transition-all duration-200 shadow-sm">
                                <div className="flex items-center gap-3 min-w-0 flex-1">
                                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-emerald-500/10 text-emerald-500">
                                    <Music className="h-5.5 w-5.5" />
                                  </div>
                                  <div className="flex-1 min-w-0">
                                    <audio
                                      src={getFileUrl(m.audio_url, API_BASE)}
                                      controls
                                      className="w-full h-8 text-[11px] rounded"
                                    />
                                  </div>
                                </div>
                              </div>
                            )}
                          </>
                        )}
                      </div>

                      {/* Display retrieved FAISS sources for assistant responses */}
                      {!isUser && m.sources && m.sources.length > 0 && (
                        <div className="mt-1">
                          <button
                            onClick={() => setExpandedSourcesIdx(expandedSourcesIdx === idx ? null : idx)}
                            className="flex items-center gap-1.5 text-[10px] font-bold text-indigo-500 dark:text-indigo-400 hover:text-indigo-600 dark:hover:text-indigo-300 transition-colors"
                          >
                            <span>Grounding Sources ({m.sources.length})</span>
                            {expandedSourcesIdx === idx ? (
                              <ChevronUp className="h-3 w-3" />
                            ) : (
                              <ChevronDown className="h-3 w-3" />
                            )}
                          </button>

                          {expandedSourcesIdx === idx && (
                            <div className="mt-2 grid grid-cols-1 gap-2.5 animate-in slide-in-from-top-1 fade-in duration-200">
                              {m.sources.map((s, sIdx) => (
                                <div
                                  key={sIdx}
                                  className="flex flex-col gap-1.5 p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/60 dark:bg-slate-900/60"
                                >
                                  {/* Source Metadata header */}
                                  <div className="flex items-center justify-between gap-2">
                                    <div className="flex items-center gap-1.5 text-[10px] font-bold">
                                      {s.modality === "image" ? (
                                        <span className="flex items-center gap-1 text-purple-500">
                                          <ImageIcon className="h-3 w-3" /> Image
                                        </span>
                                      ) : s.modality === "audio" ? (
                                        <span className="flex items-center gap-1 text-emerald-500">
                                          <Music className="h-3 w-3" /> Audio
                                        </span>
                                      ) : s.modality === "video" ? (
                                        <span className="flex items-center gap-1 text-cyan-500">
                                          <Video className="h-3 w-3" /> Video
                                        </span>
                                      ) : (
                                        <span className="flex items-center gap-1 text-amber-500">
                                          <FileText className="h-3 w-3" /> Text
                                        </span>
                                      )}
                                      <span className="opacity-40">|</span>
                                      <a
                                        href={getFileUrl(s.source_ref, API_BASE)}
                                        target="_blank"
                                        rel="noopener noreferrer"
                                        className="text-slate-500 dark:text-slate-400 hover:underline max-w-[140px] truncate"
                                      >
                                        {s.source_ref.split("/").pop()}
                                      </a>
                                    </div>
                                    <span className="rounded bg-indigo-500/10 px-1.5 py-0.5 text-[9px] font-bold text-indigo-500">
                                      Score: {(s.score * 100).toFixed(0)}%
                                    </span>
                                  </div>

                                  {/* Rendering modal references inline (Audio clips can play, images can show) */}
                                  {s.modality === "image" && (
                                    <div className="mt-1 relative group/img max-w-[200px] rounded-lg overflow-hidden border border-slate-100 dark:border-slate-800">
                                      <img
                                        src={getFileUrl(s.source_ref, API_BASE)}
                                        alt="retrieved image"
                                        className="w-full h-auto object-cover"
                                      />
                                      <div className="absolute inset-0 bg-black/45 opacity-0 group-hover/img:opacity-100 transition-opacity duration-200 flex items-center justify-center">
                                        <button
                                          onClick={() => downloadImage(getFileUrl(s.source_ref, API_BASE), s.source_ref.split("/").pop() || "image.png")}
                                          className="p-1.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-md shadow-lg active:scale-95 transition-all"
                                          title="Download image"
                                        >
                                          <Download className="h-3.5 w-3.5" />
                                        </button>
                                      </div>
                                    </div>
                                  )}

                                  {s.modality === "audio" && (
                                    <div className="mt-1">
                                      <audio
                                        src={getFileUrl(s.source_ref, API_BASE)}
                                        controls
                                        className="w-full max-w-[280px] h-8 text-[11px] rounded"
                                      />
                                    </div>
                                  )}

                                  {s.modality === "video" && (
                                    <div className="mt-1 max-w-[280px] rounded-lg overflow-hidden border border-slate-100 dark:border-slate-800">
                                      <video
                                        src={getFileUrl(s.source_ref, API_BASE)}
                                        controls
                                        className="w-full h-auto"
                                      />
                                    </div>
                                  )}

                                  {s.snippet && (
                                    <p className="mt-1 text-[10px] italic leading-relaxed text-slate-500 dark:text-slate-400 bg-slate-50 dark:bg-slate-950 p-2 rounded-lg border border-slate-200/50 dark:border-slate-800/50">
                                      &ldquo;{s.snippet}&rdquo;
                                    </p>
                                  )}
                                </div>
                              ))}
                            </div>
                          )}
                        </div>
                      )}
                    </div>

                    {/* Avatar for user */}
                    {isUser && (
                      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-md shadow-indigo-600/20">
                        <User className="h-4.5 w-4.5" />
                      </div>
                    )}
                  </div>
                );
              })}

              {/* RAG response generation indicator */}
              {isSending && (
                <div className="flex gap-3.5 justify-start">
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-indigo-500/15 text-indigo-500 border border-indigo-500/20">
                    <Bot className="h-4.5 w-4.5 animate-pulse" />
                  </div>
                  <div className="flex flex-col gap-1.5">
                    <div className="rounded-2xl rounded-tl-none bg-white dark:bg-slate-800 px-4 py-3 border border-slate-200/60 dark:border-slate-800/60 shadow-sm">
                      <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-500 dark:text-slate-400">
                        <span className="wave-bar"></span>
                        <span className="wave-bar"></span>
                        <span className="wave-bar"></span>
                        <span>Assistant is processing query...</span>
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Input area */}
        <div className="w-full max-w-3xl mx-auto px-4 pb-4">
          <ChatInput
            conversationId={activeId}
            onSend={handleSendMessage}
            apiBase={API_BASE}
          />
          <p className="text-[10px] text-center text-slate-400 dark:text-slate-500 mt-2 font-medium">
            Multimodal mind searches SigLIP, CLAP, InternVideo2, and text embeddings via FAISS.
          </p>
        </div>
      </main>
    </div>
  );
}
