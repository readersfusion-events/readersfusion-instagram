"""Publishes to Instagram through the official Instagram Graph API (content publishing)."""
import time

import requests

from . import config


class InstagramError(RuntimeError):
    pass


class Instagram:
    def __init__(self):
        if not (config.IG_USER_ID and config.IG_ACCESS_TOKEN):
            raise SystemExit("Set IG_USER_ID and IG_ACCESS_TOKEN")
        self.base = f"https://{config.IG_GRAPH_HOST}/{config.IG_GRAPH_VERSION}"
        self.uid = config.IG_USER_ID
        self.token = config.IG_ACCESS_TOKEN

    def _call(self, method, path, **params):
        params["access_token"] = self.token
        r = requests.request(method, f"{self.base}/{path}", data=params if method == "POST" else None,
                             params=params if method == "GET" else None, timeout=120)
        data = r.json() if r.content else {}
        if r.status_code >= 400 or "error" in data:
            raise InstagramError(f"{path}: {data.get('error', r.text)}")
        return data

    def _wait(self, container_id, timeout=900):
        t0 = time.time()
        while time.time() - t0 < timeout:
            st = self._call("GET", container_id, fields="status_code,status").get("status_code")
            if st == "FINISHED":
                return
            if st in ("ERROR", "EXPIRED"):
                info = self._call("GET", container_id, fields="status")
                raise InstagramError(f"container {container_id} {st}: {info.get('status')}")
            time.sleep(8)
        raise InstagramError(f"container {container_id} still processing after {timeout}s")

    def _publish(self, **container_params) -> str:
        cid = self._call("POST", f"{self.uid}/media", **container_params)["id"]
        self._wait(cid)
        return self._call("POST", f"{self.uid}/media_publish", creation_id=cid)["id"]

    # --- public API -------------------------------------------------------------
    def post_image(self, image_url, caption, alt_text=None):
        params = {"image_url": image_url, "caption": caption}
        if alt_text:
            params["alt_text"] = alt_text
        return self._publish(**params)

    def post_reel(self, video_url, caption, cover_url=None):
        params = {"media_type": "REELS", "video_url": video_url, "caption": caption, "share_to_feed": "true"}
        if cover_url:
            params["cover_url"] = cover_url
        return self._publish(**params)

    def post_story(self, image_url=None, video_url=None):
        params = {"media_type": "STORIES"}
        params.update({"image_url": image_url} if image_url else {"video_url": video_url})
        return self._publish(**params)

    def quota(self):
        """Remaining API publishing quota for the last 24 hours."""
        d = self._call("GET", f"{self.uid}/content_publishing_limit", fields="config,quota_usage")
        row = (d.get("data") or [{}])[0]
        return row.get("quota_usage", 0), row.get("config", {}).get("quota_total", 100)
