#!/usr/bin/env python3
"""Build the site into site/. Standard library only.

Posts are posts/<date>-<name>.html and pages are pages/<name>.html:

    title: Some Title
    date: 2026-11-28          (posts only)
    summary: One line.        (posts only, shown on the front page)
    ---
    <p>Body in plain HTML.</p>

Posts appear at /<name>.html. Pages listed in config.PAGES appear in the menu.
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
esc = html.escape


def read(path):
    head, _, body = path.read_text().partition("\n---\n")
    meta = {k.strip(): v.strip() for k, _, v in
            (line.partition(":") for line in head.splitlines() if ":" in line)}
    meta["body"] = body.strip()
    return meta


def menu(current):
    items = [("Writing", "/", "index")]
    for slug in config.PAGES:
        items.append((read(ROOT / "pages" / f"{slug}.html")["title"], f"/{slug}.html", slug))
    lis = "\n".join(
        f'<li><a href="{u}"{" class=current" if key == current else ""}>{esc(t)}</a></li>'
        for t, u, key in items
    )
    links = "\n".join(f'<li><a href="{esc(u)}">{esc(l)}</a></li>' for l, u in config.LINKS)
    return f"""<div id="menu">
<a class="title" href="/">{esc(config.NAME)}</a>
<ul>
{lis}
</ul>
<ul class="links">
{links}
<li><a href="/feed.xml">RSS</a></li>
</ul>
</div>"""


def page(title, body, current=None):
    full = config.NAME if title is None else f"{title} · {config.NAME}"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full)}</title>
<link rel="stylesheet" href="/style.css">
<link rel="alternate" type="application/rss+xml" title="{esc(config.NAME)}" href="/feed.xml">
</head>
<body>
{menu(current)}
<div id="content">
{body}
</div>
</body>
</html>
"""


def nice(d):
    return d.strftime("%B %-d, %Y")


def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(ROOT / "static", OUT)

    posts = []
    for path in (ROOT / "posts").glob("*.html"):
        p = read(path)
        p["slug"] = re.sub(r"^\d{4}-\d{2}-\d{2}-", "", path.stem)
        p["date"] = datetime.strptime(p["date"], "%Y-%m-%d")
        posts.append(p)
    posts.sort(key=lambda p: p["date"], reverse=True)

    for p in posts:
        body = (f'<h1>{esc(p["title"])}</h1>\n'
                f'<p class="date">{nice(p["date"])}</p>\n{p["body"]}')
        (OUT / f'{p["slug"]}.html').write_text(page(p["title"], body))

    items = "\n".join(
        f'<div class="post"><a href="/{p["slug"]}.html">{esc(p["title"])}</a>'
        f' <span class="date">{nice(p["date"])}</span>'
        f'<p>{esc(p.get("summary", ""))}</p></div>'
        for p in posts
    )
    tagline = f"<p>{esc(config.TAGLINE)}</p>\n" if config.TAGLINE else ""
    (OUT / "index.html").write_text(page(None, tagline + items, "index"))

    for slug in config.PAGES:
        pg = read(ROOT / "pages" / f"{slug}.html")
        body = f'<h1>{esc(pg["title"])}</h1>\n{pg["body"]}'
        (OUT / f"{slug}.html").write_text(page(pg["title"], body, slug))

    rss_items = "\n".join(
        f"""<item><title>{esc(p["title"])}</title>
<link>{config.SITE_URL}/{p["slug"]}.html</link>
<guid>{config.SITE_URL}/{p["slug"]}.html</guid>
<pubDate>{format_datetime(p["date"].replace(tzinfo=timezone.utc))}</pubDate>
<description>{esc(p.get("summary", ""))}</description></item>"""
        for p in posts
    )
    (OUT / "feed.xml").write_text(f"""<?xml version="1.0" encoding="utf-8"?>
<rss version="2.0"><channel>
<title>{esc(config.NAME)}</title>
<link>{config.SITE_URL}</link>
<description>Writing by {esc(config.NAME)}</description>
{rss_items}
</channel></rss>
""")
    (OUT / "CNAME").write_text("nsilswal.com\n")
    print(f"Built {len(posts)} post(s), {len(config.PAGES)} page(s) into {OUT}")


if __name__ == "__main__":
    build()
