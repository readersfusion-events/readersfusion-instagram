"""Editorial brain: decides reel vs post for an article and writes all copy (Claude, with template fallback)."""
import re
from typing import Literal

from pydantic import BaseModel, Field

from . import config
from .feed import Article


class Slide(BaseModel):
    label: str = Field(description="1-3 word ALL-CAPS label for the fact, e.g. AGE, BORN, HUSBAND, AIRS, THE TWIST")
    text: str = Field(description="One specific, interesting fact from the article in 60-120 characters. "
                                  "Concrete details (names, dates, numbers) beat vague statements. "
                                  "Must not repeat the headline.")
    image: int = Field(description="Index of the article photo that best matches this fact (from the numbered photo list)")


class Plan(BaseModel):
    format: Literal["reel", "post"] = Field(description="Feed format for this article")
    format_reason: str = Field(description="One short sentence explaining the choice")
    kicker: str = Field(description="1-2 word ALL-CAPS label above the headline, e.g. CASTING NEWS, PROFILE, RIP, CONFIRMED")
    hook: str = Field(description="On-image headline, max 70 characters. A specific, curiosity-driven angle; "
                                  "not a copy of the article title.")
    hook_image: int = Field(description="Index of the photo for the cover / hook")
    slides: list[Slide] = Field(description="For a reel: 4-6 slides in story order, each a different fact. "
                                            "For a post: 1 slide with the single most important fact.")
    story_teaser: str = Field(description="Short teaser line for the 24h story, max 60 characters, e.g. a question "
                                          "the article answers")
    caption: str = Field(description="Instagram caption: strong first line, 2-4 short factual sentences, then a call "
                                     "to action to read the full story via the link in bio. Max 1200 characters. "
                                     "No hashtags in this field.")
    hashtags: list[str] = Field(description="8-15 relevant hashtags without #, mixing specific names/shows and broad tags")
    alt_text: str = Field(description="Accessibility description of the cover image, max 300 characters")


SYSTEM = """You are the social media editor of {brand} ({site}), an entertainment and TV news site.
Brand voice: {voice}

For each published article you plan ONE Instagram feed item plus a story.

Choose the format from the nature of the article:
- "reel" when the article has several distinct, visual facts worth stepping through: celebrity profiles,
  timelines and careers, cast/casting news with several people, "what we know" explainers, episode guides,
  lists, returns and reunions. Reels need at least 4 strong facts.
- "post" when the article is essentially one piece of news: a single announcement, a date, a quote, a
  renewal or cancellation, and ALWAYS for deaths, tragedies and other sensitive news (a calm, respectful
  single image, kicker such as "RIP" or "IN MEMORIAM", no hype).
- Recent feed formats are given. The account should mix reels and posts: if an article could reasonably go
  either way and the last formats are mostly one type, pick the other.

Writing rules:
- Use ONLY facts stated in the article. Never invent numbers, quotes, names or claims.
- Pick what makes a reader stop scrolling: surprising details, firsts, records, dates, who is involved,
  what happens next. Skip generic filler and anything already said in the hook.
- If the article hides spoilers behind a warning, keep them out of the hook and say "spoiler" before them.
- Assign each slide the photo whose description best matches it; vary photos across slides when possible.
- Instagram captions cannot contain clickable links, so the call to action points to the link in bio."""


def plan_article(a: Article, recent_formats: list[str]) -> Plan:
    if config.ANTHROPIC_API_KEY:
        try:
            return _clean(_claude_plan(a, recent_formats), a)
        except Exception as e:  # copywriting must never block publishing
            print(f"  ! Claude planning failed ({str(e)[:200]}); using template plan")
    return _clean(template_plan(a, recent_formats), a)


def _photo_list(a: Article) -> str:
    return "\n".join(f"[{i}] {alt or '(no description)'}" for i, (_, alt) in enumerate(a.images)) or "[0] (article photo)"


def _claude_plan(a: Article, recent_formats: list[str]) -> Plan:
    import anthropic

    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    resp = client.messages.parse(
        model=config.CLAUDE_MODEL,
        max_tokens=16000,
        output_config={"effort": "medium"},
        system=SYSTEM.format(brand=config.BRAND_NAME, site=config.SITE_DISPLAY, voice=config.BRAND_VOICE),
        messages=[{"role": "user", "content":
                   f"Recent feed formats (newest last): {', '.join(recent_formats[-6:]) or 'none yet'}\n\n"
                   f"Title: {a.title}\nCategory: {a.category or '-'}\nURL: {a.url}\n\n"
                   f"Photos in the article:\n{_photo_list(a)}\n\nArticle text:\n{a.body or a.summary}"}],
        output_format=Plan,
    )
    if resp.stop_reason == "refusal" or resp.parsed_output is None:
        raise RuntimeError(f"no usable output (stop_reason={resp.stop_reason})")
    return resp.parsed_output


def _clean(p: Plan, a: Article) -> Plan:
    n = max(1, len(a.images))
    p.hook_image = min(max(p.hook_image, 0), n - 1)
    for s in p.slides:
        s.image = min(max(s.image, 0), n - 1)
    p.slides = p.slides[:6] if p.format == "reel" else p.slides[:1]
    if p.format == "reel" and len(p.slides) < 3:
        p.format = "post"
        p.slides = p.slides[:1]
    return p


# ---------------------------------------------------------------- fallback without Claude
SENSITIVE = re.compile(r"\b(dies|died|dead|death|passed away|obituary|killed|tragedy|funeral|in memoriam)\b", re.I)


def _sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9“\"])", text) if 50 <= len(s.strip()) <= 220]


def _clip(s, n):
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0] + "…"


def _overlap(a, b):
    wa, wb = set(re.findall(r"\w{4,}", a.lower())), set(re.findall(r"\w{4,}", b.lower()))
    return len(wa & wb) / max(1, len(wa))


JUNK = re.compile(r"\b(sign up|newsletter|unsubscribe|image credits?|sources?\s*:|see our|click|rights holder|"
                  r"via wikimedia|cc by|contact us|spoiler alert|as reported by)", re.I)


def _best_image(a: Article, text: str, used: set) -> int:
    """Photo whose caption shares a name with the fact; else the next unused photo of the main subject."""
    if not a.images:
        return 0
    scored = [(_overlap(alt, text) if alt else 0, i) for i, (_, alt) in enumerate(a.images)]
    best, i = max(scored)
    if best > 0.3:
        return i
    subject = [i for i, (_, alt) in enumerate(a.images) if alt and _overlap(alt, a.title) > 0.3] or list(range(len(a.images)))
    for i in subject:
        if i not in used:
            return i
    return subject[len(used) % len(subject)]


def template_plan(a: Article, recent_formats: list[str]) -> Plan:
    prose = a.paragraphs or [a.body or a.summary]
    sents = [s for para in prose for s in _sentences(para)
             if _overlap(s, a.title) < 0.6 and not JUNK.search(s)]
    # prefer sentences with concrete details (numbers, dates, proper names), keep article order
    score = lambda s: bool(re.search(r"\d", s)) + len(re.findall(r"\b[A-Z][a-z]+", s)) / 6
    top = sorted(range(len(sents)), key=lambda i: -score(sents[i]))[:5]
    facts = [sents[i] for i in sorted(top)]
    sensitive = bool(SENSITIVE.search(a.title))
    rich = len(facts) >= 4 and len(a.images) >= 3 and len(a.body) >= 3500
    streak = len(recent_formats) >= 2 and recent_formats[-2:] == ["reel", "reel"]
    fmt = "reel" if rich and not sensitive and not (streak and len(a.images) < 5) else "post"
    used, slides = set(), []
    for f in facts if fmt == "reel" else facts[:1]:
        i = _best_image(a, f, used)
        used.add(i)
        slides.append(Slide(label="", text=_clip(f, 120), image=i))
    if not slides:
        slides = [Slide(label="", text=_clip(a.summary or a.title, 120), image=0)]
    tags = [re.sub(r"[^A-Za-z0-9]", "", t) for t in a.tags][:8]
    first = prose[0] if prose else a.summary
    return Plan(
        format=fmt, format_reason="template rules (Claude unavailable)",
        kicker="IN MEMORIAM" if sensitive else (a.category or "NEWS").upper()[:18],
        hook=_clip(a.title, 90), hook_image=0, slides=slides, story_teaser="New on " + config.SITE_DISPLAY,
        caption=f"{a.title}\n\n{_clip(first, 600)}\n\nRead the full story: link in bio / {config.SITE_DISPLAY}",
        hashtags=[t for t in tags if t] + ["news", "readersfusion", "entertainmentnews", "tvnews"],
        alt_text=_clip(a.images[0][1] if a.images and a.images[0][1] else f"Photo for: {a.title}", 300),
    )


def full_caption(p: Plan) -> str:
    tags = " ".join("#" + re.sub(r"[^\w]", "", h.lstrip("#")) for h in p.hashtags[:15])
    return f"{p.caption.strip()}\n.\n{tags}"[:2200]
