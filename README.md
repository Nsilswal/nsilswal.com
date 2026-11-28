# nsilswal.com

Plain HTML site. No dependencies beyond Python 3.

- New post: add `posts/YYYY-MM-DD-slug.html` (see the existing one for the format).
- New menu section: add `pages/name.html`, then add `"name"` to `PAGES` in `config.py`.
- Edit name and links: `config.py`.
- Build: `python3 build.py` → output in `site/`.
- Live preview while writing: `python3 dev.py` → http://localhost:8000 (rebuilds and reloads on save; shows `drafts/` too).
- Drafts: put unfinished posts in `drafts/`. They are never published. Move a file to `posts/` to publish it.
- Publish: `git push` (GitHub Actions builds and deploys).

## Email subscriptions

`subscribe/` is a small Flask service on Railway (project `nsilswal-subscribe`) with SQLite on a volume at `/data`.
It sends through Resend. After each deploy, the workflow calls `/notify`, and the service emails any post in `feed.xml` it has not sent before.
Deploy it with `cd subscribe && railway up`. The `NOTIFY_SECRET` GitHub secret must match the Railway variable.
