# Readers Fusion → Instagram autopost

Every 15 minutes this checks the Readers Fusion feed. For each new article it:

1. **Plans the item for free (no AI needed)**, using the article's own *Quick Answers* and *FAQ* sections.
   - **Reel or post** is decided from the type of story. Profiles, cast news, returns and "what we know" pieces become reels. Single announcements become posts, and deaths or sensitive news always do. When a story could go either way, it alternates to keep the feed mixed.
   - Each Quick Answers bullet ("Born: …", "Husband: …") becomes a labelled reel slide, matched to the article photo whose caption names the same person.
   - The first short FAQ question becomes the story teaser. The caption lists the Quick Answers.
   - *Optional:* add an `ANTHROPIC_API_KEY` secret (with credits) and Claude writes the plan instead. It falls back to the free planner automatically on any error.
2. **Designs the creatives**:
   - **Reel**: 9:16, about 20–35 seconds. A different article photo on each slide with a slow zoom, labelled fact cards that slide in, story-style progress bars, an end card, and music from `assets/music/`.
   - **Post**: 4:5, with photo, headline and key fact.
   - **Story**: 9:16, with a "read the full story" call to action.
3. **Publishes** the reel *or* the post, plus the story, through Meta's official Instagram Graph API.
4. **Remembers** what it posted, so nothing is posted twice. On the first run it skips your existing archive.

It runs free on GitHub Actions. No server, and no manual steps after setup.

---

## One-time setup (about 30–45 minutes)

### 1. Instagram and Meta
1. In the Instagram app, go to **Settings → Account type → Switch to professional account → Business**.
2. Create or choose a **Facebook Page** for Readers Fusion and link the Instagram account to it (Page settings → Linked accounts → Instagram).
3. At <https://business.facebook.com>, create a **business portfolio** if you don't have one, and add the Page and the Instagram account to it.
4. At <https://developers.facebook.com/apps>, **create an app** (type *Business*). Add the **Instagram** product and choose **Instagram API with Facebook Login**.
5. Get a token that never expires: in **Business Settings → Users → System users**, add an *Admin* system user. Under **Assign assets**, give it the app, the Page and the Instagram account (full control). Then click **Generate token**, pick your app, set expiry to **Never**, and tick these permissions:
   `instagram_basic`, `instagram_content_publish`, `pages_show_list`, `pages_read_engagement`, `business_management`.
   This becomes **IG_ACCESS_TOKEN**.
6. Find your Instagram user ID. Open this in a browser with your token:
   `https://graph.facebook.com/v23.0/me/accounts?fields=name,instagram_business_account&access_token=TOKEN`
   The `instagram_business_account.id` value is **IG_USER_ID**.

> Your app doesn't need Meta App Review, because you are only posting to an account you own and administer.

### 2. GitHub
1. Create a repository (for example `readersfusion-instagram`) and push this folder to it.
2. Go to **Settings → Secrets and variables → Actions** and add:

   | Secret | Value |
   |---|---|
   | `IG_ACCESS_TOKEN` | the System User token from step 1.5 |
   | `IG_USER_ID` | the ID from step 1.6 |
   | `ANTHROPIC_API_KEY` | optional: only if you want Claude to write the copy (needs paid API credits). Leave it out to use the free planner. |

   Optional **variables** (the Variables tab): `FEED_URL` (default `https://www.readersfusion.com/feed`), `BRAND_PRIMARY` (accent colour, default `#C8102E`), `BRAND_DARK`, `PUBLISH_FORMATS` (default `feed,story`; set `feed` to skip stories).
3. Run the workflow once: **Actions → "Website → Instagram autopost" → Run workflow**. This creates the `media` branch.
4. **Settings → Pages → Source: Deploy from a branch → `media` / root**. Instagram downloads the images and the video from here.
   *GitHub Pages on a private repo needs a paid GitHub plan. If your site runs on WordPress, you can skip Pages: set the variable `MEDIA_HOST=wordpress` and add the secrets `WP_USER` and `WP_APP_PASSWORD` (WordPress → Users → Profile → Application Passwords).*

### 3. Brand assets (optional)
- `assets/logo.png`: a transparent logo. It replaces the text wordmark on every creative.
- `assets/music/`: already contains 8 public-domain (CC0) tracks, split into `upbeat/` (entertainment) and `cinematic/` (crime/medical/action dramas). Each reel gets a track that fits its headline. Add your own licensed tracks to either folder. Details and credits are in `assets/music/README.md`.

### 4. Test, then go live
- **Actions → Run workflow → tick "dry run"**. This builds the creatives without posting. Download them from the run's **creatives** artifact and check them.
- Force-post one specific article: Run workflow → paste its URL.
- After that, nothing else is needed. New articles go out automatically.

**Set your Instagram bio link to `https://www.readersfusion.com`.** Every caption and story points readers there.

---

## What Instagram does not allow (and how this handles it)
- **Link stickers on stories cannot be added through Meta's API.** Instagram only allows them in the app. Each story therefore carries a large "Read the full story → readersfusion.com" call to action and "Link in bio". If you want a tappable sticker on a particular story, open the story in the app and add one; it takes about 10 seconds.
- **Captions can't contain clickable links.** Captions point readers to the link in bio. Tools such as Linktree or a `/latest` page on your site can make the bio link list your newest stories.
- **The publishing limit is about 100 API posts per 24 hours.** Each article uses 2 (reel or post, plus story), so about 50 articles a day. The script checks the quota and carries any extra articles over to the next run.
- **The API can't add trending music to reels.** Add your own licensed track as `assets/music.mp3`.

## Files
- `autopost/feed.py`: reads RSS/Atom, finds the featured image (falls back to the page's `og:image`).
- `autopost/copywriter.py`: Claude copy with a strict "facts from the article only" rule, plus template fallback.
- `autopost/creatives.py`: post, story and reel slides (Pillow).
- `autopost/reel.py`: MP4 rendering (ffmpeg, H.264/AAC, 1080×1920, 30 fps).
- `autopost/hosting.py`: puts media at a public URL (GitHub Pages or WordPress).
- `autopost/instagram.py`: Graph API publishing (container → wait → publish).
- `.github/workflows/autopost.yml`: the 15-minute schedule.
- `.github/workflows/refresh-token.yml`: only needed for 60-day Instagram-Login tokens (not System User tokens).

Run locally: `pip install -r requirements.txt && python -m autopost.main --dry-run` (needs ffmpeg).

## Writing articles that make great posts
The free planner reads two sections that your articles already have. Keep using them:
- **Quick Answers / Quick Facts**: a bullet list in the form **Label:** fact (e.g. **Born:** February 19, 2004…). Each bullet becomes a reel slide, so 4–6 bullets make the best reels.
- **FAQ**: questions as subheadings, each followed by a one-paragraph answer. The first short question becomes the story teaser.
- **Photo alt text** naming the person (e.g. "Mariah Carey") lets each fact get the right photo.
