#!/usr/bin/env python3
"""Build the release downloads listed under "downloads" in manifest.json.

    python3 tools/build.py [--version v1.2.0] [--os darwin windows linux] [--out dist]

Renders the icons first (skip with --skip-icons). The macOS app has to be
built on a Mac, because the tray library uses Cocoa through cgo; the Windows
and Linux builds are pure Go and cross-compile from anywhere.
"""
import argparse
import json
import os
import plistlib
import re
import subprocess
import sys
import tarfile
import tempfile
import zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
APP_NAME = "Claude Pint"
BINARY = "claude-pint"
BUNDLE_ID = "io.github.claude-pint"
# The oldest macOS the app runs on: the oldest the Go release supports (Go 1.27: 13).
MACOS_MIN = "13.0"


def go_build(goos, goarch, output, version):
    ldflags = f"-s -w -X main.version={version}"
    if goos == "windows":
        ldflags += " -H=windowsgui"  # a tray app, so no console window
    env = dict(os.environ, GOOS=goos, GOARCH=goarch, CGO_ENABLED="1" if goos == "darwin" else "0")
    if goos == "darwin":
        # Without this, the binary requires the macOS version it was built on.
        min_flag = f"-mmacosx-version-min={MACOS_MIN}"
        env.update(MACOSX_DEPLOYMENT_TARGET=MACOS_MIN, CGO_CFLAGS=min_flag, CGO_LDFLAGS=min_flag)
    subprocess.run(["go", "build", "-trimpath", "-ldflags", ldflags, "-o", output, "."],
                   cwd=ROOT, env=env, check=True)


def build_macos_app(target, version, work, out_path):
    """A universal Claude Pint.app (one binary for every arch), zipped."""
    slices = []
    for arch in target["goarch"]:
        path = os.path.join(work, f"{BINARY}-{arch}")
        go_build("darwin", arch, path, version)
        slices.append(path)

    app = os.path.join(work, APP_NAME + ".app")
    os.makedirs(os.path.join(app, "Contents", "MacOS"))
    binary = os.path.join(app, "Contents", "MacOS", BINARY)
    subprocess.run(["lipo", "-create", "-output", binary, *slices], check=True)
    check_macos_min(binary, target["goarch"])
    with open(os.path.join(app, "Contents", "Info.plist"), "wb") as f:
        plistlib.dump(info_plist(version), f)
    # Ad-hoc signature: Apple silicon won't run unsigned code. It isn't
    # notarised, so the first launch needs right-click > Open.
    subprocess.run(["codesign", "--force", "--deep", "--sign", "-", app], check=True)
    # No resource forks or extended attributes: other unzip tools would
    # extract them as "._" files and break the signature.
    subprocess.run(["ditto", "-c", "-k", "--norsrc", "--noextattr", "--keepParent", app, out_path], check=True)


def check_macos_min(binary, archs):
    """Fail if any slice needs a newer macOS than MACOS_MIN."""
    lipo_arch = {"amd64": "x86_64", "arm64": "arm64"}
    for arch in archs:
        load_commands = subprocess.run(["otool", "-arch", lipo_arch[arch], "-l", binary],
                                       check=True, capture_output=True, text=True).stdout
        found = re.search(r"LC_BUILD_VERSION.*?minos (\S+)", load_commands, re.S)
        if not found or found.group(1) != MACOS_MIN:
            sys.exit(f"{binary} ({arch}) needs macOS {found and found.group(1)}, want {MACOS_MIN}")


def info_plist(version):
    number = version.lstrip("v")
    return {
        "CFBundleName": APP_NAME,
        "CFBundleDisplayName": APP_NAME,
        "CFBundleIdentifier": BUNDLE_ID,
        "CFBundleExecutable": BINARY,
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": number,
        "CFBundleVersion": number,
        "LSMinimumSystemVersion": MACOS_MIN,
        "LSUIElement": True,  # menu bar only: no Dock icon
    }


def build_archive(target, version, work, out_path):
    """A single executable in a .zip (Windows) or .tar.gz (Linux)."""
    (arch,) = target["goarch"]
    name = BINARY + (".exe" if target["goos"] == "windows" else "")
    exe = os.path.join(work, name)
    go_build(target["goos"], arch, exe, version)
    if out_path.endswith(".zip"):
        with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(exe, name)
    else:
        with tarfile.open(out_path, "w:gz") as t:
            t.add(exe, name, filter=anonymous)  # keeps the executable bit


def anonymous(info):
    """Don't publish the build machine's user name in the archive."""
    info.uid = info.gid = 0
    info.uname = info.gname = ""
    return info


def main():
    host_targets = ["darwin", "windows", "linux"] if sys.platform == "darwin" else ["windows", "linux"]
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", default="dev")
    parser.add_argument("--os", nargs="+", default=host_targets, choices=["darwin", "windows", "linux"])
    parser.add_argument("--out", default=os.path.join(ROOT, "dist"))
    parser.add_argument("--skip-icons", action="store_true", help="the icons are already rendered")
    args = parser.parse_args()

    if not args.skip_icons:
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "render_icons.py")], check=True)

    with open(os.path.join(ROOT, "manifest.json")) as f:
        targets = [t for t in json.load(f)["downloads"] if t["goos"] in args.os]
    os.makedirs(args.out, exist_ok=True)
    for target in targets:
        out_path = os.path.join(args.out, target["asset"])
        with tempfile.TemporaryDirectory() as work:
            if target["goos"] == "darwin":
                build_macos_app(target, args.version, work, out_path)
            else:
                build_archive(target, args.version, work, out_path)
        print("built", os.path.relpath(out_path, ROOT))


if __name__ == "__main__":
    main()
