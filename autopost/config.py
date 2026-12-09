"""All settings come from environment variables (GitHub Actions secrets/vars)."""
import os


def env(name, default=None, required=False):
    val = os.environ.get(name) or default  # unset GitHub variables arrive as "" -> use the default
    if required and not val:
        raise SystemExit(f"Missing required setting: {name}")
    return val


# --- Website ---------------------------------------------------------------
SITE_URL = env("SITE_URL", "https://www.readersfusion.com").rstrip("/")
FEED_URL = env("FEED_URL", SITE_URL + "/feed")          # RSS/Atom feed of new articles
SITE_DISPLAY = env("SITE_DISPLAY", SITE_URL.split("//")[-1].removeprefix("www."))
BRAND_NAME = env("BRAND_NAME", "Readers Fusion")

# --- Brand look --------------------------------------------------------------
BRAND_PRIMARY = env("BRAND_PRIMARY", "#C8102E")   # accent colour (bars, pills)
BRAND_DARK = env("BRAND_DARK", "#0E1116")         # background colour
BRAND_LIGHT = env("BRAND_LIGHT", "#FFFFFF")       # text colour
LOGO_PATH = env("LOGO_PATH", "assets/logo.png")   # optional, transparent PNG
MUSIC_PATH = env("MUSIC_PATH", "assets/music")    # optional: a folder of tracks you own (or one .mp3)
FONT_BOLD = env("FONT_BOLD", "")                  # optional .ttf/.otf path
FONT_REGULAR = env("FONT_REGULAR", "")

# --- Instagram -----------------------------------------------------------------
IG_USER_ID = env("IG_USER_ID")
IG_ACCESS_TOKEN = env("IG_ACCESS_TOKEN")
# graph.facebook.com for a Facebook-Login / System User token (recommended, never expires)
# graph.instagram.com for an "Instagram API with Instagram Login" token (60 days, refreshable)
IG_GRAPH_HOST = env("IG_GRAPH_HOST", "graph.facebook.com")
IG_GRAPH_VERSION = env("IG_GRAPH_VERSION", "v23.0")
# The feed item (reel OR post) is chosen per article; set PUBLISH_FORMATS=feed to skip stories.
PUBLISH_FORMATS = [f.strip() for f in env("PUBLISH_FORMATS", "feed,story").split(",") if f.strip()]

# --- Copywriting (Claude) ------------------------------------------------------
ANTHROPIC_API_KEY = env("ANTHROPIC_API_KEY")       # optional; template copy is used without it
CLAUDE_MODEL = env("CLAUDE_MODEL", "claude-opus-5-5")
BRAND_VOICE = env(
    "BRAND_VOICE",
    "A trustworthy, energetic news brand. Clear, factual, no clickbait or exaggeration, "
    "never invent facts that are not in the article.",
)

# --- Media hosting (Instagram must download media from a public URL) ------------
# github_pages: media is committed to the 'media' branch served by GitHub Pages
# wordpress:    media is uploaded to your WordPress media library
MEDIA_HOST = env("MEDIA_HOST", "github_pages")
MEDIA_BASE_URL = env("MEDIA_BASE_URL", "")        # e.g. https://<user>.github.io/<repo>
MEDIA_DIR = env("MEDIA_DIR", "media-branch")      # local checkout of the media branch
WP_USER = env("WP_USER")
WP_APP_PASSWORD = env("WP_APP_PASSWORD")

# --- Behaviour ---------------------------------------------------------------
STATE_FILE = env("STATE_FILE", os.path.join(MEDIA_DIR, "state", "posted.json"))
MAX_PER_RUN = int(env("MAX_PER_RUN", "3"))         # IG allows ~100 API posts / 24h; 2 per article
BACKFILL = int(env("BACKFILL", "0"))               # on first run, publish this many existing articles
DRY_RUN = env("DRY_RUN", "0") == "1"               # build creatives only, publish nothing
OUT_DIR = env("OUT_DIR", "out")
