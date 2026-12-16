import os

from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
GEMINI_FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash")
CACHE_PATH = os.getenv("CACHE_PATH", ".cache/vfix.sqlite3")
CACHE_HOURS = float(os.getenv("CACHE_HOURS", "168"))
RATE_PER_MINUTE = int(os.getenv("RATE_PER_MINUTE", "5"))
RATE_PER_DAY = int(os.getenv("RATE_PER_DAY", "30"))
RATE_GLOBAL_PER_DAY = int(os.getenv("RATE_GLOBAL_PER_DAY", "300"))
TRUSTED_PROXY_HOPS = int(os.getenv("TRUSTED_PROXY_HOPS", "0"))
CLIENT_IP_HEADER = os.getenv("CLIENT_IP_HEADER", "")
