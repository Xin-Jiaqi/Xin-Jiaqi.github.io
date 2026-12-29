"""Offline regressions for cached sync, pagination and literal article titles."""
import datetime
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import inject_site
import sync_zhihu


START = inject_site.NOTES_START_MARKER
END = inject_site.NOTES_END_MARKER


class SyncTests(unittest.TestCase):
    def test_cache_without_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = {"cache_version": sync_zhihu.CACHE_VERSION,
                     "fetched_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                     "items": [{"Title": "Test", "Url": "https://www.zhihu.com/answer/1",
                                "ContentType": "answer", "CreatedAt": 1700000000}]}
            (root / "zhihu_contents_all.json").write_text(json.dumps(cache))
            cmd = [sys.executable, str(ROOT / "src/sync_zhihu.py"), "--cli", str(root / "absent"),
                   "--cache-dir", tmp, "--output-dir", tmp]
            subprocess.run(cmd, check=True, capture_output=True)
            data = json.loads((root / "zhihu-data.json").read_text())
            self.assertEqual(data["total"], 1)
            saved = root / "zhihu-data.json"
            subprocess.run(cmd + ["--from-json", str(saved), "--no-cache"], check=True, capture_output=True)
            self.assertEqual(json.loads(saved.read_text()), data)

    def test_literal_formula_and_repeat(self):
        fragment = START + r"\alpha + \1" + END
        old = START + "old" + END + "\nfooter"
        new, replaced = inject_site.inject(old, fragment)
        self.assertTrue(replaced)
        self.assertIn(fragment, new)
        self.assertEqual(inject_site.inject(new, fragment)[0], new)

    def test_bad_pagination_does_not_publish_a_partial_result(self):
        for paging in [{"IsEnd": False, "NextOffset": 0}, {"IsEnd": False},
                       {"IsEnd": True, "Totals": 3}]:
            with self.subTest(paging=paging):
                page = {"Data": {"Items": [{"Title": "First"}], "Paging": paging}}
                with patch.object(sync_zhihu, "run_cli", side_effect=[page]) as call:
                    with self.assertRaises(ValueError):
                        sync_zhihu.fetch_all("unused", "all")
                    self.assertEqual(call.call_count, 1)

    def test_multiple_pages(self):
        pages = [{"Data": {"Items": [1], "Paging": {"IsEnd": False, "NextOffset": "1", "Totals": 2}}},
                 {"Data": {"Items": [2], "Paging": {"IsEnd": True, "Totals": 2}}}]
        with patch.object(sync_zhihu, "run_cli", side_effect=pages):
            self.assertEqual(sync_zhihu.fetch_all("unused", "all"), [1, 2])
