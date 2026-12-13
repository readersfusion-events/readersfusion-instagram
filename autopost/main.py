"""Entry point: new article on the website -> Instagram reel OR post (chosen per article) + story.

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
from .copywriter import Plan, full_caption, plan_article

PLAN_FILE = None
from .creatives import preview, render_post, render_reel_layers, render_story
from .feed import SiteBlocked, fetch_articles, fetch_by_url, og_image
from .reel import build_reel, mood_for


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
        if article.image_url:
            article.images.insert(0, (article.image_url, article.title))
    recent = state.setdefault("recent_formats", [])
    if PLAN_FILE:  # hand-written creative plan (written per article in chat; no API needed)
        plan = Plan.model_validate_json(open(PLAN_FILE).read())
    else:
        plan = plan_article(article, recent)
    print(f"  format: {plan.format.upper()} ({plan.format_reason})")
    caption = full_caption(plan)
    slug = slugify(article)
    out = os.path.join(config.OUT_DIR, slug)
    os.makedirs(out, exist_ok=True)

    files = {"story": render_story(article, plan, os.path.join(out, "story.jpg"))}
    files["post"] = render_post(article, plan, os.path.join(out, "post.jpg"))  # also the reel cover
    if plan.format == "reel":
        layers = render_reel_layers(article, plan, out)
        preview(layers, os.path.join(out, "reel_preview.jpg"))
        files["reel"] = build_reel(layers, os.path.join(out, "reel.mp4"), seed=article.id, mood=mood_for(article.title))
    with open(os.path.join(out, "caption.txt"), "w") as fh:
        fh.write(caption)  # paste-ready; the format reason is in plan.json
    with open(os.path.join(out, "plan.json"), "w") as fh:
        fh.write(plan.model_dump_json(indent=2))
    print(f"  creatives ready in {out}")
    if config.DRY_RUN:
        state["recent_formats"] = (recent + [plan.format])[-10:]  # in memory only, so previews show the mix
        return {"dry_run": True}

    urls = host.publish(files, slug)
    result = {"url": article.url, "title": article.title, "format": plan.format,
              "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    jobs = {}
    if plan.format == "reel":
        jobs["reel"] = lambda: ig.post_reel(urls["reel"], caption, cover_url=urls["post"])
    else:
        jobs["post"] = lambda: ig.post_image(urls["post"], caption, plan.alt_text)
    if "story" in config.PUBLISH_FORMATS:
        jobs["story"] = lambda: ig.post_story(image_url=urls["story"])
    for fmt, job in jobs.items():  # each is tried independently
        try:
            result[fmt] = job()
            print(f"  ✓ {fmt} published: {result[fmt]}")
        except Exception as e:
            result[fmt + "_error"] = str(e)[:500]
            print(f"  ✗ {fmt} failed: {e}")
    state["posted"][article.id] = result
    state["recent_formats"] = (recent + [plan.format])[-10:]
    save_state(state)
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--url")
    ap.add_argument("--plan", help="JSON file with a hand-written Plan for the --url article")
    args = ap.parse_args()
    if args.dry_run:
        config.DRY_RUN = True
    global PLAN_FILE
    PLAN_FILE = args.plan

    try:
        articles = fetch_articles(config.FEED_URL)
    except SiteBlocked as e:
        msg = (f"The website's firewall/CDN is blocking GitHub right now: {e}. "
               "Nothing was posted. If this keeps happening, allow GitHub in Hostinger's security settings.")
        if args.url:
            sys.exit(msg)
        print(f"::warning::{msg} Will try again at the next scheduled check.")
        return
    print(f"Feed: {len(articles)} articles from {config.FEED_URL}")
    state = load_state()

    if state is None:
        # First run (scheduled or forced): don't flood the new account with the whole archive.
        state = {"posted": {}}
        for a in articles[config.BACKFILL:]:
            if not (args.url and a.url.rstrip("/") == args.url.rstrip("/")):
                state["posted"][a.id] = {"skipped": "existed before automation started"}
        if not config.DRY_RUN:
            save_state(state)
        print(f"First run: marked {len(state['posted'])} existing articles as seen.")

    if args.url:  # forced: publish this article even if it was seen before
        todo = [a for a in articles if a.url.rstrip("/") == args.url.rstrip("/")]
        # Not in the feed's 10 newest, or a hand plan (its image numbers follow the full article):
        # load it straight from WordPress.
        if not todo or PLAN_FILE:
            try:
                a = fetch_by_url(args.url, config.SITE_URL)
            except SiteBlocked as e:
                sys.exit(f"The website is blocking GitHub right now ({e}). Try again in a few minutes.")
            if not a:
                sys.exit("Could not find that article on the website. Check the URL.")
            print(f"Loaded from the website: {a.title}")
            todo = [a]
    else:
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
        per_article = 2 if "story" in config.PUBLISH_FORMATS else 1
        need = len(todo) * per_article
        print(f"Instagram publishing quota: {used}/{total} used in last 24h")
        if used + need > total:
            todo = todo[: max(0, (total - used) // per_article)]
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
