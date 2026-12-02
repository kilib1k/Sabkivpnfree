#!/usr/bin/env python3
"""Build a plain-text proxy subscription from upstream sources."""
from __future__ import annotations

import base64
import binascii
import sys
import urllib.request
from pathlib import Path

SOURCES = [
    ("VOID", "https://raw.githubusercontent.com/VOID-Anonymity/V.O.I.D-VPN_Bypass/refs/heads/main/url_work.txt", False),
    ("WHITE-CIDR-RU", "https://raw.githubusercontent.com/igareck/vpn-configs-for-russia/refs/heads/main/WHITE-CIDR-RU-all.txt", False),
    ("AetrisVPN", "https://raw.githubusercontent.com/flaafix/AetrisVPN-white-list-lite/refs/heads/main/AetrisVPN.txt", False),
    ("VlessForu", "https://sub.vlessfo.ru/vlessforu/working_configs.txt", False),
    ("SubRos LTE", "https://subrostunnel.vercel.app/lte.txt", True),
    ("SubRos GEN", "https://subrostunnel.vercel.app/gen.txt", True),
]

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
    # Handle both standard and URL-safe Base64, with or without padding.
    compact += "=" * ((4 - len(compact) % 4) % 4)
    try:
        decoded = base64.b64decode(compact, altchars=b"-_", validate=True)
        return decoded.decode("utf-8-sig")
    except (binascii.Error, UnicodeDecodeError) as exc:
        # Some providers may switch to a plain-text response.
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

    for name, url, is_base64 in SOURCES:
        try:
            content = decode_subscription(fetch(url), is_base64)
            found = 0
            for raw_line in content.splitlines():
                line = raw_line.strip().lstrip("\ufeff")
                if not line or line.startswith("#"):
                    continue
                # A client subscription accepts proxy URI records, not CIDR ranges.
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

    output = Path("subscription.txt")
    new_content = "\n".join(entries) + "\n"
    if output.exists() and output.read_text(encoding="utf-8") == new_content:
        print(f"No changes: {len(entries)} unique configs.")
    else:
        output.write_text(new_content, encoding="utf-8")
        print(f"Wrote {len(entries)} unique configs to {output}.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
