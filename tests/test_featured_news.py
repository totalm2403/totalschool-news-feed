#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""대표뉴스 지정 규격 오프라인 테스트.

실행: python -m unittest discover -s tests -p "test_featured_news.py" -v
"""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build_homepage_news as b  # noqa: E402


def base():
    return {
        "updated_at": "2026-12-20T08:00:00+09:00",
        "version": 1,
        "total": 2,
        "counts": {"safety": 2},
        "articles": [
            {"id": "a1", "category": "safety", "title": "첫번째 기사", "published_at": "2026-12-20"},
            {"id": "a2", "category": "safety", "title": "두번째 기사", "published_at": "2026-12-19"},
        ],
        "featured_article_id": None,
    }


class TestFeaturedNews(unittest.TestCase):
    def test_auto_first_when_none(self):
        f = base()
        b.apply_featured(f, {}, None)
        self.assertEqual(f["featured_article_id"], "a1")
        self.assertEqual(f["featured"]["source"], "auto")

    def test_manual_article_id(self):
        f = base()
        b.apply_featured(f, {"article_id": "a2", "designated_by": "대표"}, None)
        self.assertEqual(f["featured_article_id"], "a2")
        self.assertEqual(f["featured"]["source"], "manual")
        self.assertTrue(next(a for a in f["articles"] if a["id"] == "a2").get("featured"))

    def test_manual_by_title(self):
        f = base()
        b.apply_featured(f, {"title": "두번째 기사"}, None)
        self.assertEqual(f["featured_article_id"], "a2")

    def test_unchanged_keeps_previous(self):
        f = base()
        f["featured_article_id"] = "a2"
        prev = copy.deepcopy(base())
        prev["featured_article_id"] = "a2"
        b.apply_featured(f, {}, prev)
        self.assertEqual(f["featured_article_id"], "a2")
        self.assertEqual(f["featured"]["source"], "preserved")

    def test_missing_designation_keeps_previous_and_reports(self):
        f = base()
        f["featured_article_id"] = "a1"
        prev = copy.deepcopy(base())
        prev["featured_article_id"] = "a1"
        b.apply_featured(f, {"article_id": "zzz"}, prev)
        self.assertEqual(f["featured_article_id"], "a1")
        self.assertTrue(f["featured"]["designation_error"])

    def test_previous_article_preserved_when_designated(self):
        f = base()
        prev = {
            "articles": [{"id": "old", "category": "safety", "title": "이전 대표", "published_at": "2026-12-01"}],
            "featured_article_id": "old",
        }
        b.apply_featured(f, {"article_id": "old"}, prev)
        self.assertEqual(f["featured_article_id"], "old")
        self.assertEqual(f["total"], 3)
        self.assertEqual(f["counts"]["safety"], 3)

    def test_change_designation_clears_previous_flag(self):
        f = base()
        b.apply_featured(f, {"article_id": "a1"}, None)
        b.apply_featured(f, {"article_id": "a2"}, f)
        self.assertEqual(f["featured_article_id"], "a2")
        self.assertFalse(next(a for a in f["articles"] if a["id"] == "a1").get("featured", False))
        self.assertTrue(next(a for a in f["articles"] if a["id"] == "a2").get("featured"))

    def test_feed_status_failure_preserves_last_success(self):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            b.update_feed_status(out, status="success", feeds={"cert": {"total": 1}})
            first = json.loads((out / "status.json").read_text(encoding="utf-8"))
            b.update_feed_status(out, status="failed", error="RuntimeError: network down")
            second = json.loads((out / "status.json").read_text(encoding="utf-8"))
            self.assertEqual(second["status"], "failed")
            self.assertIn("network down", second["last_error"])
            self.assertEqual(second["last_success_at"], first["last_success_at"])
            self.assertEqual(second["feeds"], {"cert": {"total": 1}})


if __name__ == "__main__":
    unittest.main(verbosity=2)
