#!/usr/bin/env python3
"""Build the site into site/. Standard library only.

Each post is posts/<name>.html:

    title: Some Title
    date: 2026-11-28
    summary: One or two lines for the front page.
    ---
    <p>Body in plain HTML.</p>

The post URL is /<name without leading date>.html.
"""
import html
import re
import shutil
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path

import config

ROOT = Path(__file__).parent
OUT = ROOT / "site"


def page(title, body):
    links = " &middot; ".join(
        f'<a href="{html.escape(u)}">{html.escape(l)}</a>' for l, u in config.LINKS
    )
    full_title = config.NAME if title == config.NAME else f"{title} - {config.NAME}"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(full_title)}</title>
<link rel="stylesheet" href="/style.css">
<link rel="alternate" type="application/rss+xml" title="{html.escape(config.NAME)}" href="/feed.xml">
</head>
<body>
<nav><a href="/">Home</a><a href="/about.html">About</a><a href="/feed.xml">RSS</a></nav>
{body}
<hr>
<footer>{links}</footer>
</body>
</html>
"""


def read_post(path):
    head, _, body = path.read_text().partition("\n---\n")
    meta = dict(
        (k.strip(), v.strip())
        for k, _, v in (line.partition(":") for line in head.splitlines() if ":" in line)
    )
    slug = re.sub(r"^\d{4}-\d{2}-\d{2}-", "", path.stem)
    date = datetime.strptime(meta["date"], "%Y-%m-%d")
    return {"slug": slug, "title": meta["title"], "date": date,
            "summary": meta.get("summary", ""), "body": body.strip()}


def nice(d):
    return d.strftime("%B %-d, %Y")


def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(ROOT / "static", OUT)

    posts = sorted((read_post(p) for p in (ROOT / "posts").glob("*.html")),
                   key=lambda p: p["date"], reverse=True)

    for p in posts:
        body = (f'<h1>{html.escape(p["title"])}</h1>\n'
                f'<p class="date">{nice(p["date"])}</p>\n{p["body"]}')
        (OUT / f'{p["slug"]}.html').write_text(page(p["title"], body))

    items = "\n".join(
        f'<div class="post"><a href="/{p["slug"]}.html">{html.escape(p["title"])}</a>'
        f' <span class="date">{nice(p["date"])}</span>'
        f'<p>{html.escape(p["summary"])}</p></div>'
        for p in posts
    )
    tagline = f"<p>{html.escape(config.TAGLINE)}</p>\n" if config.TAGLINE else ""
    index = f"<h1>{html.escape(config.NAME)}</h1>\n{tagline}<h2>Writing</h2>\n{items}"
    (OUT / "index.html").write_text(page(config.NAME, index))

    (OUT / "about.html").write_text(page("About", (ROOT / "about.html").read_text()))

    rss_items = "\n".join(
        f"""<item><title>{html.escape(p["title"])}</title>
<link>{config.SITE_URL}/{p["slug"]}.html</link>
<guid>{config.SITE_URL}/{p["slug"]}.html</guid>
<pubDate>{format_datetime(p["date"].replace(tzinfo=timezone.utc))}</pubDate>
<description>{html.escape(p["summary"])}</description></item>"""
        for p in posts
    )
    (OUT / "feed.xml").write_text(f"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0"><channel>
<title>{html.escape(config.NAME)}</title>
<link>{config.SITE_URL}</link>
<description>Writing by {html.escape(config.NAME)}</description>
{rss_items}
</channel></rss>
""")
    (OUT / "CNAME").write_text("nsilswal.com\n")
    print(f"Built {len(posts)} post(s) into {OUT}")


if __name__ == "__main__":
    build()
