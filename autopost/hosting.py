"""Puts media at a public URL, because Instagram's API downloads media from a URL."""
import os
import shutil
import subprocess
import time

import requests

from . import config


def _git(*args, cwd=None):
    subprocess.run(["git", *args], cwd=cwd or config.MEDIA_DIR, check=True)


class GitHubPagesHost:
    """Commits files to the checked-out 'media' branch, which GitHub Pages serves."""

    def __init__(self):
        if not config.MEDIA_BASE_URL:
            raise SystemExit("Set MEDIA_BASE_URL, e.g. https://<user>.github.io/<repo>")
        self.base = config.MEDIA_BASE_URL.rstrip("/")

    def publish(self, files: dict[str, str], slug: str) -> dict[str, str]:
        rel_dir = os.path.join("m", slug)
        dest = os.path.join(config.MEDIA_DIR, rel_dir)
        os.makedirs(dest, exist_ok=True)
        urls = {}
        for key, path in files.items():
            name = os.path.basename(path)
            shutil.copy(path, os.path.join(dest, name))
            urls[key] = f"{self.base}/{rel_dir}/{name}"
        _git("add", rel_dir)
        _git("commit", "-q", "-m", f"media: {slug}")
        _git("push", "-q", "origin", "HEAD")
        for url in urls.values():
            wait_until_public(url)
        return urls


class WordPressHost:
    """Uploads files to the WordPress media library via the REST API (application password)."""

    def publish(self, files: dict[str, str], slug: str) -> dict[str, str]:
        if not (config.WP_USER and config.WP_APP_PASSWORD):
            raise SystemExit("Set WP_USER and WP_APP_PASSWORD for MEDIA_HOST=wordpress")
        urls = {}
        for key, path in files.items():
            name = f"ig-{slug}-{os.path.basename(path)}"
            mime = "video/mp4" if path.endswith(".mp4") else "image/jpeg"
            with open(path, "rb") as fh:
                r = requests.post(f"{config.SITE_URL}/wp-json/wp/v2/media", data=fh,
                                  auth=(config.WP_USER, config.WP_APP_PASSWORD), timeout=300,
                                  headers={"Content-Disposition": f'attachment; filename="{name}"',
                                           "Content-Type": mime})
            r.raise_for_status()
            urls[key] = r.json()["source_url"]
        return urls


def wait_until_public(url, timeout=600):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if requests.head(url, timeout=15, allow_redirects=True).status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(10)
    raise RuntimeError(f"media never became public: {url}")


def get_host():
    return WordPressHost() if config.MEDIA_HOST == "wordpress" else GitHubPagesHost()
