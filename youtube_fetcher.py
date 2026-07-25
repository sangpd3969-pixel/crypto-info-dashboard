import os

import requests
from youtube_transcript_api import YouTubeTranscriptApi

YOUTUBE_API_URL = "https://www.googleapis.com/youtube/v3/playlistItems"

CHANNELS = [
    ("Benjamin Cowen", "UCRvqjQPSeaWn-uEx-w0XOIg"),
    ("Raoul Pal", "UCVFSzL3VuZKP3cN9IXdLOtw"),
    ("InvestAnswers", "UClgJyzwGs-GyaNxUHcLZrkg"),
    ("Rekt Capital", "UCffNwA5OkxWEmruYFrWJsoQ"),
    ("Coin Bureau", "UCqK_GSMbpiV8spgD3ZGloSw"),
    ("박작가의 크립토연구소", "UCqaXPyhWGtS_Vt20GQQDSbg"),
    ("타임레버리지", "UC8dHEtYqXI2AVDK4UW8qabQ"),
]

_transcript_api = YouTubeTranscriptApi()


class YoutubeFetchError(Exception):
    pass


def _api_key():
    key = os.environ.get("YOUTUBE_API_KEY")
    if not key:
        raise YoutubeFetchError("YOUTUBE_API_KEY가 설정되지 않았습니다.")
    return key


def _uploads_playlist_id(channel_id):
    return "UU" + channel_id[2:]


def _fetch_transcript_text(video_id, max_chars=4000):
    try:
        transcript = _transcript_api.fetch(video_id)
    except Exception:
        return None
    text = " ".join(snippet.text for snippet in transcript)
    return text[:max_chars]


def fetch_latest_videos():
    """Returns the latest upload from each analyst channel, with transcript text
    when available (falls back to just the title/description otherwise)."""
    key = _api_key()
    videos = []
    for name, channel_id in CHANNELS:
        try:
            resp = requests.get(
                YOUTUBE_API_URL,
                params={
                    "part": "snippet",
                    "playlistId": _uploads_playlist_id(channel_id),
                    "maxResults": 1,
                    "key": key,
                },
                timeout=10,
            )
            resp.raise_for_status()
            items = resp.json().get("items", [])
        except requests.RequestException:
            continue

        if not items:
            continue

        snippet = items[0]["snippet"]
        video_id = snippet["resourceId"]["videoId"]
        videos.append({
            "channel": name,
            "video_id": video_id,
            "title": snippet["title"],
            "published": snippet["publishedAt"],
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "description": (snippet.get("description") or "")[:500],
            "transcript": _fetch_transcript_text(video_id),
        })

    return videos
