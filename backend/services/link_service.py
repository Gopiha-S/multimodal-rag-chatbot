"""
Link extraction for the "paste a link in the message bar" feature.
Fetches the page, strips boilerplate (nav/scripts/ads), and returns a
title + readable text snippet. Frontend shows this as an inline preview
card before the message is sent (see frontend/components/ChatInput.tsx).
"""
import re
import httpx
from bs4 import BeautifulSoup

from youtube_transcript_api import YouTubeTranscriptApi

URL_PATTERN = re.compile(r"https?://[^\s]+")


def find_urls(text: str) -> list[str]:
    return URL_PATTERN.findall(text)


def extract_youtube_id(url: str) -> str | None:
    patterns = [
        r"youtube\.com/watch\?v=([^&\s?#]+)",
        r"youtu\.be/([^&\s?#]+)",
        r"youtube\.com/shorts/([^&\s?#]+)",
        r"youtube\.com/embed/([^&\s?#]+)",
        r"youtube\.com/v/([^&\s?#]+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


async def extract_youtube_content(url: str, video_id: str, max_chars: int = 8000) -> dict:
    title = f"YouTube Video {video_id}"
    description = ""
    transcript_text = ""

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        ),
        "Accept": (
            "text/html,application/xhtml+xml,application/xml;q=0.9,"
            "image/avif,image/webp,*/*;q=0.8"
        ),
        "Accept-Language": "en-US,en;q=0.9",
        "Connection": "keep-alive",
    }

    # 1. Try to scrape the YouTube webpage for title and description
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=15) as client:
            resp = await client.get(url, headers=headers)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            if soup.title and soup.title.string:
                title = soup.title.string.strip()
                if title.endswith(" - YouTube"):
                    title = title[:-10]
            
            meta_desc = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", attrs={"property": "og:description"})
            if meta_desc:
                description = meta_desc.get("content", "").strip()
    except Exception:
        pass

    # 2. Try to fetch the transcript via youtube-transcript-api
    try:
        api = YouTubeTranscriptApi()
        transcript_list = api.list(video_id)
        # Prioritize English, then fall back to the first available transcript
        try:
            transcript = transcript_list.find_transcript(["en"])
        except Exception:
            transcript = next(iter(transcript_list))
        
        data = transcript.fetch()
        transcript_text = " ".join([snippet.text for snippet in data])
    except Exception:
        transcript_text = "Transcript not available."

    # Assemble structured text content
    content_parts = []
    content_parts.append(f"Title: {title}")
    if description:
        content_parts.append(f"Description: {description}")
    if transcript_text:
        content_parts.append(f"Transcript:\n{transcript_text}")
    
    content = "\n\n".join(content_parts)

    return {
        "url": url,
        "title": title,
        "content": content[:max_chars],
        "snippet": description[:300] if description else (transcript_text[:300] if transcript_text else title),
    }


async def extract_link_content(url: str, max_chars: int = 8000) -> dict:
    video_id = extract_youtube_id(url)
    if video_id:
        return await extract_youtube_content(url, video_id, max_chars)

    # A realistic, full header set — many sites (Wikipedia included) block
    # requests missing Accept/Accept-Language/etc even with a normal
    # User-Agent, since that combination looks bot-like.
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        ),
        "Accept": (
            "text/html,application/xhtml+xml,application/xml;q=0.9,"
            "image/avif,image/webp,*/*;q=0.8"
        ),
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Referer": "https://www.google.com/",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
    }

    async with httpx.AsyncClient(follow_redirects=True, timeout=15) as client:
        resp = await client.get(url, headers=headers)
    resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")
    title = soup.title.string.strip() if soup.title and soup.title.string else url

    for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
        tag.decompose()

    # Prefer <article> or <main> if present — usually the real content
    main = soup.find("article") or soup.find("main") or soup.body
    text = " ".join((main or soup).get_text(separator=" ").split())

    return {
        "url": url,
        "title": title,
        "content": text[:max_chars],
        "snippet": text[:300],
    }