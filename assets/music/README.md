# Reel music

Each reel gets one track, chosen from the mood that fits the headline:

- `upbeat/` for celebrity, music, reality and entertainment news
- `cinematic/` for crime, medical and action dramas (NCIS, Chicago, Fire Country, Marshals…)

The same article always gets the same track. To add music, drop `.mp3`/`.m4a` files into a
folder. To add a new mood, also extend `mood_for()` in `autopost/reel.py`.

## Current tracks: all public domain (CC0)

These are free for commercial use with no attribution required. Each file is a 40-second excerpt of
the track's strongest section, normalised to -16 LUFS.

| File | Title | Composer | Original category |
|---|---|---|---|
| upbeat/inspiration.m4a | Inspiration | (FreePD) | Upbeat |
| upbeat/stereotype-news.m4a | Stereotype News | Rafael Krux | Upbeat |
| upbeat/celebration.m4a | Celebration | Alexander Nakarada | Misc |
| upbeat/inventing-flight.m4a | Inventing Flight | Bryan Teoh | Upbeat |
| upbeat/be-chillin.m4a | Be Chillin | Alexander Nakarada | Upbeat |
| cinematic/emotional-blockbuster-2.m4a | Emotional Blockbuster 2 | Rafael Krux | Epic |
| cinematic/patron-saint-of-heists.m4a | Patron Saint of Heists | Bryan Teoh | Scoring |
| cinematic/desert-fox.m4a | Desert Fox | (FreePD) | Scoring |

Source: FreePD.com, which released its whole catalogue to the public domain under CC0 1.0
(https://creativecommons.org/publicdomain/zero/1.0/). FreePD closed in 2025; the files were taken
from the CC0-licensed Internet Archive mirror https://archive.org/details/abook-music-freepd-cc0
(copied from https://archive.org/details/freepd).

Note: public-domain tracks can still occasionally trigger an automated copyright match on Instagram
if someone has wrongly registered them. If a reel's audio is ever muted, remove that track from the folder.
