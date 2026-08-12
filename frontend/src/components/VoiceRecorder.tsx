import { useState, useRef, useEffect } from "react";
import { Mic, Square, Trash, Loader2 } from "lucide-react";

interface VoiceRecorderProps {
  conversationId: string;
  onTranscriptReady: (transcript: string, attachment: { id: string; filename: string; modality: string }) => void;
  apiBase: string;
}

export default function VoiceRecorder({ conversationId, onTranscriptReady, apiBase }: VoiceRecorderProps) {
  const [isRecording, setIsRecording] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<NodeJS.Timeout | null>(null);

  useEffect(() => {
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, []);

  const startTimer = () => {
    setRecordingSeconds(0);
    timerRef.current = setInterval(() => {
      setRecordingSeconds((prev) => prev + 1);
    }, 1000);
  };

  const stopTimer = () => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
  };

  const formatTime = (totalSeconds: number) => {
    const mins = Math.floor(totalSeconds / 60);
    const secs = totalSeconds % 60;
    return `${mins}:${secs < 10 ? "0" : ""}${secs}`;
  };

  async function startRecording() {
    try {
      audioChunksRef.current = [];
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      
      // Select supported mimetype
      let mimeType = "audio/webm";
      if (!MediaRecorder.isTypeSupported(mimeType)) {
        mimeType = "audio/ogg";
      }
      if (!MediaRecorder.isTypeSupported(mimeType)) {
        mimeType = ""; // use default browser encoding
      }

      const mediaRecorder = mimeType 
        ? new MediaRecorder(stream, { mimeType })
        : new MediaRecorder(stream);
        
      mediaRecorderRef.current = mediaRecorder;

      mediaRecorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      mediaRecorder.onstop = async () => {
        const audioBlob = new Blob(audioChunksRef.current, { type: mediaRecorder.mimeType || "audio/webm" });
        stream.getTracks().forEach((track) => track.stop()); // close microphone stream
        await uploadAudio(audioBlob);
      };

      mediaRecorder.start();
      setIsRecording(true);
      startTimer();
    } catch (err) {
      console.error("Failed to access microphone", err);
      alert("Please allow microphone access to record voice messages.");
    }
  }

  function stopRecording() {
    if (mediaRecorderRef.current && isRecording) {
      mediaRecorderRef.current.stop();
      setIsRecording(false);
      stopTimer();
    }
  }

  function cancelRecording() {
    if (mediaRecorderRef.current && isRecording) {
      // Discard callbacks
      mediaRecorderRef.current.onstop = () => {
        const stream = mediaRecorderRef.current?.stream;
        stream?.getTracks().forEach((track) => track.stop());
      };
      mediaRecorderRef.current.stop();
      setIsRecording(false);
      stopTimer();
      setRecordingSeconds(0);
    }
  }

  async function uploadAudio(blob: Blob) {
    setIsUploading(true);
    try {
      const file = new File([blob], `voice_clip_${Date.now()}.webm`, {
        type: blob.type,
      });

      const formData = new FormData();
      formData.append("conversation_id", conversationId);
      formData.append("file", file);

      const res = await fetch(`${apiBase}/voice/upload`, {
        method: "POST",
        body: formData,
      });

      if (!res.ok) throw new Error("Voice recording transcription failed");
      const data = await res.json();

      onTranscriptReady(data.transcript, {
        id: data.attachment_id,
        filename: data.filename || `Voice Note (${formatTime(recordingSeconds)})`,
        modality: "audio",
      });
    } catch (err) {
      console.error(err);
      alert("Error transcribing voice message. Please try again.");
    } finally {
      setIsUploading(false);
      setRecordingSeconds(0);
    }
  }

  return (
    <div className="flex items-center gap-2">
      {isRecording ? (
        <div className="flex items-center gap-3 rounded-full bg-red-500/10 px-4 py-1.5 border border-red-500/20 text-red-500">
          <div className="flex items-center gap-1.5">
            <span className="wave-bar"></span>
            <span className="wave-bar"></span>
            <span className="wave-bar"></span>
            <span className="wave-bar"></span>
            <span className="wave-bar"></span>
          </div>
          <span className="text-xs font-semibold tabular-nums">
            {formatTime(recordingSeconds)}
          </span>
          <div className="h-4 w-[1px] bg-red-500/30" />
          <button
            type="button"
            onClick={cancelRecording}
            className="rounded-full p-1 hover:bg-red-500/20 text-red-600 transition-colors"
            title="Cancel recording"
          >
            <Trash className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={stopRecording}
            className="rounded-full bg-red-500 p-1.5 text-white hover:bg-red-600 transition-all duration-200"
            title="Stop and transcribe"
          >
            <Square className="h-3.5 w-3.5 fill-white" />
          </button>
        </div>
      ) : isUploading ? (
        <div className="flex items-center gap-2 rounded-full bg-indigo-500/10 dark:bg-indigo-400/10 px-4 py-1.5 border border-indigo-500/20 text-indigo-500 dark:text-indigo-400 text-xs font-medium">
          <Loader2 className="h-3.5 w-3.5 animate-spin" />
          <span>Transcribing voice...</span>
        </div>
      ) : (
        <button
          type="button"
          onClick={startRecording}
          disabled={isUploading}
          className="rounded-full p-2.5 text-slate-500 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 hover:text-indigo-500 dark:hover:text-indigo-400 transition-all duration-200"
          title="Record voice message"
        >
          <Mic className="h-5 w-5" />
        </button>
      )}
    </div>
  );
}
