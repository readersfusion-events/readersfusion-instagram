"""Read new articles from the site's RSS/Atom feed."""
import html
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

import requests
import urllib3.util.connection

# GitHub's runners have no IPv6 route; resolve websites over IPv4 only.
urllib3.util.connection.HAS_IPV6 = False

UA = {"User-Agent": "ReadersFusion-Autopost/1.0"}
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
    paragraphs: list[str] = field(default_factory=list)          # real prose paragraphs (no headings/tables)


BOILERPLATE = re.compile(r"The post .{0,300}? appeared first on .{0,120}?\.\s*$", re.S)


def strip_html(s: str) -> str:
    s = re.sub(r"(?is)<(script|style).*?</\1>", " ", s or "")
    s = re.sub(r"(?is)<p>\s*The post .*?appeared first on .*?</p>", " ", s)  # WordPress feed footer
    s = re.sub(r"(?s)<[^>]+>", " ", s)
    s = re.sub(r"\s+", " ", html.unescape(s)).strip()
    return BOILERPLATE.sub("", s).strip()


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


def _first_img(s: str) -> str | None:
    m = re.search(r'<img[^>]+src=["\']([^"\']+)', s or "", re.I)
    return m.group(1) if m else None


def og_image(url: str) -> str | None:
    try:
        page = requests.get(url, headers=UA, timeout=20).text
    except requests.RequestException:
        return None
    for pat in (r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)',
                r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']'):
        m = re.search(pat, page, re.I)
        if m:
            return html.unescape(m.group(1))
    return None


def fetch_articles(feed_url: str) -> list[Article]:
    r = requests.get(feed_url, headers=UA, timeout=30)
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
        raw_body = main_content(t("content:encoded") or t("atom:content") or t("description") or t("atom:summary"))
        summary = strip_html(t("description") or t("atom:summary"))
        guid = t("guid") or t("atom:id") or link

        img = None
        for path, attr in (("media:content", "url"), ("media:thumbnail", "url"), ("enclosure", "url")):
            el = it.find(path, NS)
            if el is not None and el.get(attr) and (path != "enclosure" or "image" in (el.get("type") or "image")):
                img = el.get(attr)
                break
        img = img or _first_img(raw_body)
        cats = [strip_html(c.text or "") for c in it.findall("category")] or \
               [c.get("term", "") for c in it.findall("atom:category", NS)]
        cats = [c for c in cats if c]
        images = content_images(raw_body)
        if img and img not in [u for u, _ in images]:
            images.insert(0, (img, title))
        out.append(Article(id=guid, url=link, title=title, summary=summary[:600],
                           body=strip_html(raw_body)[:12000], image_url=img or (images[0][0] if images else None),
                           category=cats[0] if cats else None, tags=cats, images=images[:12],
                           paragraphs=prose_paragraphs(raw_body)))
    return out
