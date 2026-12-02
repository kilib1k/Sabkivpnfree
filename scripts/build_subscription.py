#!/usr/bin/env python3
"""Build a shuffled plain-text proxy subscription from upstream sources."""
from __future__ import annotations

import base64
import binascii
import random
import sys
import urllib.request
from pathlib import Path

def load_sources() -> list[tuple[str, str, bool]]:
    """Read upstream URLs from the repository-level sources.txt file."""
    source_file = Path(__file__).resolve().parent.parent / "sources.txt"
    sources: list[tuple[str, str, bool]] = []

    for line_number, raw_line in enumerate(source_file.read_text(encoding="utf-8").splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        parts = [part.strip() for part in line.split("|", 2)]
        if len(parts) != 3 or not all(parts):
            raise ValueError(f"{source_file}:{line_number}: expected name | URL | plain/base64")

        name, url, format_name = parts
        if format_name not in ("plain", "base64"):
            raise ValueError(f"{source_file}:{line_number}: format must be plain or base64")
        sources.append((name, url, format_name == "base64"))

    if not sources:
        raise ValueError(f"No sources configured in {source_file}")
    return sources

# Happ subscription metadata. Keep these lines at the very beginning of the file.
HAPP_METADATA = (
    "#profile-title: Whitelist vpns",
    "#support-url: https://t.me/Kipitiln1k",
    "#announce: Many-many vpns for whitelist (russia)",
)

SCHEMES = (
    "vless://", "vmess://", "ss://", "trojan://", "ssr://",
    "hy2://", "hysteria2://", "tuic://", "socks://", "socks5://",
    "wireguard://", "wg://",
)

def decode_subscription(raw: bytes, force_base64: bool) -> str:
    text = raw.decode("utf-8-sig", errors="replace").strip()
    if not force_base64:
        return text

    compact = "".join(text.split())
    compact += "=" * ((4 - len(compact) % 4) % 4)
    try:
        decoded = base64.b64decode(compact, altchars=b"-_", validate=True)
        return decoded.decode("utf-8-sig")
    except (binascii.Error, UnicodeDecodeError) as exc:
        if any(line.strip().lower().startswith(SCHEMES) for line in text.splitlines()):
            print("  Base64 not detected; response is already plain text.")
            return text
        raise ValueError(f"expected Base64 subscription, decode failed: {exc}") from exc

def fetch(url: str) -> bytes:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "Sabkivpnfree-Subscription-Builder/1.0"},
    )
    with urllib.request.urlopen(request, timeout=35) as response:
        if response.status != 200:
            raise RuntimeError(f"HTTP {response.status}")
        return response.read()

def main() -> int:
    entries: list[str] = []
    seen: set[str] = set()
    successes = 0

    for name, url, is_base64 in load_sources():
        try:
            content = decode_subscription(fetch(url), is_base64)
            found = 0
            for raw_line in content.splitlines():
                line = raw_line.strip().lstrip("\ufeff")
                if not line or line.startswith("#"):
                    continue
                if not line.lower().startswith(SCHEMES):
                    continue
                if line not in seen:
                    seen.add(line)
                    entries.append(line)
                    found += 1
            successes += 1
            print(f"[OK] {name}: +{found} configs")
        except Exception as exc:
            print(f"[WARN] {name}: {exc}", file=sys.stderr)

    if successes == 0:
        print("All upstreams failed; keeping the previous subscription.", file=sys.stderr)
        return 1
    if len(entries) < 5:
        print(f"Only {len(entries)} configs collected; refusing to overwrite output.", file=sys.stderr)
        return 1

    # Keep a stable randomized order: servers from different sources are mixed,
    # but identical input produces identical output and avoids needless commits.
    random.Random("Sabkivpnfree-server-order-v1").shuffle(entries)

    output = Path("subscription.txt")
    new_content = "\n".join((*HAPP_METADATA, *entries)) + "\n"
    if output.exists() and output.read_text(encoding="utf-8") == new_content:
        print(f"No changes: {len(entries)} unique configs.")
    else:
        output.write_text(new_content, encoding="utf-8")
        print(f"Wrote {len(entries)} unique configs with Happ metadata in shuffled order to {output}.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
