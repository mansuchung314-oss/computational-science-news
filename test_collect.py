"""Offline regression tests. Run with python -m unittest."""

import json
import unittest
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import collect as c
import build


NOW = datetime(2026, 12, 30, 6, tzinfo=timezone.utc)
TODAY = NOW.date()
DOI = "https://doi.org/10.1038/s12345-026-00001-x"
RDF = b"""<rdf:RDF xmlns:rdf="urn:rdf" xmlns:dc="urn:dc" xmlns="urn:rss">
 <item><title>Ocean circulation in a warming climate</title>
 <dc:date>2026-12-29T12:00:00Z</dc:date>
 <link>https://www.nature.com/articles/s12345-026-00001-x?utm_source=news</link>
 <description><![CDATA[<b>Numerical simulations</b> reveal ...]]></description></item>
</rdf:RDF>"""
ATOM = b"""<feed xmlns="urn:atom"><entry>
 <title>Direct numerical simulations of turbulent jets</title>
 <link rel="alternate" href="https://physics.aps.org/articles/v19/s101"/>
 <link rel="self" href="https://feeds.aps.org/rss/recent/physics.xml"/>
 <updated>2026-12-30T04:00:00Z</updated></entry></feed>"""
RSS = b"""<rss><channel><item><title>AI forecasts tropical cyclones</title>
 <pubDate>Wed, 30 Dec 2026 09:30:00 GMT</pubDate>
 <link>https://news.mit.edu/2026/story</link></item>
 <item><title>Bad data</title><pubDate>bad</pubDate><link>bad</link></item>
</channel></rss>"""
WORKS = json.dumps({"message": {"items": [
    {"DOI": "10.1038/s12345-026-00001-x", "title": ["Ocean circulation in a warming climate"],
     "abstract": "Results from several climate models", "published-online": {"date-parts": [[2026, 12, 29]]}},
    {"DOI": "missing fields"}]}})


class FeedTest(unittest.TestCase):
    def test_xml_formats_and_no_abstract_republication(self):
        item, = c.select("Nature", c.rss(RDF), TODAY)
        self.assertEqual((item["url"], item["topic"]), (DOI, "climate"))
        self.assertNotIn("reveal", json.dumps(item))
        item, = c.select("APS Physics", c.rss(ATOM), TODAY)
        self.assertEqual((item["kind"], item["topic"], item["method"]), ("news", "fluids", "CFD"))
        self.assertTrue(item["url"].endswith("v19/s101"))
        item, = c.select("MIT News", c.rss(RSS), TODAY)
        self.assertEqual((item["topic"], item["date"]), ("weather", "2026-12-30"))

    def test_two_independent_gates_and_exclusions(self):
        def matches(title, day="2026-12-28"):
            return c.select("Science", [(title, "", DOI, day, "")], TODAY)
        for title in ("Climate policy", "Prediction of black hole spin", "A machine learning model",
                      "Clinical simulations of blood fluids in patients", "Correction to a climate model"):
            self.assertFalse(matches(title), title)
        self.assertFalse(matches("New climate models", "2027-01-02"))
        self.assertFalse(matches("New climate models", "2025-01-02"))
        for topic, title in {
            "aero": "Machine learning for drone flight control",
            "chemistry": "Molecular dynamics of catalysts",
            "physics": "Monte Carlo study of phase transitions",
            "space": "Supercomputer simulations of black holes",
        }.items():
            self.assertEqual(matches(title)[0]["topic"], topic)

    def test_no_department_or_ai_footprint_false_positives(self):
        def items(title, body):
            return c.select("MIT News", [(title, body, DOI, "2026-12-25", "")], TODAY)
        self.assertFalse(items("New machine learning system", "Department of Aeronautics and Astronautics"))
        self.assertFalse(items("Data centers change air quality", "Machine learning uses energy. " + "Astronomy"))
        self.assertFalse(items("Learning the language of machine learning", "A complex system"))
        self.assertTrue(items("Neural networks for rain forecasts", "")[0]["featured"])
        self.assertTrue(items("New algorithms for chemistry", "A molecular dynamics simulation"))

    def test_urls(self):
        self.assertFalse(c.canonical("https://nature.com.example.com/news"))
        self.assertFalse(c.canonical("javascript:alert(1)"))
        self.assertEqual(c.canonical("http://www.science.org/doi/full/10.1126/ABC?x=1"),
                         "https://doi.org/10.1126/abc")
        self.assertEqual(c.canonical(DOI), DOI)

    def test_real_archive_preserved(self):
        curated = json.loads(Path("curated.json").read_text(encoding="utf-8-sig"))
        board = c.build(curated, {}, {}, NOW)
        self.assertEqual([item["title"] for item in board["items"]], [item["title"] for item in curated])
        self.assertIsNone(board["checked"])
        self.assertTrue(all(item["curated"] for item in board["items"]))

    def test_feed_ids_dates_and_featured_selection(self):
        curated = json.loads(Path("curated.json").read_text(encoding="utf-8-sig"))
        board = c.build(curated, {}, {"Nature": []}, NOW)
        build.validate(board)
        for featured in (True, False):
            body = build.render_feed(board, build.DEFAULT_URL, featured)
            items = ET.fromstring(body).findall("channel/item")
            expected = {row["url"] for row in board["items"] if not featured or row["featured"]}
            self.assertEqual(expected, {item.findtext("guid") for item in items})
            for item in items:
                self.assertEqual(item.findtext("guid"), item.findtext("link"))
                self.assertTrue(item.findtext("pubDate").endswith("GMT"))
        board["items"][0]["featured"] = "false"
        with self.assertRaises(ValueError):
            build.validate(board)

    @patch("collect.time.sleep")
    def test_crossref_fallback_and_outage(self, _sleep):
        def fetch(url):
            if url.startswith("https://api.crossref.org/journals/1476-4687/"):
                return WORKS
            raise TimeoutError()
        with patch("collect.fetch", side_effect=fetch), patch("builtins.print"):
            found = c.collect(TODAY)
        self.assertEqual(list(found), ["Nature"])
        previous = c.build([], {}, found, NOW)
        self.assertTrue(previous["checked"])
        self.assertEqual(previous["items"][0]["url"], DOI)
        outage = c.build([], previous, {}, NOW)
        self.assertEqual(outage["items"], previous["items"])
        self.assertEqual(outage["checked"], previous["checked"])
        self.assertFalse(any(s["ok"] for s in outage["sources"]))
        curated = [{**found["Nature"][0], "title": "해양 순환"}]
        merged = c.build(curated, previous, {"Nature": c.select("Nature", c.rss(RDF), TODAY)}, NOW)
        self.assertEqual(len(merged["items"]), 1)
        self.assertTrue(merged["items"][0]["curated"])
        self.assertEqual(merged["items"][0]["title"], "해양 순환")


if __name__ == "__main__":
    unittest.main()
