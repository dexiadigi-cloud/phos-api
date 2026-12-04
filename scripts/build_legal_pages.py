#!/usr/bin/env python3
"""Build review-ready HTML legal pages for Phos.

Reads docs/public/privacy-policy.md and docs/public/terms-of-service.md,
converts the Markdown subset used by those docs to styled HTML, and writes
api/static/privacy.html and api/static/terms.html.

Review affordances (removed after Jeremiah approves the text):
  - a DRAFT banner at the top of each page
  - [LEGAL REVIEW] markers rendered as highlighted reviewer notes

Usage: python3 scripts/build_legal_pages.py [--final]
  --final  omit the DRAFT banner and reviewer-note styling (for publication)
"""
from __future__ import annotations

import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs" / "public"
OUT = ROOT / "api" / "static"

CSS = """
:root { color-scheme: light; }
body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
       line-height: 1.65; color: #1a1a2e; background: #faf8f2; margin: 0; padding: 0; }
.wrap { max-width: 760px; margin: 0 auto; padding: 32px 20px 64px; }
.brand { font-size: 14px; letter-spacing: 2px; text-transform: uppercase; color: #2b2e6f; font-weight: 700; margin-bottom: 8px; }
h1 { font-size: 30px; margin: 0 0 6px; color: #2b2e6f; }
h2 { font-size: 21px; margin: 34px 0 8px; color: #2b2e6f; border-bottom: 1px solid #e2ddd0; padding-bottom: 6px; }
h3 { font-size: 17px; margin: 22px 0 6px; color: #2b2e6f; }
p, li { font-size: 16px; }
ul { padding-left: 24px; }
li { margin-bottom: 6px; }
code { background: #efeadd; padding: 1px 6px; border-radius: 4px; font-size: 14px; }
a { color: #2b2e6f; }
hr { border: 0; border-top: 1px solid #e2ddd0; margin: 32px 0; }
.footer { color: #6b6b7a; font-size: 14px; margin-top: 40px; }
.draft-banner { background: #fff3cd; border: 1px solid #e0c36a; color: #6b4e00;
                border-radius: 8px; padding: 12px 16px; font-size: 14px; margin-bottom: 28px; }
.review-note { background: #ffe08a; border-radius: 4px; padding: 1px 7px;
               font-size: 12px; font-weight: 700; color: #6b4e00; white-space: nowrap; }
"""

DRAFT_BANNER = (
    '<div class="draft-banner"><strong>DRAFT - pending review.</strong> '
    "This page is not yet published. It is under review by the Phos operator "
    "before it takes effect.</div>"
)

TEMPLATE_HEADER_RE = re.compile(
    r"^\*\*This is a (template|TEMPLATE)[^*]*\*\*\s*$", re.IGNORECASE
)


def inline(text: str, final: bool) -> str:
    """Convert inline markdown to HTML. Text is HTML-escaped first."""
    # Protect code spans
    codes: list[str] = []

    def stash_code(m: re.Match) -> str:
        codes.append(m.group(1))
        return f"\ue000{len(codes) - 1}\ue001"

    t = re.sub(r"`([^`]+)`", stash_code, text)
    t = html.escape(t)
    # Links (escaped form): [text](url)
    t = re.sub(
        r"\[([^\]]+)\]\(([^)]+)\)",
        lambda m: f'<a href="{m.group(2)}">{m.group(1)}</a>',
        t,
    )
    # LEGAL REVIEW markers (also "[LEGAL REVIEW - ...]" variants)
    if final:
        t = re.sub(r"\[LEGAL REVIEW[^\]]*\]\s*", "", t)
    else:
        t = re.sub(
            r"\[LEGAL REVIEW([^\]]*)\]",
            lambda m: (
                '<span class="review-note">REVIEW'
                + (html.escape(m.group(1).strip(" -")) if m.group(1).strip(" -") else "")
                + "</span>"
            ),
            t,
        )
    # Bold then italic
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", t)
    # Restore code spans
    def unstash(m: re.Match) -> str:
        return f"<code>{html.escape(codes[int(m.group(1))])}</code>"

    t = re.sub("\ue000(\\d+)\ue001", unstash, t)
    # Bare URLs -> links (skip ones already inside href="...")
    def link_url(m: re.Match) -> str:
        url = m.group(0)
        trail = ""
        while url and url[-1] in ".,;)":
            trail = url[-1] + trail
            url = url[:-1]
        return f'<a href="{url}">{url}</a>' + trail

    t = re.sub(r'(?<![="\'>])https?://[^\s<]+', link_url, t)
    # Bare emails -> mailto (strip trailing punctuation like the URL linker)
    def link_email(m: re.Match) -> str:
        addr = m.group(1)
        trail = ""
        while addr and addr[-1] in ".,;)":
            trail = addr[-1] + trail
            addr = addr[:-1]
        return f'<a href="mailto:{addr}">{addr}</a>' + trail

    t = re.sub(
        r"(?<![\"'>=])([\w.+-]+@[\w-]+\.[\w.]+)",
        link_email,
        t,
    )
    return t


def convert(md: str, final: bool) -> str:
    out: list[str] = []
    in_list = False
    para: list[str] = []

    def flush_para() -> None:
        nonlocal para
        if para:
            out.append("<p>" + inline(" ".join(para), final) + "</p>")
            para = []

    def close_list() -> None:
        nonlocal in_list
        if in_list:
            out.append("</ul>")
            in_list = False

    for raw in md.splitlines():
        line = raw.rstrip()
        if TEMPLATE_HEADER_RE.match(line):
            continue  # replaced by the DRAFT banner
        if not line.strip():
            flush_para()
            close_list()
            continue
        if line.strip() == "---":
            flush_para()
            close_list()
            out.append("<hr>")
            continue
        m = re.match(r"^(#{1,3})\s+(.*)$", line)
        if m:
            flush_para()
            close_list()
            level = len(m.group(1))
            out.append(f"<h{level}>" + inline(m.group(2), final) + f"</h{level}>")
            continue
        if re.match(r"^-\s+", line):
            flush_para()
            if not in_list:
                out.append("<ul>")
                in_list = True
            # bold lead-in like "- **No user accounts.** rest"
            item = re.sub(r"^-\s+", "", line)
            out.append("<li>" + inline(item, final) + "</li>")
            continue
        para.append(line.strip())
    flush_para()
    close_list()
    return "\n".join(out)


def build_page(title: str, md_path: Path, final: bool) -> str:
    md = md_path.read_text(encoding="utf-8")
    body = convert(md, final)
    banner = "" if final else DRAFT_BANNER
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Phos - {html.escape(title)}</title>
<style>{CSS}</style>
</head>
<body>
<div class="wrap">
<div class="brand">Phos</div>
{banner}
{body}
</div>
</body>
</html>
"""


def main() -> None:
    final = "--final" in sys.argv
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [
        ("Privacy Policy", DOCS / "privacy-policy.md", OUT / "privacy.html"),
        ("Terms of Service", DOCS / "terms-of-service.md", OUT / "terms.html"),
    ]
    for title, src, dst in jobs:
        if not src.exists():
            print(f"MISSING: {src}", file=sys.stderr)
            sys.exit(1)
        dst.write_text(build_page(title, src, final), encoding="utf-8")
        print(f"wrote {dst} ({'final' if final else 'draft'})")


if __name__ == "__main__":
    main()
