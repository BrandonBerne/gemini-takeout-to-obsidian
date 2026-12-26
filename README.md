# Gemini Takeout to Obsidian

Zero-dependency Python script that converts a Google Takeout Gemini Apps `MyActivity.json` export into monthly, topic-bucketed Markdown files with YAML frontmatter — ready for Obsidian and local RAG indexing (AnythingLLM, Smart Connections, etc.).

## Usage

```bash
# Preview counts without writing files
python parse_gemini_takeout.py --input MyActivity.json --output ./archive --cutoff 2026-01-01 --dry-run

# Write monthly Markdown files
python parse_gemini_takeout.py --input MyActivity.json --output ./archive --cutoff 2026-01-01
```

## Features
- Pure Python standard library (no `pip install` needed).
- Customizable keyword buckets (`DEFAULT_BUCKETS`) and trivia filters (`SKIP_PATTERNS`).
- Clean YAML frontmatter (`title`, `date`, `updated`, `source`, `tags`, `status`) on every output file.
- Strips HTML tags from `safeHtmlItem` entries and filters short/noise prompts.
