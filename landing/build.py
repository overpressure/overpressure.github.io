# SPDX-License-Identifier: Unlicense
"""Build overpressure.org: page/, filled in with the newest app release and the state of each headset.

    uv run python -m landing --out _site

The data comes from GitHub's API (GH_TOKEN or GITHUB_TOKEN raise its rate limit), or with --data from a file: the
site.json an earlier build wrote, so the page builds without the network. Every build writes its data as
site.json next to the page; the Pages workflow deploys a scheduled build only when that differs from the live one.

The download buttons link to the release's files on GitHub, so the site itself stays small. While there is no
stable release, the page offers the newest beta and says so.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from string import Template
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Callable

ROOT = Path(__file__).resolve().parent.parent
#: The page: its templates (*.html, with $placeholders) and the files copied as they are.
PAGE = ROOT / "page"
#: The headsets the page lists, in its order.
HEADSETS = ROOT / "headsets.json"
#: What the build writes next to the page: the data it was filled in with.
DATA = "site.json"
API = "https://api.github.com"
APP = "overpressure/overpressure"
#: The documentation, and the package repositories for apt and dnf.
DOCS = "https://docs.overpressure.org"
PACKAGES = "https://packages.overpressure.org"
FAILED = 1


@dataclass(frozen=True)
class System:
    """A computer the app runs on, and the release file it downloads."""

    key: str  #: what page/download.js names the visitor's system
    name: str
    icon: str  #: its symbol in page/assets/icons.svg
    detail: str
    asset: str
    note: str  #: one line under its button (HTML)


SYSTEMS = (
    System(
        "windows",
        "Windows",
        "windows",
        "x86-64",
        "overpressure-app-windows-x86_64.setup.exe",
        "No administrator rights needed.",
    ),
    System(
        "macos",
        "macOS",
        "command",
        "Apple silicon",
        "overpressure-app-darwin-aarch64.dmg",
        "Not notarized: allow it once in Privacy &amp; Security.",
    ),
    System(
        "linux",
        "Linux",
        "terminal",
        "x86-64 AppImage",
        "overpressure-app-linux-x86_64.AppImage",
        "Needs your distribution's Android udev rules. With apt or dnf: "
        f'<a href="{PACKAGES}">packages.overpressure.org</a>.',
    ),
)


def github(token: str | None) -> Callable[[str], Any]:
    """Return a reader of GitHub's API, signed in with @p token when there is one."""

    def get(path: str) -> Any:  # noqa: ANN401  # JSON
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "overpressure.org-build",
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        request = urllib.request.Request(API + path, headers=headers)  # noqa: S310  # always https://api.github.com
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310  # the same
            return json.load(response)

    return get


def newest(releases: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Return the newest stable release, or while there is none the newest beta; drafts never."""
    published = [r for r in releases if not r.get("draft")]
    pool = [r for r in published if not r.get("prerelease")] or published
    return max(pool, key=lambda r: r["published_at"]) if pool else None


def version(tag: str) -> str:
    """Return a tag as the page writes it: 2026.12.0b0 is 2026.12.0 beta 0."""
    match = re.fullmatch(r"v?(\d+(?:\.\d+)*)b(\d+)", tag)
    return f"{match[1]} beta {match[2]}" if match else tag.removeprefix("v")


def release(found: dict[str, Any]) -> dict[str, Any]:
    """Return what the page shows of a release."""
    return {
        "tag": found["tag_name"],
        "version": version(found["tag_name"]),
        "beta": bool(found.get("prerelease")),
        "url": found["html_url"],
        "published": found["published_at"][:10],
    }


def collect(get: Callable[[str], Any], headsets: list[dict[str, Any]]) -> dict[str, Any]:
    """Read the newest app release and each headset's newest release from GitHub."""
    found = newest(get(f"/repos/{APP}/releases?per_page=100"))
    app = None
    if found:
        assets = {a["name"]: a for a in found.get("assets", [])}
        app = release(found) | {
            "downloads": {
                s.key: {"url": assets[s.asset]["browser_download_url"], "size": assets[s.asset]["size"]}
                for s in SYSTEMS
                if s.asset in assets
            }
        }
    listed = []
    for headset in headsets:
        own = newest(get(f"/repos/{headset['repository']}/releases?per_page=100"))
        listed.append(headset | {"release": release(own) if own else None})
    return {"app": app, "headsets": listed}


def size(count: int) -> str:
    """Return a file size in megabytes, as a download button says it."""
    return f"{max(1, round(count / 1_000_000))} MB"


def icon(name: str) -> str:
    """Return one of page/assets/icons.svg's icons, drawn in the text's colour."""
    return f'<svg class="i" aria-hidden="true"><use href="assets/icons.svg#{name}"/></svg>'


def downloads(app: dict[str, Any] | None) -> str:
    """Return the download tiles: one per system, a note where this release has no file for it."""
    items = []
    for system in SYSTEMS:
        file = (app or {}).get("downloads", {}).get(system.key)
        head = (
            f'<div class="os">{icon(system.icon)}</div>'
            f'<h3>{system.name}</h3><p class="detail">{html.escape(system.detail)}</p>'
        )
        if file:
            items.append(
                f'<li class="system" data-os="{system.key}" data-name="{system.name}">{head}'
                f'<a class="button" href="{html.escape(file["url"])}" download>{icon("download")}'
                f"Download <span>{size(file['size'])}</span></a>"
                f'<p class="note">{system.note}</p></li>'
            )
        else:
            items.append(
                f'<li class="system missing" data-os="{system.key}" data-name="{system.name}">{head}'
                '<p class="note">Not in this release.</p></li>'
            )
    return "\n".join(items)


def release_badge(app: dict[str, Any] | None) -> str:
    """Return the badge above the title: the release the buttons download, and whether it is a beta."""
    if not app:
        return '<span class="badge">No release yet</span>'
    kind = "Beta" if app["beta"] else "Stable"
    return (
        f'<a class="badge" href="{html.escape(app["url"])}"><span class="dot"></span>{kind} '
        f"<b>{html.escape(app['version'])}</b>{icon('right')}</a>"
    )


def headset_cards(headsets: list[dict[str, Any]]) -> str:
    """Return the headsets' tiles: the drawing, the name, whether it installs, what runs."""
    cards = []
    for headset in headsets:
        own = headset["release"]
        if own:
            status = f'<span class="pill good">{icon("check")}Installs</span>'
        else:
            status = '<span class="pill warn">In development</span>'
        runs = "".join(f"<li>{html.escape(item)}</li>" for item in headset.get("runs", []))
        codename = html.escape(headset["codename"])
        cards.append(
            f'<li class="headset"><a href="https://github.com/{html.escape(headset["repository"])}#readme">'
            f'<img src="assets/headsets/{codename}.svg" alt="" width="72" height="72">'
            f'<div class="who"><h3>{html.escape(headset["name"])}</h3>'
            f'<p class="detail">{html.escape(headset["soc"])} · {headset["year"]}</p>{status}</div>'
            f'<svg class="i go" aria-hidden="true"><use href="assets/icons.svg#right"/></svg></a>'
            + (f'<ul class="runs">{runs}</ul>' if runs else "")
            + "</li>"
        )
    return "\n".join(cards)


def render(data: dict[str, Any], out: Path) -> None:
    """Write the page filled in with @p data, and the data itself, into @p out (emptied first)."""
    app = data["app"]
    fields = {
        "docs": DOCS,
        "downloads": downloads(app),
        "release_badge": release_badge(app),
        "release_url": html.escape(app["url"]) if app else f"https://github.com/{APP}/releases",
        "headsets": headset_cards(data["headsets"]),
    }
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(PAGE, out, ignore=shutil.ignore_patterns("*.html"))
    for template in PAGE.glob("*.html"):
        text = Template(template.read_text(encoding="utf-8")).substitute(fields)
        (out / template.name).write_text(text, encoding="utf-8", newline="\n")
    (out / DATA).write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def main(
    argv: list[str] | None = None,
    *,
    get: Callable[[str], Any] | None = None,
    headsets: list[dict[str, Any]] | None = None,
) -> int:
    """Build the site; @p get and @p headsets are the tests' way in."""
    parser = argparse.ArgumentParser(prog="python -m landing", description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, default=ROOT / "_site", metavar="DIR", help="where (default: _site)")
    parser.add_argument("--data", type=Path, metavar="FILE", help="build from this site.json, not from GitHub")
    args = parser.parse_args(argv)
    try:
        if args.data:
            data = json.loads(args.data.read_text(encoding="utf-8"))
        else:
            if headsets is None:
                headsets = json.loads(HEADSETS.read_text(encoding="utf-8"))
            token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
            data = collect(get or github(token), headsets)
    except (OSError, urllib.error.URLError, json.JSONDecodeError, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return FAILED
    render(data, args.out)
    app = data["app"]
    print(f"{args.out}: {app['version'] if app else 'no release'}, {len(data['headsets'])} headsets")
    return 0
