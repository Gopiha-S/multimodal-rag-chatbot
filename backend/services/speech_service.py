"""
Voice transcription via the Sarvam AI Speech-to-Text API using model saaras:v3.
"""
import httpx
import os
import subprocess
import tempfile
from config import settings


def transcribe_audio(audio_path: str) -> str:
    url = "https://api.sarvam.ai/speech-to-text"
    headers = {
        "api-subscription-key": settings.sarvam_api_key
    }

    # Extract file extension/name cleanly
    filename = audio_path.replace("\\", "/").split("/")[-1]

    transcript = ""
    sarvam_failed = False
    try:
        with open(audio_path, "rb") as f:
            files = {
                "file": (filename, f, "audio/wav")
            }
            data = {
                "model": "saaras:v3",
                "mode": "transcribe"
            }

            with httpx.Client() as client:
                resp = client.post(url, headers=headers, files=files, data=data, timeout=30.0)

        if resp.status_code == 200:
            transcript = resp.json().get("transcript", "").strip()
        else:
            print(f"[transcribe_audio] Sarvam STT failed ({resp.status_code}): {resp.text}")
            sarvam_failed = True
    except Exception as e:
        print(f"[transcribe_audio] Sarvam STT exception: {e}")
        sarvam_failed = True

    # If Sarvam failed or returned an empty transcript, try OpenAI Whisper as a fallback
    if sarvam_failed or not transcript:
        print("[transcribe_audio] Attempting OpenAI Whisper fallback...")
        try:
            from openai import OpenAI
            openai_client = OpenAI(api_key=settings.openai_api_key)
            with open(audio_path, "rb") as f:
                resp = openai_client.audio.transcriptions.create(
                    model=settings.openai_whisper_model,
                    file=f
                )
            whisper_text = resp.text.strip()
            if whisper_text:
                print(f"[transcribe_audio] Whisper fallback successful: {whisper_text}")
                return whisper_text
        except Exception as e:
            print(f"[transcribe_audio] OpenAI Whisper fallback failed: {e}")

    # If both Sarvam and OpenAI Whisper failed/are empty, try Gemini Speech-to-Text fallback
    if sarvam_failed or not transcript:
        print("[transcribe_audio] Attempting Gemini STT fallback...")
        try:
            from google.genai import types
            from services.gemini_client import generate_content_with_retry
            
            with open(audio_path, "rb") as f:
                audio_bytes = f.read()
                
            parts = [
                types.Part.from_text(
                    text="Please transcribe the spoken content of this audio file word-for-word. "
                         "If there is no speech, just return an empty string. Do not add any introduction or explanations."
                ),
                types.Part.from_bytes(data=audio_bytes, mime_type="audio/wav")
            ]
            
            resp = generate_content_with_retry(
                model=settings.gemini_chat_model,
                contents=parts,
            )
            gemini_text = (resp.text or "").strip()
            if gemini_text:
                print(f"[transcribe_audio] Gemini STT fallback successful: {gemini_text}")
                return gemini_text
        except Exception as e:
            print(f"[transcribe_audio] Gemini STT fallback failed: {e}")

    if sarvam_failed and not transcript:
        raise Exception("Transcription failed: Sarvam STT, OpenAI Whisper, and Gemini STT fallbacks all failed.")

    return transcript




def transcribe_video(video_path: str) -> str:
    """Extract audio from a video and transcribe it to text."""
    fd, wav_path = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    try:
        result = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(video_path),
                "-vn",
                "-acodec",
                "pcm_s16le",
                "-ar",
                "16000",
                "-ac",
                "1",
                str(wav_path),
            ],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            # Surface FFmpeg's real error instead of a generic CalledProcessError -
            # e.g. "no audio stream", codec issues, or path/permission problems.
            raise RuntimeError(
                f"ffmpeg failed (exit {result.returncode}) for {video_path}:\n{result.stderr[-2000:]}"
            )

        if not os.path.exists(wav_path) or os.path.getsize(wav_path) == 0:
            raise RuntimeError(
                f"ffmpeg produced no audio output for {video_path} - "
                "the video likely has no audio track."
            )

        return transcribe_audio(wav_path)
    finally:
        try:
            os.remove(wav_path)
        except OSError:
            pass