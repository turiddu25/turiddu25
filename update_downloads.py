#!/usr/bin/env python3
"""Refresh the download counters in README.md from Modrinth and CurseForge.

Both sources are public JSON APIs (no API key, no HTML scraping):
* Modrinth: https://api.modrinth.com/v2/project/<slug>
* CurseForge: the public curse.tools mirror of the CurseForge v1 API,
  with cfwidget as a fallback.

Any failed source aborts the update with a non-zero exit code, so a partial
or zero number is never written to README.md.
"""

import json
import re
import sys
import time
import urllib.parse
import urllib.request

USER_AGENT = "turiddu25-profile-readme/1.0 (+https://github.com/turiddu25)"

MODRINTH_SLUGS = {
    "COBBLEPASS": "cobble-pass",
    "SIMPLEDEXREWARDS": "cobblemon-simpledexrewards",
}
CURSEFORGE_SLUGS = {
    "COBBLEPASS": "cobblemon-cobblepass",
    "SIMPLEDEXREWARDS": "cobblemon-simpledexrewards",
}
CURSEFORGE_GAME_ID = 432  # Minecraft


def fetch_json(url: str, attempts: int = 3) -> dict:
    last = None
    for attempt in range(attempts):
        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.load(resp)
        except Exception as exc:  # network, HTTP or JSON error: retry
            last = exc
            if attempt + 1 < attempts:
                time.sleep(2 ** attempt)
    raise RuntimeError(f"GET {url} failed: {last}")


def modrinth_downloads(slug: str) -> int:
    url = "https://api.modrinth.com/v2/project/" + urllib.parse.quote(slug)
    data = fetch_json(url)
    downloads = data.get("downloads")
    if not isinstance(downloads, int):
        raise RuntimeError(f"Modrinth project {slug!r} returned no download count")
    return downloads


def curseforge_downloads(slug: str) -> int:
    query = urllib.parse.urlencode({"gameId": CURSEFORGE_GAME_ID, "slug": slug})
    try:
        data = fetch_json("https://api.curse.tools/v1/cf/mods/search?" + query, attempts=2)
        mods = data.get("data") or []
        match = next(
            (m for m in mods if str(m.get("slug", "")).lower() == slug.lower()),
            mods[0] if mods else None,
        )
        if match and isinstance(match.get("downloadCount"), int):
            return match["downloadCount"]
    except Exception as exc:
        print(f"curse.tools lookup failed for {slug}: {exc}; trying cfwidget")

    url = "https://api.cfwidget.com/minecraft/mc-mods/" + urllib.parse.quote(slug)
    data = fetch_json(url)
    downloads = data.get("downloads") or {}
    if isinstance(downloads, dict) and isinstance(downloads.get("total"), int):
        return downloads["total"]
    raise RuntimeError(f"CurseForge project {slug!r} returned no download count")


def replace_counter(content: str, name: str, total: int) -> str:
    pattern = re.compile(
        rf"(<!-- {re.escape(name)} -->)(.*?)(<!-- /{re.escape(name)} -->)",
        re.DOTALL | re.IGNORECASE,
    )
    if not pattern.search(content):
        raise RuntimeError(f"placeholder {name} not found in README.md")
    return pattern.sub(
        lambda m: f"{m.group(1)}\n      {total:,}\n    {m.group(3)}",
        content,
        count=1,
    )


def main() -> int:
    try:
        with open("README.md", "r", encoding="utf-8") as f:
            content = f.read()
        for name, mr_slug in MODRINTH_SLUGS.items():
            modrinth = modrinth_downloads(mr_slug)
            curseforge = curseforge_downloads(CURSEFORGE_SLUGS[name])
            total = modrinth + curseforge
            print(f"{name}: Modrinth {modrinth:,} + CurseForge {curseforge:,} = {total:,}")
            content = replace_counter(content, f"{name}_DOWNLOADS_PLACEHOLDER", total)
        with open("README.md", "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        print("README.md updated")
        return 0
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
