import unittest
from nexus import clean, span


class Tests(unittest.TestCase):
    def test_ranges(self):
        self.assertEqual(span(None, 0), (0, 0))
        self.assertEqual(span("bytes=1-4", 8), (1, 5))
        self.assertEqual(span("bytes=2-", 8), (2, 8))
        self.assertEqual(span("bytes=-4", 8), (4, 8))
        self.assertEqual(span("bytes=2-99", 8), (2, 8))

    def test_invalid(self):
        for header in ["bytes=1-0", "bytes=10-", "bytes=-", "bytes=0-1,2-3"]:
            with self.assertRaises(ValueError):
                span(header, 8)

    def test_names(self):
        for name in ["../file", "NUL.txt", "a:b", "..", "C:\\myfile"]:
            self.assertNotRegex(clean(name), r"[/\\:]|^NUL|^\.")
