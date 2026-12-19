import unittest
from scripts import build_timelines as build


class PublicationTests(unittest.TestCase):
    def test_black_sea_scope_survives_second_pass(self):
        titles = [
            "Romanian president blames Russia for drone attacks on 3 ships in Black Sea",
            "Romanian president blames Russia for Black Sea drone strikes",
            "Ukraine turns drone strikes against Russia into points",
            "Vietnam announces Trump Tower Hanoi approval",
            "G20 Summit Brings Russia Clash and Traffic Delays",
            "Black Sea cargo ships resume service",
        ]
        coverage = [dict(title=t, source="ABC News", link=f"https://example.org/{i}",
                         date="2026-12-19T18:02:27Z") for i, t in enumerate(titles)]
        original = dict(id="af9ced55ef55", coverage=coverage)
        records, decisions = build.prepare_records([original])
        self.assertEqual(len(decisions), 4)
        records, _ = build.prepare_records(records)
        self.assertEqual(records[0]["coverage"], coverage[:2])
        self.assertEqual(len(original["coverage"]), 6)

    def test_alias_does_not_displace_another_report(self):
        sources = [dict(source=name, link="https://example.org/" + path)
                   for name, path in [("Fox News", "a"), ("Fox News World", "a?utm_source=rss"),
                                      ("ABC News", "b"), ("CBS News", "c")]]
        update = dict(sources=sources, independent_source_count=4)
        result = build.unique_reports(update)
        state = build.state_development(result)
        self.assertEqual(state["source_count"], 3)
        self.assertEqual(state["independent_source_count"], 3)
        self.assertEqual(len(state["sources"]), 3)
        self.assertEqual(len(update["sources"]), 4)
        links = build.source_links(result)
        self.assertIn("CBS News", links)
        self.assertNotIn("Fox News World", links)
        self.assertNotIn("Confirmed by", links)
        self.assertNotIn("more source", links)
