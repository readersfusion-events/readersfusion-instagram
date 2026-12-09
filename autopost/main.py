"""Entry point: new article on the website -> Instagram post + reel + story.

    python -m autopost.main                  # normal scheduled run
    python -m autopost.main --dry-run        # build creatives into ./out, publish nothing
    python -m autopost.main --url <article>  # force one specific article (must be in the feed)
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time

from . import config
from .copywriter import full_caption, write_copy
from .creatives import render_all
from .feed import fetch_articles, og_image
from .reel import build_reel


def load_state():
    if os.path.exists(config.STATE_FILE):
        with open(config.STATE_FILE) as fh:
            return json.load(fh)
    return None


def save_state(state):
    os.makedirs(os.path.dirname(config.STATE_FILE), exist_ok=True)
    with open(config.STATE_FILE, "w") as fh:
        json.dump(state, fh, indent=1)


def slugify(a):
    base = re.sub(r"[^a-z0-9]+", "-", a.title.lower()).strip("-")[:50]
    return f"{time.strftime('%Y%m%d')}-{base}-{hashlib.sha1(a.id.encode()).hexdigest()[:6]}"


def process(article, ig, host, state):
    print(f"\n▶ {article.title}\n  {article.url}")
    if not article.image_url:
        article.image_url = og_image(article.url)
    copy = write_copy(article)
    caption = full_caption(copy)
    slug = slugify(article)
    out = os.path.join(config.OUT_DIR, slug)
    files = render_all(article, copy, out)
    files["reel"] = build_reel(files.pop("reel_slides"), os.path.join(out, "reel.mp4"))
    with open(os.path.join(out, "caption.txt"), "w") as fh:
        fh.write(caption)
    print(f"  creatives ready in {out}")
    if config.DRY_RUN:
        return {"dry_run": True}

    urls = host.publish({"post": files["post"], "story": files["story"], "reel": files["reel"]}, slug)
    result = {"url": article.url, "title": article.title, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    # Each format is tried independently; one failure does not block the others.
    jobs = {
        "post": lambda: ig.post_image(urls["post"], caption, copy.alt_text),
        "reel": lambda: ig.post_reel(urls["reel"], caption, cover_url=urls["post"]),
        "story": lambda: ig.post_story(image_url=urls["story"]),
    }
    for fmt in config.PUBLISH_FORMATS:
        if fmt not in jobs:
            continue
        try:
            result[fmt] = jobs[fmt]()
            print(f"  ✓ {fmt} published: {result[fmt]}")
        except Exception as e:
            result[fmt + "_error"] = str(e)[:500]
            print(f"  ✗ {fmt} failed: {e}")
    state["posted"][article.id] = result
    save_state(state)
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--url")
    args = ap.parse_args()
    if args.dry_run:
        config.DRY_RUN = True

    articles = fetch_articles(config.FEED_URL)
    print(f"Feed: {len(articles)} articles from {config.FEED_URL}")
    state = load_state()

    if args.url:
        todo = [a for a in articles if a.url.rstrip("/") == args.url.rstrip("/")]
        if not todo:
            sys.exit("That URL is not in the feed.")
    else:
        if state is None:
            # First run: don't flood the new account with the whole archive.
            state = {"posted": {}}
            for a in articles[config.BACKFILL:]:
                state["posted"][a.id] = {"skipped": "existed before automation started"}
            if not config.DRY_RUN:
                save_state(state)
            print(f"First run: marked {len(articles) - config.BACKFILL} existing articles as seen.")
        todo = [a for a in articles if a.id not in state["posted"]]
        todo = list(reversed(todo))[: config.MAX_PER_RUN]  # oldest first
    state = state or {"posted": {}}

    if not todo:
        print("Nothing new.")
        return

    ig = host = None
    if not config.DRY_RUN:
        from .hosting import get_host
        from .instagram import Instagram
        ig, host = Instagram(), get_host()
        used, total = ig.quota()
        need = len(todo) * len(config.PUBLISH_FORMATS)
        print(f"Instagram publishing quota: {used}/{total} used in last 24h")
        if used + need > total:
            todo = todo[: max(0, (total - used) // max(1, len(config.PUBLISH_FORMATS)))]
            print(f"Quota tight: publishing {len(todo)} article(s) this run, the rest next run.")

    failures = 0
    for a in todo:
        try:
            r = process(a, ig, host, state)
            failures += any(k.endswith("_error") for k in r)
        except Exception as e:
            failures += 1
            print(f"  ✗ article failed, will retry next run: {e}")
    if failures:
        sys.exit(1)  # makes the GitHub Actions run red so you get an email


if __name__ == "__main__":
    main()
