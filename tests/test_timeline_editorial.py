import copy
import json
import tempfile
import unittest
from pathlib import Path
from scripts.timeline_editorial import prepare_records, load_config, in_scope
from scripts.canonical_ownership import enforce_unique_updates
from scripts.build_timelines import page, index_page, continuity_page

SID = '123456abcdef'


def source(title, index):
    return {'title': title, 'source': f'Source {index}', 'link': f'https://source{index}.test/report',
            'date': f'2026-10-02T12:{index:02d}:00Z'}


class ReviewedTimelineTests(unittest.TestCase):
    def config(self):
        return {'events': {SID: {'title': 'Orion plant explosion', 'scope': 'Orion.*explosion',
                'reviewed_at': '2026-10-02', 'featured': True,
                'why_follow': 'Track the response.', 'watch_next': 'Investigation findings.'}}, 'aliases': {}}

    def record(self, sid=SID):
        return {'id': sid, 'first_seen': '2026-10-02T12:00:00Z', 'current_title': 'Unrelated sports result',
                'status': 'developing', 'coverage': [source('Orion plant explosion reported', 0),
                source('Orion plant explosion prompts evacuation', 1), source('Vikings win football game', 2)]}

    def test_scope_repairs_publication_without_mutating_raw_history(self):
        raw = self.record(); before = copy.deepcopy(raw)
        fixed, decisions = prepare_records([raw], self.config())
        self.assertEqual(raw, before)
        self.assertEqual(fixed[0]['current_title'], 'Orion plant explosion')
        self.assertTrue(all('Orion' in s['title'] for s in fixed[0]['coverage']))
        self.assertEqual(len(decisions), 1)
        again, _ = prepare_records([raw], self.config())
        self.assertEqual(fixed, again)

    def test_unreviewed_game_timelines_drop_other_matchups_without_mutating_history(self):
        raw = {"id": "dfd058af0a3d",
               "current_title": "Georgia vs. South Carolina prediction, odds, time: 2026 college football Week 12 picks",
               "coverage": [
                   source("Georgia vs. South Carolina prediction, odds, time: 2026 college football Week 12 picks", 1),
                   source("South Carolina vs. Georgia picks for 2026 Week 12", 2),
                   source("College football odds, predictions: Alabama vs. Georgia lead Week 6 slate", 3),
                   source("New Mexico State vs. FIU prediction, odds, time: Week 6 college football picks", 4),
               ]}
        original = copy.deepcopy(raw)
        fixed, decisions = prepare_records([raw], {"events": {}, "aliases": {}})
        self.assertEqual(raw, original)
        self.assertEqual(len(fixed[0]["coverage"]), 2)
        self.assertEqual(len(decisions), 2)
        self.assertEqual({x["reason"] for x in decisions}, {"different_named_sports_fixture"})
        self.assertEqual(fixed[0]["id"], raw["id"])
        self.assertTrue(all("Georgia" in x["title"] for x in fixed[0]["coverage"]))
        again, _ = prepare_records(fixed, {"events": {}, "aliases": {}})
        self.assertEqual(fixed, again)

    def test_liang_scope_keeps_verified_links_and_rejects_adjacent_cases(self):
        config = load_config()
        first = config["events"]["35df0e9dee15"]
        second = config["events"]["001f7a5e9133"]
        court = first["retain_reviewed_links"][2]
        abc = second["retain_reviewed_links"][0]
        self.assertTrue(in_scope("Court ruling on detention", court + "?utm_source=rss", first))
        self.assertFalse(in_scope("Court ruling on detention", court + "-other-case", first))
        self.assertFalse(in_scope("Court ruling on detention", court, second))
        self.assertTrue(in_scope("ABC updated the charges", abc, second))
        self.assertFalse(in_scope("Daniel Penny on the Jacky Liang case", court, first))
        for e in (first, second):
            for title in ("Teens Busted In NYC Subway Beating That Echoes Fatal Jacky Liang Attack",
                          "Gavin Newsom faces backlash after his aide is sentenced",
                          "Jacky Liang: Letters to the Editor",
                          "Man dies after double stabbing in Bronx playground"):
                self.assertFalse(in_scope(title, "https://example.test/report", e))
        self.assertTrue(all(sid not in config["aliases"] for sid in ("35df0e9dee15", "001f7a5e9133")))

    def test_liang_reviewed_source_does_not_duplicate_update_or_move_it(self):
        event = load_config()["events"]["001f7a5e9133"]
        link = event["prefer_reviewed_update_links"][0]
        update = {"id": "caaded7cfd82c834", "label": "Mayor visits Jacky Liang’s family",
                  "date": "2026-12-05T00:00:00Z", "sources": [{"link": link}]}
        reviewed = {"id": "001f7a5e9133", "current_title": event["title"],
                    "editorial": event, "updates": [update]}
        other = {"id": "33a0fa20adb8", "current_title": update["label"], "updates": [update]}
        records, decisions, _ = enforce_unique_updates([other, reviewed], {other["id"]})
        self.assertEqual(decisions[0]["owner_id"], reviewed["id"])
        self.assertEqual(records[0]["updates"], [])
        self.assertEqual(records[1]["updates"], [update])

    def test_prevent_reviewed_subway_reports_from_spilling_to_football_page(self):
        config = load_config()
        sid = "33a0fa20adb8"
        rejected = config["coverage_exclusions"][sid][0]
        headline = "Army vs. Navy football uniforms"
        raw = {"id": sid, "current_title": headline, "coverage": [
            source(headline, 0), {**source("Unrelated subway policy reaction", 1), "link": rejected}]}
        other = {**raw, "id": "abcd5678eeee", "current_title": "Subway policy reaction"}
        records, decisions = prepare_records([raw, other], config)
        self.assertEqual(records[0]["current_title"], headline)
        self.assertEqual(records[0]["coverage"], raw["coverage"][:1])
        self.assertEqual(records[1]["coverage"], other["coverage"])
        self.assertEqual(decisions[0]["reason"], "reviewed_source_exclusion")

    def test_retail_promotions_cannot_contaminate_october_news_event(self):
        raw = {"id": "fe81d65952a8",
               "current_title": "Three Years After October 7, The Truth Is Out",
               "coverage": [
                   source("Three Years After October 7, The Truth Is Out", 0),
                   source("October 7 anniversary draws renewed scrutiny of the attacks", 1),
                   source("October Prime Day laptop deals include Apple MacBooks and Samsung up to 43% off", 2),
                   source("Last-chance October Prime Day deals including 50% off a Shark vacuum", 3),
                   source("Fore! October Prime Day golf deals on balls and tees", 4),
                   source("15 hidden gems the Page Six team is eyeing during Amazon’s October Prime Day", 5),
                   source("Save on MacBooks, iPads and Apple Watches during October Prime Day", 6),
                   source("No Sweat: These Top-Rated Luxury Home Saunas Are All Discounted During October Prime Day", 7),
                   source("The Best Espresso Machine Deals on Amazon for Prime Big Deals Day", 8),
               ]}
        before = copy.deepcopy(raw)
        fixed, decisions = prepare_records([raw], {"events": {}, "aliases": {}})
        self.assertEqual(raw, before)
        self.assertEqual(len(fixed[0]["coverage"]), 2)
        self.assertEqual([x["reason"] for x in decisions],
                         ["unrelated_commercial_retail_offer"] * 7)
        self.assertEqual(fixed[0]["id"], raw["id"])
        repeated, again = prepare_records(fixed, {"events": {}, "aliases": {}})
        self.assertEqual(fixed, repeated)
        self.assertEqual(again, [])

    def test_genuine_retail_reporting_and_retail_roundup_stay_intact(self):
        anchor = "Amazon reports stronger sales during Prime Day promotion"
        raw = {"id": "cafe0000beef", "current_title": anchor, "coverage": [
            source(anchor, 0),
            source("Amazon Prime Day sales climb as retailers report higher spending", 1),
            source("Amazon Prime Day laptop deals and discounts", 2),
        ]}
        fixed, decisions = prepare_records([raw], {"events": {}, "aliases": {}})
        # The rule is one directional: industry reporting may mention deals.
        self.assertEqual(decisions, [])
        self.assertEqual(len(fixed[0]["coverage"]), 3)

    def test_fort_hood_execution_is_not_other_homicides(self):
        event = load_config()["events"]["27d9cc4ad2ed"]
        valid = [
            "Trump approves firing squad execution of 2009 Fort Hood shooter Nidal Hasan",
            "Fort Hood shooter to be executed by Army firing squad",
            "Pentagon confirms execution decision for Nidal Hasan",
        ]
        unrelated = [
            "Gender-Dysphoric Man Who Killed Female Victim Gets Plea Deal",
            "Man who killed dog walker should be deported, says judge",
            "Man killed girlfriend by forcing her to take abortion pills",
        ]
        for title in valid:
            with self.subTest(title=title):
                self.assertTrue(in_scope(title, "https://news.test/a", event))
        for title in unrelated:
            with self.subTest(title=title):
                self.assertFalse(in_scope(title, "https://news.test/a", event))
        raw = {"id": "27d9cc4ad2ed", "current_title": "We Now Know When Nidal Hasan Will Be Executed",
               "coverage": [source(t, n) for n, t in enumerate(valid + unrelated)]}
        original = copy.deepcopy(raw)
        fixed, decisions = prepare_records([raw], load_config())
        self.assertEqual(raw, original)
        self.assertEqual(fixed[0]["id"], raw["id"])
        self.assertEqual(len(fixed[0]["coverage"]), len(valid))
        self.assertEqual(len(decisions), len(unrelated))
        self.assertEqual({d["reason"] for d in decisions}, {"reviewed_event_scope"})

    def test_farage_suspect_does_not_inherit_other_arrests(self):
        event = load_config()["events"]["d1bb2b487208"]
        valid = ["Widdecombe suspect charged with preparing acts against Farage",
                 "Nigel Farage terror plot suspect appears in court"]
        unrelated = ["Rick Ross arrested on domestic violence charges",
                     "Iran-linked terror suspect charged over UK air base",
                     "Survivor 51 contestant loses part of thumb",
                     "Woman arrested over alleged material support for Palestine Islamic Jihad"]
        for title in valid:
            with self.subTest(title=title):
                self.assertTrue(in_scope(title, "https://news.test/a", event))
        for title in unrelated:
            with self.subTest(title=title):
                self.assertFalse(in_scope(title, "https://news.test/a", event))
        raw = {"id": "d1bb2b487208", "current_title": valid[0],
               "coverage": [source(t, n) for n, t in enumerate(valid + unrelated)]}
        before = copy.deepcopy(raw)
        fixed, decisions = prepare_records([raw], load_config())
        self.assertEqual(raw, before)
        self.assertEqual(fixed[0]["id"], raw["id"])
        self.assertEqual(len(fixed[0]["coverage"]), 2)
        self.assertEqual(len(decisions), len(unrelated))

    def test_fisa_scope_keeps_section_702_reports_without_migration(self):
        sid = "c440810f07da"
        config = load_config()
        titles = ["Johnson pulls FISA vote amid Freedom Caucus revolt",
                  "House cancels rule vote on warrantless spying",
                  "Lawmakers debate Section 702 renewal",
                  "House Freedom Caucus holds press conference on FISA extension"]
        valid = [source(title, i) for i, title in enumerate(titles)]
        unrelated = {**source("Americans Move in Search of Freedom", 4),
                     "link": config["events"][sid]["exclude_links"][0]}
        raw = {"id": sid, "current_title": unrelated["title"], "coverage": valid + [unrelated]}
        before = copy.deepcopy(raw)
        fixed, decisions = prepare_records([raw], config)
        self.assertEqual(raw, before)
        self.assertEqual(fixed[0]["id"], sid)
        self.assertEqual(fixed[0]["coverage"], valid)
        self.assertEqual(fixed[0]["current_title"], "House debate over renewing FISA Section 702")
        self.assertEqual([d["link"] for d in decisions], [unrelated["link"]])
        self.assertNotIn(sid, config["aliases"])

    def test_schools_bbc_review_matches_the_ingested_source_only(self):
        from scripts.canonical_ownership import has_reviewed_link
        sid = "cf0c48ecb436"
        config = load_config()
        reviewed = config["events"][sid]["retain_reviewed_links"]
        self.assertNotIn(sid, config["aliases"])
        rss = "https://www.bbc.co.uk/news/articles/cr782p8756ggo?at_medium=RSS&at_campaign=rss"
        unrelated = "https://www.bbc.co.uk/news/articles/different-report?at_medium=RSS&at_campaign=rss"
        self.assertTrue(has_reviewed_link({"sources": [{"link": rss}]}, reviewed))
        self.assertFalse(has_reviewed_link({"sources": [{"link": unrelated}]}, reviewed))

    def test_only_murders_preserves_reviewed_show_updates(self):
        sid = "8cedf6ee1a31"
        config = load_config()
        event = config["events"][sid]
        titles = [
            "‘Only Murders in the Building’ changes iconic intro for Season 6: See how",
            "‘Only Murders in the Building’ boss credits Meryl Streep for Season 6 stars",
            "Paul Rudd’s brief cameo in ‘Only Murders in the Building’ Season 6 explained",
            "‘Only Murders in the Building’ Season 6 features cheeky NY Post cover with ‘killer’ Tina Fey",
        ]
        anchor = "‘Only Murders in the Building’ Season 6 character guide: Meet the new cast"
        coverage = [dict(source(title, n), link=link)
                    for n, (title, link) in enumerate(zip(titles, event["retain_reviewed_links"], strict=True))]
        raw = {"id": sid, "current_title": anchor, "coverage": coverage + [
            source(anchor, 4), source("NFL teams prepare for Sunday's games", 5)]}
        before = copy.deepcopy(raw)
        fixed, decisions = prepare_records([raw], config)
        self.assertEqual(raw, before)
        self.assertEqual([d["source_title"] for d in decisions], ["NFL teams prepare for Sunday's games"])
        published, _, suppressed = enforce_unique_updates(fixed, set())
        self.assertFalse(suppressed)
        self.assertEqual(len(published[0]["updates"]), 5)
        self.assertEqual(published[0]["id"], sid)
        self.assertNotIn(sid, config["aliases"])

    def test_reviewed_alias_combines_sources_under_one_owner(self):
        config = self.config(); config['aliases'] = {'abcdef123456': SID}
        second = self.record('abcdef123456')
        second['coverage'] = [source('Officials investigate Orion plant explosion', 3)]
        fixed, _ = prepare_records([self.record(), second], config)
        self.assertEqual([r['id'] for r in fixed], [SID])
        self.assertEqual(len(fixed[0]['coverage']), 3)
        notice = continuity_page('abcdef123456', SID, 'Orion plant explosion')
        self.assertIn(f'rel="canonical" href="https://rallypointnews.com/stories/{SID}/"', notice)
        self.assertIn('noindex,follow', notice)

    def test_repeat_phase_preserves_sources_and_durable_id_without_fake_confirmation(self):
        config = self.config()
        config['events'][SID]['phases'] = [{'key': 'initial', 'match': 'explosion reported',
                                         'label': 'Orion plant explosion reported'}]
        raw = self.record(); raw['coverage'] = [source('Orion plant explosion reported', 0)]
        first, _ = prepare_records([raw], config)
        raw['coverage'].append(source('Orion plant explosion reported today', 4))
        second, _ = prepare_records([raw], config)
        self.assertEqual(first[0]['updates'][0]['id'], second[0]['updates'][0]['id'])
        self.assertEqual(first[0]['updates'][0]['date'], second[0]['updates'][0]['date'])
        self.assertEqual(len(second[0]['updates']), 1)
        self.assertEqual(len(second[0]['updates'][0]['sources']), 2)
        # Existing deterministic corroboration may already recognize a repeat;
        # phase consolidation itself must never invent an independent source.
        self.assertLessEqual(second[0]['updates'][0]['independent_source_count'], 2)

    def test_featured_guide_and_index_escape_text_and_keep_source_links(self):
        config = self.config(); config['events'][SID]['why_follow'] = '<script>bad</script>'
        fixed, _ = prepare_records([self.record()], config)
        body = page(fixed[0], fixed)
        self.assertIn('Understand this story', body)
        self.assertIn('What we’re watching', body)
        self.assertIn('&lt;script&gt;bad&lt;/script&gt;', body)
        self.assertIn('https://source0.test/report', body)
        self.assertIn('data-share-timeline', body)
        self.assertIn('id="featured"', index_page(fixed))

    def test_invalid_alias_config_fails_instead_of_partial_repairs(self):
        config = self.config(); config['aliases'] = {'abcdef123456': 'not-present'}
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'rules.json'; p.write_text(json.dumps(config))
            with self.assertRaises(ValueError): load_config(p)

    def test_real_scopes_reject_observed_and_future_unrelated_reports(self):
        events = load_config()['events']
        cases = [('59297c12787c', 'First Glastonbury 2027 tickets sell out'),
                 ('59297c12787c', 'Oil prices rise in Iraq'),
                 ('73d0643d7873', 'Man killed in New York City subway'),
                 ('73d0643d7873', 'Manchester City wins league game'),
                 ('fdb63ce25d40', 'Kai Cenat responds to sexual assault allegations'),
                 ('fdb63ce25d40', 'Letitia James launches antitrust lawsuit'),
                 ('0ba70d45bc7e', 'Houthis launch missile attack on shipping'),
                 ('b04e2dc93058', 'Local police buy more Flock cameras')]
        for sid, title in cases:
            with self.subTest(title=title): self.assertFalse(in_scope(title, 'https://source.test/a', events[sid]))


if __name__ == '__main__': unittest.main()
