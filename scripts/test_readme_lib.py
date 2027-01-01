import unittest

import readme_lib


class ArchiveLinkTest(unittest.TestCase):
    def test_relative_links_are_rebased_and_others_untouched(self):
        line = "[a](./web/a.md) [b](vuln_pocs/b.md) [c](../c.md) [d](https://x/d) [e](#e)"
        self.assertEqual(
            readme_lib._to_archive_links(line),
            "[a](../web/a.md) [b](../vuln_pocs/b.md) [c](../../c.md) [d](https://x/d) [e](#e)",
        )


if __name__ == "__main__":
    unittest.main()
