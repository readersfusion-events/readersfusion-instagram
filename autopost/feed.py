"""Read new articles from the site's RSS/Atom feed."""
import html
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

import requests
import urllib3.util.connection

# GitHub's runners have no IPv6 route; resolve websites over IPv4 only.
urllib3.util.connection.HAS_IPV6 = False

UA = {"User-Agent": "Mozilla/5.0 (compatible; ReadersFusion-Autopost/1.0; +https://www.readersfusion.com)",
      "Accept": "text/html,application/xhtml+xml,application/xml,application/json;q=0.9,*/*;q=0.8"}


class SiteBlocked(RuntimeError):
    """The website's CDN/firewall refused the request (e.g. Hostinger bot protection)."""


def site_get(url, waits=(15, 45, 90), **kw):
    """GET from the website, retrying when the CDN blocks or fails. Each retry opens a fresh
    connection, which often lands on a different edge server."""
    import time
    kw.setdefault("headers", UA)
    kw.setdefault("timeout", 30)
    last = None
    for i, wait in enumerate((0,) + tuple(waits)):
        if wait:
            print(f"  website answered {last}; retrying in {wait}s ({i}/{len(waits)})")
            time.sleep(wait)
        try:
            r = requests.get(url, **kw)
        except requests.RequestException as e:
            last = type(e).__name__
            continue
        if r.status_code in (403, 429) or r.status_code >= 500:
            last = f"HTTP {r.status_code}"
            continue
        r.raise_for_status()
        return r
    raise SiteBlocked(f"{url} kept failing ({last}) after {len(waits) + 1} tries")
NS = {
    "content": "http://purl.org/rss/1.0/modules/content/",
    "media": "http://search.yahoo.com/mrss/",
    "atom": "http://www.w3.org/2005/Atom",
    "dc": "http://purl.org/dc/elements/1.1/",
}


@dataclass
class Article:
    id: str
    url: str
    title: str
    summary: str
    body: str
    image_url: str | None = None
    category: str | None = None
    tags: list[str] = field(default_factory=list)
    images: list[tuple[str, str]] = field(default_factory=list)  # (url, alt text) found in the article
    captions: dict = field(default_factory=dict)  # url -> visible caption under the photo (e.g. "Narrator, Rudolph")
    paragraphs: list[str] = field(default_factory=list)          # real prose paragraphs (no headings/tables)
    quick: list[tuple[str, str]] = field(default_factory=list)    # "Quick Answers" bullets: (label, fact)
    faq: list[tuple[str, str]] = field(default_factory=list)      # FAQ: (question, answer)


BOILERPLATE = re.compile(r"The post .{0,300}? appeared first on .{0,120}?\.\s*$", re.S)


def strip_html(s: str) -> str:
    s = re.sub(r"(?is)<(script|style).*?</\1>", " ", s or "")
    s = re.sub(r"(?is)<p>\s*The post .*?appeared first on .*?</p>", " ", s)  # WordPress feed footer
    s = re.sub(r"(?s)<[^>]+>", " ", s)
    s = re.sub(r"\s+", " ", html.unescape(s)).strip()
    s = re.sub(r"\s+([,.;:!?)])", r"\1", s)  # "Stranger Things ," -> "Stranger Things,"
    return BOILERPLATE.sub("", s).strip()


SEE_LINK = re.compile(r"(?<=[.!?])\s+(See|Read|Check out|Find out)\b[^.!?]{0,90}[.!?]?$")


def quick_answers(raw_html: str) -> list[tuple[str, str]]:
    """Bullets like <li><strong>Born:</strong> Feb 19, 2004 ...</li> from the Quick Answers/Facts section."""
    m = re.search(r"(?is)<h2[^>]*>(?:(?!</h2>).)*Quick (?:Answers?|Facts)(?:(?!</h2>).)*</h2>(.*?)(?=<h2|$)", raw_html or "")
    out = []
    for li in re.findall(r"(?is)<li[^>]*>(.*?)</li>", m.group(1) if m else ""):
        lm = re.match(r"(?is)\s*<(strong|b)>(.*?)</\1>(.*)", li)
        if lm:
            label, fact = strip_html(lm.group(2)).rstrip(":").strip(), strip_html(lm.group(3)).lstrip(":").strip()
            fact = SEE_LINK.sub("", fact).strip()  # "… See the new billboard." is a jump link, not a fact
            if label and len(fact) >= 3:
                out.append((label, fact[0].upper() + fact[1:]))
    return out


def faq_pairs(raw_html: str) -> list[tuple[str, str]]:
    m = re.search(r"(?is)<h2[^>]*>(?:(?!</h2>).)*\bFAQ\b(?:(?!</h2>).)*</h2>(.*)", raw_html or "")
    part = m.group(1) if m else ""
    pairs = re.findall(r"(?is)<h3[^>]*>(.*?)</h3>\s*<p[^>]*>(.*?)</p>", part) or \
        re.findall(r"(?is)<summary[^>]*>(.*?)</summary>\s*<div[^>]*>(.*?)</div>", part)
    return [(strip_html(q), strip_html(a)) for q, a in pairs if strip_html(q).endswith("?")]


TAIL = re.compile(r'(?is)(<[^>]+class="[^"]*(rf-cp-more|related|yarpp|jp-relatedposts)[^"]*"|'
                  r'<h[2-4][^>]*>\s*(Also Trending|Related|Read More|More From)\b)')


def main_content(raw_html: str) -> str:
    """Article body without trailing 'Also Trending' / related-post blocks."""
    m = TAIL.search(raw_html or "")
    return raw_html[: m.start()] if m else (raw_html or "")


def prose_paragraphs(raw_html: str) -> list[str]:
    out = []
    for p in re.findall(r"(?is)<p[^>]*>(.*?)</p>", raw_html or ""):
        t = strip_html(p)
        if len(t) >= 60 and t.count(" ") >= 8:
            out.append(t)
    return out


THUMB = re.compile(r"-\d{2,4}x\d{2,4}\.(jpe?g|png|webp)$", re.I)


def content_images(raw_html: str) -> list[tuple[str, str]]:
    """Real photos in the article body, in order, with their alt text (skips thumbnails, logos, icons)."""
    out, seen = [], set()
    for tag in re.findall(r"<img[^>]+>", raw_html or "", re.I):
        src = None
        for attr in ("data-src", "data-lazy-src", "src"):
            m = re.search(attr + r'=["\']([^"\']+)', tag, re.I)
            if m and not m.group(1).startswith("data:"):
                src = html.unescape(m.group(1))
                break
        if not src or src in seen or re.search(r"logo|icon|avatar|gravatar|emoji|\.svg|\.gif", src, re.I):
            continue
        if THUMB.search(src):
            full = THUMB.sub(r".\1", src)
            if full in seen:
                continue
            src = full
        alt = re.search(r'alt=["\']([^"\']*)', tag, re.I)
        seen.add(src)
        out.append((src, html.unescape(alt.group(1)).strip() if alt else ""))
    return out


def image_captions(raw_html: str) -> dict:
    """Caption text for photos inside <figure>…<figcaption>, keyed by full-size URL."""
    out = {}
    # Photo cards: <li><img …><span>Burl Ives</span><span>Narrator, Rudolph</span></li>
    for card in re.findall(r"(?is)<li[^>]*>(.*?)</li>", raw_html or ""):
        imgs = content_images(card)
        text = strip_html(re.sub(r"(?is)</?(span|div|p|br)[^>]*>", " ", card))
        if len(imgs) == 1 and 2 <= len(text) <= 200:
            out[imgs[0][0]] = text
    for fig in re.findall(r"(?is)<figure[^>]*>(.*?)</figure>", raw_html or ""):
        cap = re.search(r"(?is)<figcaption[^>]*>(.*?)</figcaption>", fig)
        if cap:
            for src, _ in content_images(fig):
                out[src] = strip_html(cap.group(1))
    return out


def _first_img(s: str) -> str | None:
    m = re.search(r'<img[^>]+src=["\']([^"\']+)', s or "", re.I)
    return m.group(1) if m else None


def og_image(url: str) -> str | None:
    try:
        page = site_get(url, waits=(10,), timeout=20).text
    except (requests.RequestException, SiteBlocked):
        return None
    for pat in (r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)',
                r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']'):
        m = re.search(pat, page, re.I)
        if m:
            return html.unescape(m.group(1))
    return None


def fetch_articles(feed_url: str) -> list[Article]:
    r = site_get(feed_url)
    r.raise_for_status()
    return parse_feed(r.content)


def parse_feed(xml_bytes: bytes) -> list[Article]:
    root = ET.fromstring(xml_bytes)
    items = root.findall("./channel/item") or root.findall("atom:entry", NS)
    out = []
    for it in items:
        def t(path):
            el = it.find(path, NS)
            return (el.text or "").strip() if el is not None and el.text else ""

        link = t("link")
        if not link:  # Atom
            el = it.find("atom:link[@rel='alternate']", NS) or it.find("atom:link", NS)
            link = el.get("href") if el is not None else ""
        title = strip_html(t("title") or t("atom:title"))
        raw_body = (t("content:encoded") or t("atom:content") or t("description") or t("atom:summary"))
        summary = strip_html(t("description") or t("atom:summary"))
        guid = t("guid") or t("atom:id") or link

        img = None
        for path, attr in (("media:content", "url"), ("media:thumbnail", "url"), ("enclosure", "url")):
            el = it.find(path, NS)
            if el is not None and el.get(attr) and (path != "enclosure" or "image" in (el.get("type") or "image")):
                img = el.get(attr)
                break
        cats = [strip_html(c.text or "") for c in it.findall("category")] or \
               [c.get("term", "") for c in it.findall("atom:category", NS)]
        out.append(build_article(guid, link, title, raw_body, summary, img, [c for c in cats if c]))
    return out


def build_article(guid, link, title, raw_body, summary, img, cats) -> Article:
    raw_body = main_content(raw_body)
    img = img or _first_img(raw_body)
    images = content_images(raw_body)
    if img and img not in [u for u, _ in images]:
        images.insert(0, (img, title))
    return Article(id=guid, url=link, title=title, summary=summary[:600],
                   body=strip_html(raw_body)[:12000], image_url=img or (images[0][0] if images else None),
                   category=cats[0] if cats else None, tags=cats, images=images[:40],
                   paragraphs=prose_paragraphs(raw_body), quick=quick_answers(raw_body),
                   faq=faq_pairs(raw_body), captions=image_captions(raw_body))


def fetch_by_url(url: str, site_url: str) -> Article | None:
    """Load any published article (not just the 10 in the feed) through the WordPress REST API."""
    slug = url.rstrip("/").rsplit("/", 1)[-1]
    r = site_get(f"{site_url.rstrip('/')}/wp-json/wp/v2/posts",
                 params={"slug": slug, "_embed": "wp:featuredmedia,wp:term"})
    r.raise_for_status()
    posts = r.json()
    if not posts:
        return None
    p = posts[0]
    emb = p.get("_embedded", {})
    media = emb.get("wp:featuredmedia") or [{}]
    terms = [t.get("name", "") for group in emb.get("wp:term", []) for t in group if isinstance(t, dict)]
    return build_article(p.get("guid", {}).get("rendered") or p["link"], p["link"],
                         strip_html(p["title"]["rendered"]), p["content"]["rendered"],
                         strip_html(p.get("excerpt", {}).get("rendered", "")),
                         media[0].get("source_url"), [strip_html(t) for t in terms if t])
