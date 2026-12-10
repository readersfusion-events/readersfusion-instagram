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
    style: Literal["photo", "list"] = Field(default="photo", description="Post look: 'photo' = big photo + headline; "
                                            "'list' = save-worthy poster with one row per slide (schedules, rankings)")
    image_crop: list[float] | None = Field(default=None, description="Optional [left, top, right, bottom] fractions "
                                           "to crop the cover photo (e.g. to cut text baked into a site graphic)")
    footer: str | None = Field(default=None, description="Optional footer call to action on the post, e.g. COMMENT YOUR PICK")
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
    """Optional Claude upgrade first; otherwise the free planner built on the article's own
    Quick Answers and FAQ; plain sentence extraction as the last resort."""
    if config.ANTHROPIC_API_KEY:
        try:
            return _clean(_claude_plan(a, recent_formats), a)
        except Exception as e:  # copywriting must never block publishing
            print(f"  ! Claude planning failed ({str(e)[:200]}); using the free planner")
    if len(a.quick) >= 3:
        return _clean(structured_plan(a, recent_formats), a)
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


def _best_image(a: Article, text: str, used: set, others: list[str] | None = None) -> int:
    """Photo whose caption shares a name with the fact; else the next unused photo of the main subject."""
    if not a.images:
        return 0
    scored = [(_overlap(alt, text) if alt else 0, i) for i, (_, alt) in enumerate(a.images)]
    best, i = max(scored)
    if best > 0.3:
        return i
    # Photo captions often name the show/role ("Narrator, Rudolph"): match words that are distinctive
    # to this slide, i.e. not shared with the other facts in the article.
    words = lambda t: set(re.findall(r"[a-z]{4,}", t.lower()))
    facts = [words(t) for t in (others or [text])]
    df = lambda w: sum(w in f for f in facts) or 1
    mine = words(text)
    cap = [(sum(1 / df(w) for w in words(a.captions.get(u, "")) & mine), -k) for k, (u, _) in enumerate(a.images)]
    cbest, k = max(cap)
    if cbest >= 1 and sum(c == cbest for c, _ in cap) == 1:
        return -k
    subject = [i for i, (_, alt) in enumerate(a.images) if alt and _overlap(alt, a.title) > 0.3] or list(range(len(a.images)))
    for i in subject + list(range(len(a.images))):  # main-subject photos first, then any unused photo
        if i not in used:
            return i
    return subject[len(used) % len(subject)]


def template_plan(a: Article, recent_formats: list[str]) -> Plan:
    prose = a.paragraphs or [a.body or a.summary]
    sents = [s for para in prose for s in _sentences(para)
             if _overlap(s, a.title) < 0.6 and not JUNK.search(s)]
    short = [s for s in sents if len(s) <= 125]  # whole sentences read better than "…" cut-offs
    if len(short) >= 4:
        sents = short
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
        slides.append(Slide(label="", text=_clip(f, 125), image=i))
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


# ---------------------------------------------------------------- free planner (no AI)
# Words in the title that say what kind of story it is.
REEL_WORDS = re.compile(r"\b(what we know|age|photos|timeline|career|guide|explained|everything|cast|spoilers|"
                        r"dates|schedule|who is|returns?|reunion|back|is coming|how to watch|premiere|special|"
                        r"movies|tv shows|ranked|list)\b", re.I)
POST_WORDS = re.compile(r"\b(dies|died|death|leaving|exits?|renewed|cancell?ed|will sing|to host|announces?|"
                        r"confirms?|orders|joins|cast as|casts)\b", re.I)


def _nature(a: Article) -> tuple[int, str]:
    """>0 leans reel, <0 leans post, 0 is a toss-up (decided by the feed mix)."""
    r, p = len(REEL_WORDS.findall(a.title)), len(POST_WORDS.findall(a.title))
    score = min(r, 2) - min(p, 2)  # e.g. "Age, Movies, Photos" = strong reel signal
    if len(a.quick) >= 6:
        score += 1
    if len({u for u, _ in a.images}) < 2:
        score -= 2
    why = []
    if r:
        why.append("multi-part story (" + ", ".join(sorted({w.lower() for w in REEL_WORDS.findall(a.title)})[:3]) + ")")
    if p:
        why.append("single announcement (" + ", ".join(sorted({w.lower() for w in POST_WORDS.findall(a.title)})[:3]) + ")")
    return score, "; ".join(why) or "neutral story type"


def _cover_image(a: Article) -> int:
    """The photo whose caption best matches the headline's subject (first photo on ties)."""
    if not a.images:
        return 0
    subject = re.split(r"[:,]| is | will | returns| dies", a.title)[0]
    scores = [(_overlap(subject, alt) if alt else 0, -i) for i, (_, alt) in enumerate(a.images)]
    best = max(scores)
    return -best[1] if best[0] > 0 else 0


def _label(text: str) -> str:
    t = re.sub(r"\s+", " ", re.sub(r"\s*\([^)]*\)", "", text)).strip().upper()
    return t if len(t) <= 34 else t[:34].rsplit(" ", 1)[0]


def structured_plan(a: Article, recent_formats: list[str]) -> Plan:
    sensitive = bool(SENSITIVE.search(a.title))
    score, why = _nature(a)
    last2 = recent_formats[-2:]
    if sensitive:
        fmt, reason = "post", "sensitive news gets a calm single post"
    elif score == 1 and last2 == ["reel", "reel"]:
        fmt, reason = "post", f"leans reel ({why}) but the last two were reels"
    elif score > 0:
        fmt, reason = "reel", why
    elif score < 0:
        fmt, reason = "post", why
    else:  # toss-up: alternate with the feed
        fmt = "post" if recent_formats[-1:] == ["reel"] else "reel"
        reason = f"{why}; picked to keep the feed mixed"

    facts = [(lab, txt) for lab, txt in a.quick if _overlap(txt, a.title) < 0.85][:6]
    if fmt == "reel" and len(facts) < 4:  # top up with FAQ answers
        for q, ans in a.faq:
            if len(facts) >= 5:
                break
            if all(_overlap(ans, t) < 0.6 for _, t in facts):
                facts.append((q.rstrip("?").split()[0] + "?", _clip(ans, 120)))
    used, slides = set(), []
    for lab, txt in facts:
        i = _best_image(a, f"{lab} {txt}", used, [f"{l} {t}" for l, t in facts])
        used.add(i)
        slides.append(Slide(label=_label(lab), text=_clip(txt, 130), image=i))
    if fmt == "post":  # one key line: the most informative bullet (dates/numbers first), label kept
        pool = [(l, t) for l, t in a.quick if _overlap(t, a.title) < 0.85] or a.quick
        lab, txt = next(((l, t) for l, t in pool if re.search(r"\d", t)), pool[0]) if pool else ("", a.summary)
        slides = [Slide(label="", text=_clip(f"{lab}: {txt}" if lab else txt, 130),
                        image=_best_image(a, f"{lab} {txt}", set()))]

    q = next((q for q, _ in a.faq if len(q) <= 58), "")
    kicker = "IN MEMORIAM" if sensitive else (a.category or "NEWS").upper()[:18]
    bullets = "\n".join(f"• {lab}: {txt}" for lab, txt in a.quick[:6])
    faq_line = f"\n\n{a.faq[0][0]} {a.faq[0][1]}" if a.faq and fmt == "reel" else ""
    tags = [re.sub(r"[^A-Za-z0-9]", "", t) for t in a.tags][:6]
    names = [re.sub(r"[^A-Za-z0-9]", "", alt) for _, alt in a.images if alt and len(alt.split()) <= 3][:5]
    return Plan(
        format=fmt, format_reason=reason, kicker=kicker, hook=_clip(a.title, 90), hook_image=_cover_image(a),
        slides=slides, story_teaser=q or ("Read the full story" if sensitive else "New on " + config.SITE_DISPLAY),
        caption=f"{a.title}\n\n{bullets}{faq_line}\n\nFull story: link in bio / {config.SITE_DISPLAY}",
        hashtags=list(dict.fromkeys([t for t in tags + names if t] + ["readersfusion", "entertainmentnews", "tvnews"]))[:15],
        alt_text=_clip(a.images[0][1] if a.images and a.images[0][1] else f"Photo for: {a.title}", 300),
    )


def full_caption(p: Plan) -> str:
    tags = " ".join("#" + re.sub(r"[^\w]", "", h.lstrip("#")) for h in p.hashtags[:15])
    return f"{p.caption.strip()}\n.\n{tags}"[:2200]
