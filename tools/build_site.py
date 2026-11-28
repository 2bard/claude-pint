#!/usr/bin/env python3
"""Build the download website from manifest.json and site/index.html.

    python3 tools/build_site.py --version v1.2.0 --repo owner/claude-pint [--out _site]

Writes OUT/index.html, OUT/pint.gif (the pint draining, shown after the
tagline) and OUT/styles/<id>.gif (each style draining, shown beside its name).
Download links point at the assets of that release, which the release
workflow uploads.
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
PANEL_BACKGROUND = (0x2a, 0x25, 0x21)  # --panel, behind each style's name
# Drawn larger than they're shown, so they stay sharp on high-resolution screens.
TAGLINE_GIF_SCALE = 3
STYLE_GIF_SCALE = 2  # shown at text height, so smaller still
# Full (held), draining in 2% steps, then empty (held): (level, delay in 1/100 s).
TIMELINE = [(1.0, 120)] + [(pct / 100, 6) for pct in range(98, 0, -2)] + [(0.0, 150)]


def download_links(downloads, release_url):
    return "\n".join(
        f'    <a href="{release_url}/{html.escape(d["asset"])}">'
        f'<strong>{html.escape(d["os"])}</strong><span>{html.escape(d["detail"])}</span></a>'
        for d in downloads
    )


def style_list(styles):
    """Each style's name, after its animation (drawn at its own proportions)."""
    items = []
    for s in styles:
        icon = render_icons.STYLES[s["id"]]
        items.append(f'    <li><img src="styles/{s["id"]}.gif" width="{icon.W}" height="{icon.H}" alt="">'
                     f'{html.escape(s["name"])}</li>')
    return "\n".join(items)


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


def render_gifs(jobs):
    """Write a looping GIF of a style draining for each (path, style, scale,
    background). All the frames are drawn in one pool, as that's the slow part."""
    with Pool() as pool:
        frames = pool.starmap(render_icons.render, [(style, level, "dark", scale)
                                                    for _, style, scale, _ in jobs for level, _ in TIMELINE])
    for n, (path, _, _, background) in enumerate(jobs):
        icons = frames[n * len(TIMELINE):(n + 1) * len(TIMELINE)]
        gif.write_gif(path, [(gif.flatten(icon, background), delay) for icon, (_, delay) in zip(icons, TIMELINE)])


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
        styles=style_list(manifest["styles"]),
        kofi_url=f"https://ko-fi.com/{manifest['kofi']}",
        repo_url=repo_url,
        releases_url=f"{repo_url}/releases",
    )

    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "index.html"), "w") as f:
        f.write(page)
    os.makedirs(os.path.join(args.out, "styles"), exist_ok=True)
    jobs = [(os.path.join(args.out, "pint.gif"), "pint", TAGLINE_GIF_SCALE, PAGE_BACKGROUND)]
    jobs += [(os.path.join(args.out, "styles", f"{s['id']}.gif"), s["id"], STYLE_GIF_SCALE, PANEL_BACKGROUND)
             for s in manifest["styles"]]
    render_gifs(jobs)
    print("website written to", os.path.relpath(args.out, ROOT))


if __name__ == "__main__":
    main()
