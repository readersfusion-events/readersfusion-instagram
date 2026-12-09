"""Writes the Instagram copy for an article with Claude (falls back to templates)."""
import re

from pydantic import BaseModel, Field

from . import config
from .feed import Article


class Copy(BaseModel):
    hook: str = Field(description="Punchy on-image headline, max 70 characters, no emojis, no hashtags")
    kicker: str = Field(description="1-3 word label shown above the headline, e.g. BREAKING, EXPLAINED, TECH")
    beats: list[str] = Field(description="3 short reel slides (max 90 characters each) telling the story's key facts in order")
    caption: str = Field(description="Instagram caption: hook line, 2-4 short factual sentences, then a call to action "
                                     "to read the full story via the link in bio. Max 1500 characters. No hashtags here.")
    hashtags: list[str] = Field(description="8-15 relevant hashtags without the # sign, mix of broad and specific")
    alt_text: str = Field(description="Accessibility description of the post image, max 300 characters")


SYSTEM = """You are the social media editor for {brand}, a news website ({site}).
Brand voice: {voice}
You turn one published article into Instagram copy. Rules:
- Use only facts stated in the article. Never add numbers, quotes, names or claims that are not in it.
- Write for people scrolling fast: concrete, specific, curiosity-driven but not misleading.
- The article lives at {site}; Instagram captions cannot hold clickable links, so the call to action
  points readers to the link in bio (and may mention {site})."""


def write_copy(a: Article) -> Copy:
    if config.ANTHROPIC_API_KEY:
        try:
            return _claude_copy(a)
        except Exception as e:  # never let copywriting block publishing
            print(f"  ! Claude copywriting failed ({e}); using template copy")
    return template_copy(a)


def _claude_copy(a: Article) -> Copy:
    import anthropic

    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    resp = client.messages.parse(
        model=config.CLAUDE_MODEL,
        max_tokens=16000,
        output_config={"effort": "low"},
        system=SYSTEM.format(brand=config.BRAND_NAME, site=config.SITE_DISPLAY, voice=config.BRAND_VOICE),
        messages=[{"role": "user", "content":
                   f"Title: {a.title}\nCategory: {a.category or '-'}\nURL: {a.url}\n\nArticle:\n{a.body or a.summary}"}],
        output_format=Copy,
    )
    if resp.stop_reason == "refusal" or resp.parsed_output is None:
        raise RuntimeError(f"no usable output (stop_reason={resp.stop_reason})")
    return resp.parsed_output


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if len(s.strip()) > 25]


def _clip(s: str, n: int) -> str:
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0] + "…"


def template_copy(a: Article) -> Copy:
    sents = _sentences(a.summary or a.body) or [a.title]
    beats = [_clip(s, 90) for s in sents[:3]]
    while len(beats) < 3:
        beats.append("Full story on " + config.SITE_DISPLAY)
    tags = [re.sub(r"[^A-Za-z0-9]", "", t) for t in a.tags][:8]
    tags = [t for t in tags if t] + ["news", "readersfusion", "latestnews", "dailynews"]
    return Copy(
        hook=_clip(a.title, 100),
        kicker=(a.category or "NEWS").upper()[:18],
        beats=beats,
        caption=f"{a.title}\n\n{_clip(' '.join(sents[:3]), 600)}\n\n"
                f"Read the full story: link in bio / {config.SITE_DISPLAY}",
        hashtags=tags,
        alt_text=_clip(f"News graphic: {a.title}", 300),
    )


def full_caption(c: Copy) -> str:
    tags = " ".join("#" + re.sub(r"[^\w]", "", h.lstrip("#")) for h in c.hashtags[:15])
    return f"{c.caption.strip()}\n.\n{tags}"[:2200]
