"""The book's includes and links resolve, and every experiment is in it."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "doc"
FRONT = {"SUMMARY.md", "introduction.md", "licenses.md"}


def pages():
    return {p.name: p.read_text() for p in sorted(DOCS.glob("*.md"))}


def prose(text):
    return re.sub(r"`[^`\n]*`", "", re.sub(r"^```.*?^```", "", text, flags=re.M | re.S))


class BookTest(unittest.TestCase):
    def test_includes_exist_and_are_not_empty(self):
        for name, text in pages().items():
            for target in re.findall(r"\{\{#include (.+?)\}\}", text):
                with self.subTest(page=name, include=target):
                    self.assertTrue((DOCS / target).is_file())
                    self.assertTrue((DOCS / target).read_text().strip(), "empty")

    def test_every_output_is_in_the_book(self):
        book = "".join(pages().values())
        for out in (ROOT / "lab" / "out").glob("*.txt"):
            with self.subTest(output=out.name):
                self.assertIn(f"{{{{#include ../lab/out/{out.name}}}}}", book)

    def test_links_resolve(self):
        for name, text in pages().items():
            for target in re.findall(r"\]\(([^)\s]+)\)", prose(text)):
                if not re.match(r"[a-z]+:", target):
                    with self.subTest(page=name, link=target):
                        self.assertIn(target.partition("#")[0] or name, pages())

    def test_every_page_is_in_the_summary(self):
        summary = pages()["SUMMARY.md"]
        for name in pages():
            if name != "SUMMARY.md":
                with self.subTest(page=name):
                    self.assertIn(f"]({name})", summary)

    def test_every_chapter_has_the_same_shape(self):
        for name, text in pages().items():
            if name not in FRONT:
                for heading in ("The experiment", "What it still misses", "Change one thing"):
                    with self.subTest(page=name, heading=heading):
                        self.assertIn(f"\n## {heading}\n", text)


if __name__ == "__main__":
    unittest.main()
