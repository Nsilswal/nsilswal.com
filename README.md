# nsilswal.com

Plain HTML site. No dependencies beyond Python 3.

- New post: add `posts/YYYY-MM-DD-slug.html` (see the existing one for the format).
- Edit name and links: `config.py`. Edit the about page: `about.html`.
- Build: `python3 build.py` → output in `site/`.
- Preview: `python3 -m http.server -d site 8000` → http://localhost:8000
