"""
Sync MakerWorld per-model stats to Home Assistant via the HA REST API.

Supports:
  1. Reading directly from an exported .har file (great for testing/initial load)
  2. Fetching live from https://makerworld.com/en/my/data-overview/model
     (extracting __NEXT_DATA__ so it never breaks when MakerWorld's Next.js buildId changes)

Requirements (for live fetch):
  pip install requests curl_cffi
  (curl_cffi impersonates Chrome's TLS fingerprint to avoid Cloudflare blocks)
"""

import argparse
import base64
import json
import re
import sys
import urllib.request
from typing import Any


NEXT_DATA_RE = re.compile(
    r'<script[^>]+id="__NEXT_DATA__"[^>]*>(.*?)</script>',
    re.DOTALL,
)


def load_models_from_har(har_path: str) -> list[dict[str, Any]]:
    """Extract statisticalList from a MakerWorld data-overview HAR export."""
    with open(har_path, "r", encoding="utf-8") as f:
        har = json.load(f)

    for entry in har.get("log", {}).get("entries", []):
        url = entry.get("request", {}).get("url", "")
        if "data-overview/model" not in url:
            continue
        content = entry.get("response", {}).get("content", {})
        text = content.get("text", "")
        if not text:
            continue
        if content.get("encoding") == "base64":
            text = base64.b64decode(text).decode("utf-8")

        if url.endswith(".json"):
            data = json.loads(text)
            return data.get("pageProps", {}).get("statisticalList", [])

        match = NEXT_DATA_RE.search(text)
        if match:
            data = json.loads(match.group(1))
            return data.get("props", {}).get("pageProps", {}).get("statisticalList", [])

    raise ValueError("Could not find data-overview/model payload in HAR file.")


def load_models_live(cookie: str) -> list[dict[str, Any]]:
    """Fetch https://makerworld.com/en/my/data-overview/model and parse __NEXT_DATA__."""
    url = "https://makerworld.com/en/my/data-overview/model"
    headers = {
        "Cookie": cookie,
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }

    try:
        from curl_cffi import requests as cffi_requests  # type: ignore

        resp = cffi_requests.get(url, headers=headers, impersonate="chrome", timeout=20)
        resp.raise_for_status()
        html = resp.text
    except ImportError:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=20) as resp:
            html = resp.read().decode("utf-8")

    match = NEXT_DATA_RE.search(html)
    if not match:
        raise RuntimeError(
            "Could not find __NEXT_DATA__ in response. "
            "Your cookie may be expired or Cloudflare blocked the request (try installing curl_cffi)."
        )

    data = json.loads(match.group(1))
    return data.get("props", {}).get("pageProps", {}).get("statisticalList", [])


def push_to_home_assistant(
    models: list[dict[str, Any]],
    ha_url: str,
    ha_token: str,
    dry_run: bool = False,
) -> None:
    """Create/update one sensor per model in Home Assistant."""
    base_url = ha_url.rstrip("/")

    for m in models:
        design_id = m.get("designId")
        if not design_id:
            continue

        entity_id = f"sensor.makerworld_model_{design_id}"
        payload = {
            "state": int(m.get("download", 0) or 0),
            "attributes": {
                "friendly_name": m.get("title", f"Model {design_id}"),
                "entity_picture": m.get("cover", ""),
                "unit_of_measurement": "downloads",
                "state_class": "total_increasing",
                "design_id": design_id,
                "downloads": int(m.get("download", 0) or 0),
                "likes": int(m.get("like", 0) or 0),
                "prints": int(m.get("print", 0) or 0),
                "boosts": int(m.get("boost", 0) or 0),
                "points": int(m.get("point", 0) or 0),
                "collects": int(m.get("collect", 0) or 0),
                "views": int(m.get("view", 0) or 0),
                "url": f"https://makerworld.com/en/models/{design_id}",
            },
        }

        if dry_run:
            attrs = payload["attributes"]
            print(
                f"{entity_id}: {attrs['friendly_name']} | "
                f"DL={attrs['downloads']} Prints={attrs['prints']} "
                f"Likes={attrs['likes']} Boosts={attrs['boosts']}"
            )
            continue

        req = urllib.request.Request(
            f"{base_url}/api/states/{entity_id}",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {ha_token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            if resp.status not in (200, 201):
                print(f"Warning: {entity_id} returned HTTP {resp.status}", file=sys.stderr)

    print(f"Processed {len(models)} models.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync MakerWorld model stats to Home Assistant")
    parser.add_argument("--har", help="Path to exported makerworld.com.har file")
    parser.add_argument("--cookie", help="MakerWorld Cookie header value for live fetching")
    parser.add_argument("--ha-url", default="http://homeassistant.local:8123", help="Home Assistant URL")
    parser.add_argument("--ha-token", default="", help="Home Assistant Long-Lived Access Token")
    parser.add_argument("--dry-run", action="store_true", help="Print parsed models without pushing to HA")
    args = parser.parse_args()

    if args.har:
        models = load_models_from_har(args.har)
    elif args.cookie:
        models = load_models_live(args.cookie)
    else:
        parser.error("Provide either --har <path> or --cookie <cookie_string>")

    if not args.dry_run and not args.ha_token:
        parser.error("--ha-token is required unless --dry-run is set")

    push_to_home_assistant(models, args.ha_url, args.ha_token, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
