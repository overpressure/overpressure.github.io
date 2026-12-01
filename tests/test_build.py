# SPDX-License-Identifier: Unlicense
"""The page offers the newest stable release (a beta only while there is none), each system's file, each headset."""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from typing import Any

from landing import build

HEADSETS = [
    {
        "codename": "phoenix",
        "name": "PICO 4",
        "year": 2022,
        "soc": "Snapdragon XR2",
        "repository": "overpressure/phoenix",
        "runs": ["Sound <and> more"],
    },
    {
        "codename": "hollywood",
        "name": "Meta Quest 2",
        "year": 2020,
        "soc": "Snapdragon XR2",
        "repository": "overpressure/hollywood",
        "runs": [],
    },
]


def made(tag: str, published: str, *, beta: bool = False, draft: bool = False, files: tuple[str, ...] = ()) -> dict:
    """Return a release as GitHub's API lists it."""
    return {
        "tag_name": tag,
        "prerelease": beta,
        "draft": draft,
        "published_at": f"{published}T12:00:00Z",
        "html_url": f"https://github.com/overpressure/overpressure/releases/tag/{tag}",
        "assets": [
            {"name": name, "size": 17_572_771, "browser_download_url": f"https://example.invalid/{tag}/{name}"}
            for name in files
        ],
    }


ALL = tuple(s.asset for s in build.SYSTEMS)


class Fake:
    """GitHub's releases of each repository, as the tests set them."""

    def __init__(self, releases: dict[str, list[dict[str, Any]]]) -> None:
        self.releases = releases

    def __call__(self, path: str) -> Any:  # noqa: ANN401  # JSON
        repository = path.removeprefix("/repos/").split("/releases")[0]
        return self.releases.get(repository, [])


class NewestTests(unittest.TestCase):
    def test_a_stable_release_wins_over_a_newer_beta(self):
        found = build.newest([made("2026.12.0", "2026-12-01"), made("2027.1.0b0", "2027-01-02", beta=True)])
        self.assertEqual(found and found["tag_name"], "2026.12.0")

    def test_the_newest_beta_while_there_is_no_stable_release(self):
        found = build.newest(
            [made("2026.11.0b1", "2026-11-24", beta=True), made("2026.12.0b0", "2026-12-01", beta=True)]
        )
        self.assertEqual(found and found["tag_name"], "2026.12.0b0")

    def test_never_a_draft_and_none_without_releases(self):
        self.assertIsNone(build.newest([made("2026.12.0", "2026-12-01", draft=True)]))
        self.assertIsNone(build.newest([]))

    def test_versions_as_the_page_writes_them(self):
        self.assertEqual(build.version("2026.12.0b0"), "2026.12.0 beta 0")
        self.assertEqual(build.version("2026.12.0"), "2026.12.0")
        self.assertEqual(build.version("v1.0-beta.4"), "1.0-beta.4")


class PageTests(unittest.TestCase):
    def build(self, fake: Fake) -> tuple[str, dict[str, Any]]:
        out = Path(self.enterContext(tempfile.TemporaryDirectory())) / "_site"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(build.main(["--out", str(out)], get=fake, headsets=HEADSETS), 0)
        page = (out / "index.html").read_text(encoding="utf-8")
        self.assertTrue((out / "style.css").is_file())
        self.assertTrue((out / "assets" / "headsets" / "phoenix.svg").is_file())
        return page, json.loads((out / build.DATA).read_text(encoding="utf-8"))

    def test_each_system_downloads_its_file_from_the_release(self):
        fake = Fake({build.APP: [made("2026.12.0b0", "2026-12-01", beta=True, files=ALL)]})
        page, data = self.build(fake)
        for system in build.SYSTEMS:
            self.assertIn(f"https://example.invalid/2026.12.0b0/{system.asset}", page)
        self.assertIn("Beta <b>2026.12.0 beta 0</b>", page)
        self.assertIn("18 MB", page)
        self.assertNotIn("$", page.replace("$$", ""))  # every placeholder filled
        self.assertEqual(data["app"]["tag"], "2026.12.0b0")

    def test_a_system_the_release_has_no_file_for_says_so(self):
        fake = Fake({build.APP: [made("2026.12.0", "2026-12-01", files=ALL[:1])]})
        page, _data = self.build(fake)
        self.assertIn('class="system missing" data-os="macos"', page)
        self.assertIn("Stable <b>2026.12.0</b>", page)

    def test_headsets_install_once_they_have_a_release(self):
        fake = Fake({"overpressure/phoenix": [made("2026.12.0b0", "2026-12-01", beta=True)]})
        page, _data = self.build(fake)
        self.assertIn("Installs</span>", page)
        self.assertIn("In development", page)
        self.assertIn("<li>Sound &lt;and&gt; more</li>", page)  # text from the settings is escaped
        self.assertIn("No release yet", page)

    def test_the_written_data_rebuilds_the_same_page_offline(self):
        fake = Fake({build.APP: [made("2026.12.0b0", "2026-12-01", beta=True, files=ALL)]})
        page, data = self.build(fake)
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (folder / "site.json").write_text(json.dumps(data), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(build.main(["--data", str(folder / "site.json"), "--out", str(folder / "out")]), 0)
        self.assertEqual((folder / "out" / "index.html").read_text(encoding="utf-8"), page)

    def test_github_unreachable_fails_and_writes_nothing(self):
        def down(_path: str) -> Any:  # noqa: ANN401  # JSON
            message = "no network"
            raise urllib.error.URLError(message)

        out = Path(self.enterContext(tempfile.TemporaryDirectory())) / "_site"
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(build.main(["--out", str(out)], get=down, headsets=HEADSETS), build.FAILED)
        self.assertIn("no network", err.getvalue())
        self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
