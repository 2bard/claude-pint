#!/usr/bin/env python3
"""Build the download website from manifest.json and site/index.html.

    python3 tools/build_site.py --version v1.2.0 --repo owner/claude-pint [--out _site]

Writes OUT/index.html and OUT/pint.gif (the pint draining, shown after the
tagline). Download links point at the assets of that release, which the
release workflow uploads.
"""
import argparse
import html
import json
import os
import re
import string
from multiprocessing import Pool

import gif
import render_icons

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
KOFI_PLACEHOLDER = "your-kofi-username"
PAGE_BACKGROUND = (0x1d, 0x1a, 0x17)  # --bg in site/index.html
# Drawn at 3x and shown at 1x, so it stays sharp on high-resolution screens.
GIF_SCALE = 3


def download_links(downloads, release_url):
    return "\n".join(
        f'    <a href="{release_url}/{html.escape(d["asset"])}">'
        f'<strong>{html.escape(d["os"])}</strong><span>{html.escape(d["detail"])}</span></a>'
        for d in downloads
    )


def style_names(styles):
    return "\n".join(f"    <li>{html.escape(s['name'])}</li>" for s in styles)


def analytics(gtm_id):
    """Google Tag Manager's snippets for <head> and the top of <body>, or
    empty strings when no container ID is set."""
    if not gtm_id:
        return "", ""
    if not re.fullmatch(r"GTM-[A-Z0-9]+", gtm_id):
        raise ValueError(f"not a Tag Manager container ID: {gtm_id!r}")
    head = f"""  <!-- Google Tag Manager -->
  <script>(function(w,d,s,l,i){{w[l]=w[l]||[];w[l].push({{'gtm.start':
  new Date().getTime(),event:'gtm.js'}});var f=d.getElementsByTagName(s)[0],
  j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';j.async=true;j.src=
  'https://www.googletagmanager.com/gtm.js?id='+i+dl;f.parentNode.insertBefore(j,f);
  }})(window,document,'script','dataLayer','{gtm_id}');</script>
  <!-- End Google Tag Manager -->"""
    body = (f'<noscript><iframe src="https://www.googletagmanager.com/ns.html?id={gtm_id}" '
            'height="0" width="0" style="display:none;visibility:hidden"></iframe></noscript>')
    return head, body


def render_pint_gif(path):
    """Full pint (held), draining in 2% steps, then empty (held), looping."""
    timeline = [(1.0, 120)] + [(pct / 100, 6) for pct in range(98, 0, -2)] + [(0.0, 150)]
    with Pool() as pool:
        icons = pool.starmap(render_icons.render, [("pint", level, "dark", GIF_SCALE) for level, _ in timeline])
    frames = [(gif.flatten(icon, PAGE_BACKGROUND), delay) for icon, (_, delay) in zip(icons, timeline)]
    gif.write_gif(path, frames)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", required=True, help="release tag to link to, e.g. v1.2.0")
    parser.add_argument("--repo", required=True, help="GitHub owner/name")
    parser.add_argument("--out", default=os.path.join(ROOT, "_site"))
    args = parser.parse_args()

    with open(os.path.join(ROOT, "manifest.json")) as f:
        manifest = json.load(f)
    with open(os.path.join(ROOT, "site", "index.html")) as f:
        template = string.Template(f.read())

    if manifest["kofi"] == KOFI_PLACEHOLDER:
        print(f"warning: set your Ko-fi username in manifest.json (it is still {KOFI_PLACEHOLDER!r})")

    pint = render_icons.STYLES["pint"]
    repo_url = f"https://github.com/{args.repo}"
    analytics_head, analytics_body = analytics(manifest.get("gtm", ""))
    page = template.substitute(
        analytics_head=analytics_head,
        analytics_body=analytics_body,
        name=html.escape(manifest["name"]),
        tagline=html.escape(manifest["tagline"]),
        gif_width=pint.W,
        gif_height=pint.H,
        version=html.escape(args.version),
        downloads=download_links(manifest["downloads"], f"{repo_url}/releases/download/{args.version}"),
        styles=style_names(manifest["styles"]),
        kofi_url=f"https://ko-fi.com/{manifest['kofi']}",
        repo_url=repo_url,
        releases_url=f"{repo_url}/releases",
    )

    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "index.html"), "w") as f:
        f.write(page)
    render_pint_gif(os.path.join(args.out, "pint.gif"))
    print("website written to", os.path.relpath(args.out, ROOT))


if __name__ == "__main__":
    main()
