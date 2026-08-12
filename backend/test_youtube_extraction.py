import asyncio
import sys
import os

# Adjust path to import backend modules
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from services.link_service import extract_youtube_id, extract_link_content

async def run_tests():
    print("Running YouTube Extraction Unit Tests...\n")

    # Test 1: URL Parsing
    print("--- Test 1: URL Parsing ---")
    urls = {
        "https://www.youtube.com/watch?v=oYxTTirKY8M": "oYxTTirKY8M",
        "https://youtu.be/oYxTTirKY8M": "oYxTTirKY8M",
        "https://youtu.be/oYxTTirKY8M?si=pKx6-jBJpKb_bJLU": "oYxTTirKY8M",
        "https://www.youtube.com/shorts/oYxTTirKY8M": "oYxTTirKY8M",
        "https://www.youtube.com/embed/oYxTTirKY8M": "oYxTTirKY8M",
        "https://google.com": None
    }
    for url, expected in urls.items():
        parsed = extract_youtube_id(url)
        print(f"URL: {url} => Parsed ID: {parsed}")
        assert parsed == expected, f"Expected {expected}, got {parsed}"
    print("Test 1 Passed!\n")

    # Test 2: Extraction on Valid Video
    print("--- Test 2: Valid Video Content Extraction ---")
    target_url = "https://youtu.be/oYxTTirKY8M?si=pKx6-jBJpKb_bJLU"
    data = await extract_link_content(target_url)
    print(f"Extracted Title: {data.get('title')}")
    print(f"Extracted Snippet: {data.get('snippet')[:100]}...")
    print(f"Content Length: {len(data.get('content', ''))}")
    
    assert "System Design Explained" in data["title"], "Title mismatch!"
    assert "Description:" in data["content"], "Missing Description in content!"
    assert "Transcript:" in data["content"], "Missing Transcript in content!"
    assert len(data["content"]) > 1000, "Content too short!"
    print("Test 2 Passed!\n")

    # Test 3: Graceful Fallback for Invalid Video ID
    print("--- Test 3: Fallback for Invalid Video ID ---")
    invalid_url = "https://www.youtube.com/watch?v=invalid_id_xyz123"
    data_fallback = await extract_link_content(invalid_url)
    print(f"Fallback Title: {data_fallback.get('title')}")
    print(f"Fallback Snippet: {data_fallback.get('snippet')[:100]}...")
    print(f"Fallback Content Preview:\n{data_fallback.get('content')[:200]}")
    
    assert data_fallback["title"] is not None, "Fallback title is None!"
    assert "Transcript not available." in data_fallback["content"], "Should note transcript is not available!"
    print("Test 3 Passed!\n")

    print("All YouTube Extraction Tests Passed Successfully!")

if __name__ == "__main__":
    asyncio.run(run_tests())
