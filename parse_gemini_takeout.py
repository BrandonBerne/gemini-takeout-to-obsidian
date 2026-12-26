#!/usr/bin/env python3
"""
Convert a Google Takeout Gemini Apps MyActivity.json export into
monthly, topic-bucketed Markdown files with YAML frontmatter for Obsidian / RAG.

Usage:
    python parse_gemini_takeout.py --input ./MyActivity.json --output ./output
    python parse_gemini_takeout.py --input ./MyActivity.json --output ./output --cutoff 2026-01-01 --dry-run
"""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

# === DEFAULT KEYWORD BUCKETS (first match wins — customize as needed) ===
DEFAULT_BUCKETS = {
    "local-llms-and-agents": [
        "lm studio", "ollama", "llama.cpp", "vulkan", "rocm", "gemma", "qwen",
        "anythingllm", "obsidian", "embedding", "nomic", "gguf", "vram",
        "tokens/second", "mcp", "rag", "agent",
    ],
    "career-and-learning": [
        "resume", "interview", "linkedin", "application", "recruiter",
        "cover letter", "aws", "certification", "salary", "cloud",
    ],
    "dev-and-automation": [
        "docker", "python", "powershell", "bash", "autohotkey", "ahk",
        "script", "github", "api", "smtp", "robocopy", "wsl", "tailscale",
        "raspberry pi", "linux",
    ],
    "home-and-personal": [
        "mortgage", "house", "budget", "insurance", "maintenance", "car",
        "password manager",
    ],
    "gaming-and-media": [
        "steam", "kodi", "playstation", "xbox", "gaming", "build guide",
    ],
}

# Skip obvious one-off trivia queries
SKIP_PATTERNS = [
    r"\bcarbs?\b",
    r"\bcalories?\b",
    r"\bweather\b",
]


def classify(text: str, buckets: dict[str, list[str]]) -> str | None:
    low = text.lower()
    if any(re.search(pat, low) for pat in SKIP_PATTERNS):
        return None
    for bucket, keywords in buckets.items():
        if any(kw in low for kw in keywords):
            return bucket
    return "uncategorized"


def parse_timestamp(ts: str) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Parse Google Takeout Gemini MyActivity.json into monthly Obsidian Markdown files."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("MyActivity.json"),
        help="Path to MyActivity.json from Google Takeout (default: ./MyActivity.json)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("output"),
        help="Directory to write Markdown files (default: ./output)",
    )
    parser.add_argument(
        "--cutoff",
        type=str,
        default="2026-01-01",
        help="Only export entries on or after this YYYY-MM-DD date (default: 2026-01-01)",
    )
    parser.add_argument(
        "--min-length",
        type=int,
        default=40,
        help="Skip combined prompt+response entries shorter than this many chars (default: 40)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print summary counts without writing any files.",
    )
    args = parser.parse_args()

    cutoff_date = datetime.fromisoformat(args.cutoff).replace(tzinfo=timezone.utc)
    json_path = args.input

    if not json_path.exists():
        print(f"Could not find {json_path}")
        if json_path.parent.exists():
            print("Files in folder:", [p.name for p in json_path.parent.iterdir()])
        return

    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    grouped: dict[tuple[str, str], list[tuple[datetime, str, str]]] = defaultdict(list)
    skipped_old = 0
    skipped_noise = 0

    for item in data:
        dt = parse_timestamp(item.get("time", ""))
        if not dt or dt < cutoff_date:
            skipped_old += 1
            continue

        title = item.get("title", "").strip()
        if title.startswith("Prompted "):
            title = title[len("Prompted "):].strip()

        safe_html = ""
        for entry in item.get("safeHtmlItem", []):
            safe_html += entry.get("html", "") + "\n"
        response_text = re.sub(r"<[^>]+>", "", safe_html).strip()

        combined = f"{title}\n{response_text}".strip()
        if len(combined) < args.min_length:
            skipped_noise += 1
            continue

        bucket = classify(combined, DEFAULT_BUCKETS)
        if bucket is None:
            skipped_noise += 1
            continue

        month_key = dt.strftime("%Y-%m")
        grouped[(bucket, month_key)].append((dt, title, response_text))

    total_kept = sum(len(v) for v in grouped.values())
    print("=== EXPORT SUMMARY ===")
    print(f"Cutoff date: {cutoff_date.date()}")
    print(f"Skipped (before cutoff): {skipped_old}")
    print(f"Skipped (short/trivia): {skipped_noise}")
    print(f"Kept entries: {total_kept}")
    print(f"Files to write: {len(grouped)}\n")

    if args.dry_run:
        for (bucket, month_key), entries in sorted(grouped.items()):
            print(f" {bucket}-{month_key}.md ({len(entries)} entries)")
        print("\nDRY RUN ONLY - no files written.")
        return

    args.output.mkdir(parents=True, exist_ok=True)
    today = datetime.now().strftime("%Y-%m-%d")

    for (bucket, month_key), entries in sorted(grouped.items()):
        entries.sort(key=lambda x: x[0])
        out_file = args.output / f"{bucket}-{month_key}.md"
        pretty_bucket = bucket.replace("-", " ").title()

        with open(out_file, "w", encoding="utf-8") as out:
            out.write("---\n")
            out.write(f'title: "Gemini Archive: {pretty_bucket} ({month_key})"\n')
            out.write(f"date: {month_key}-01\n")
            out.write(f"updated: {today}\n")
            out.write("source: gemini\n")
            out.write(f"tags: [gemini-export, {bucket}, {month_key}]\n")
            out.write("status: reference\n")
            out.write("---\n\n")
            out.write(f"# Gemini Archive: {pretty_bucket} ({month_key})\n\n")

            for dt, prompt, resp in entries:
                date_str = dt.strftime("%Y-%m-%d %H:%M")
                out.write(f"## {date_str}\n\n")
                out.write(f"**Prompt:**\n{prompt}\n\n")
                if resp:
                    out.write(f"**Response:**\n{resp}\n\n")
                out.write("---\n\n")

        print(f"Wrote {out_file.name:<40} ({len(entries):>3} entries)")

    print(f"\nDone! Files saved to: {args.output}")


if __name__ == "__main__":
    main()
