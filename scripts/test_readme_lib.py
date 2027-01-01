import json
import os
import tempfile
import unittest
from unittest import mock

import build_site
import readme_lib


class ArchiveLinkTest(unittest.TestCase):
    def test_relative_links_are_rebased_and_others_untouched(self):
        line = "[a](./web/a.md) [b](vuln_pocs/b.md) [c](../c.md) [d](https://x/d) [e](#e)"
        self.assertEqual(
            readme_lib._to_archive_links(line),
            "[a](../web/a.md) [b](../vuln_pocs/b.md) [c](../../c.md) [d](https://x/d) [e](#e)",
        )


class SiteEscapingTest(unittest.TestCase):
    def test_untrusted_titles_are_escaped_in_static_pages(self):
        entry = {"section": "web", "type": "external", "url": 'https://x/?a="><b>',
                 "title": "<script>alert(1)</script>"}
        with tempfile.TemporaryDirectory() as tmp:
            index = os.path.join(tmp, "index.json")
            with open(index, "w", encoding="utf-8") as f:
                json.dump({"total": 1, "entries": [entry]}, f)
            out = os.path.join(tmp, "site")
            with mock.patch.object(readme_lib, "INDEX_PATH", index):
                build_site.build(out)
            for name in ("index.html", os.path.join("s", "web-1.html")):
                with open(os.path.join(out, name), encoding="utf-8") as f:
                    page = f.read()
                self.assertIn("&lt;script&gt;alert", page)
                self.assertNotIn("<script>alert", page)
                self.assertNotIn('"><b>', page)


if __name__ == "__main__":
    unittest.main()
