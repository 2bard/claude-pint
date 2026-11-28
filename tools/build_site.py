#!/usr/bin/env python3
"""Build the download website from manifest.json and site/index.html.

    python3 tools/build_site.py --version v1.2.0 --repo owner/claude-pint [--out _site]

Writes OUT/index.html plus a preview image per style. Download links point at
the assets of that release, which the release workflow uploads.
"""
import argparse
import html
import json
import os
import string

import render_icons

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
KOFI_PLACEHOLDER = "your-kofi-username"


def download_links(downloads, release_url):
    return "\n".join(
        f'    <a href="{release_url}/{html.escape(d["asset"])}">'
        f'<strong>{html.escape(d["os"])}</strong><span>{html.escape(d["detail"])}</span></a>'
        for d in downloads
    )


def style_rows(styles):
    return "\n".join(
        f'    <div class="style"><img src="styles/{s["id"]}.png" alt="{html.escape(s["name"])} going down">'
        f'<div><strong>{html.escape(s["name"])}</strong><p>{html.escape(s["description"])}</p></div></div>'
        for s in styles
    )


def render_style_previews(styles, out):
    os.makedirs(os.path.join(out, "styles"), exist_ok=True)
    for s in styles:
        render_icons.preview(os.path.join(out, "styles", s["id"] + ".png"), [s["id"]],
                             themes=("dark",), levels=(100, 60, 25, 0))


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

    repo_url = f"https://github.com/{args.repo}"
    page = template.substitute(
        name=html.escape(manifest["name"]),
        tagline=html.escape(manifest["tagline"]),
        version=html.escape(args.version),
        downloads=download_links(manifest["downloads"], f"{repo_url}/releases/download/{args.version}"),
        styles=style_rows(manifest["styles"]),
        kofi_url=f"https://ko-fi.com/{manifest['kofi']}",
        repo_url=repo_url,
        releases_url=f"{repo_url}/releases",
    )

    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "index.html"), "w") as f:
        f.write(page)
    render_style_previews(manifest["styles"], args.out)
    print("website written to", os.path.relpath(args.out, ROOT))


if __name__ == "__main__":
    main()
