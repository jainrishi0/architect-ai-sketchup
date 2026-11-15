"""Interior-design knowledge base: data well formed, retrieval finds the right chunks for owner-style requests (Hinglish and typos
too), the web lookup sends only the question, says when it was used, and falls back offline."""

import unittest

from architect_engine.interior_kb import kb

ASKS = {  # request -> a chunk id that must be among the first 3 found
    "what is the best lux for kitchen": "li-lux-kitchen",
    "how many lux in bedroom for reading": "li-lux-levels",
    "kitchen work triangle distance": "rm-kitchen-triangle",
    "make bedroom more luxury with wooden panal behind bed": "pa-behind-bed",
    "wooden panel behind bed height": "pa-behind-bed",
    "add study table near window": "re-kids-study",
    "how wide should a staircase be": "ar-stairs",
    "minimum bedroom size NBC": "ar-nbc-rooms",
    "japandi style colours and materials": "st-japandi",
    "vastu for pooja room": "va-basics",
    "how far should the sofa be from the tv": "sp-tv-distance",
    "dining table size for 6 seater": "sp-dining-clear",
    "bathroom wet and dry zoning shower size": "rm-bathroom-zoning",
    "colour temperature for living room kelvin": "li-colour-temp",
    "false ceiling height drop with cove": "ce-height",
    "what is the standard size of a king bed": "sp-sizes-bed",
    "walk in wardrobe dimensions": "rm-wardrobe-walkin",
    "wardrobe ki depth kitni honi chahiye": "sp-sizes-storage",
    "rasoi mein chimney height kitni rakhein": "rm-kitchen-dims",
    "kitchen counter height": "rm-kitchen-dims",
    "marble vs granite for kitchen": "ma-stone",
    "60 30 10 colour rule": "co-60-30-10",
    "kids room safety": "rm-kids",
    "home theatre screen distance": "rm-theatre",
    "pendant height over dining table": "li-fixtures",
}


class Data(unittest.TestCase):
    def test_well_formed(self):
        v = kb.verify()
        self.assertTrue(v["ok"], v)
        self.assertGreaterEqual(v["chunks"], 100)
        for need in ("living", "bedroom", "kids", "kitchen", "bathroom", "study", "prayer", "dining", "hall", "theatre", "style", "colour", "lighting",
                     "materials", "ceiling", "panelling", "storage", "vastu", "architecture", "sizes"):
            self.assertIn(need, v["topics"])

    def test_every_chunk_has_a_source_and_numbers_where_they_matter(self):
        for c in kb.chunks():
            self.assertTrue(c["source"] and c["title"] and 60 < len(c["text"]) < 1400, c["id"])

    def test_ten_styles_at_least(self):
        self.assertGreaterEqual(len([c for c in kb.chunks() if c["topic"] == "style"]), 10)


class Retrieval(unittest.TestCase):
    def test_owner_style_questions_find_their_rule(self):
        missed = []
        for q, want in ASKS.items():
            ids = [c["id"] for c in kb.retrieve(q, k=3)]
            if want not in ids:
                missed.append((q, want, ids))
        self.assertEqual(missed, [])

    def test_room_filter_boosts_that_room(self):
        ids = [c["id"] for c in kb.retrieve("what lux is right", room="kitchen", k=3)]
        self.assertIn("li-lux-kitchen", ids)

    def test_budget_is_respected(self):
        found = kb.retrieve("luxury bedroom wooden panel lighting ceiling colour", k=8, max_chars=1500)
        self.assertLessEqual(sum(len(c["text"]) for c in found), 1500 + 700)
        self.assertLessEqual(len(found), 8)

    def test_unknown_topic_is_weak(self):
        self.assertTrue(kb.is_weak(kb.retrieve("who designed the Barcelona pavilion")))
        self.assertFalse(kb.is_weak(kb.retrieve("kitchen work triangle")))

    def test_block_and_cite(self):
        found = kb.retrieve("best lux for kitchen", k=2)
        self.assertIn(f"[{found[0]['id']}]", kb.block(found))
        self.assertTrue(kb.cite(found)[0].startswith(f"[{found[0]['id']}]"))


class Words(unittest.TestCase):
    def test_hinglish_and_typos(self):
        self.assertEqual(kb.normalize("sofa thoda bada karo"), "sofa slightly bigger make")
        self.assertIn("wooden panel", kb.normalize("wooden panal behind bed"))
        self.assertIn("luxury", kb.normalize("make it luxary"))
        self.assertIn("wardrobe", kb.normalize("almari ka rang badlo"))
        self.assertIn("kitchen", kb.normalize("kichen light"))
        self.assertTrue(kb.translated("sofa thoda bada karo"))
        self.assertFalse(kb.translated("make the sofa bigger"))

    def test_room_of(self):
        self.assertEqual(kb.room_of("kitchen counter height"), "kitchen")
        self.assertEqual(kb.room_of("pooja room vastu"), "prayer")
        self.assertEqual(kb.room_of("master bedroom bed"), "bedroom")
        self.assertIsNone(kb.room_of("what is a cove"))


class Web(unittest.TestCase):
    def setUp(self):
        self.real, self.calls = kb.FETCH, []

    def tearDown(self):
        kb.FETCH = self.real

    def test_only_the_question_is_sent(self):
        kb.FETCH = lambda url, t: self.calls.append(url) or {"AbstractText": "Bauhaus was a German art school.", "AbstractURL": "https://en.wikipedia.org/wiki/Bauhaus", "Heading": "Bauhaus"}
        r = kb.lookup_web(r"look up the Bauhaus style in C:\Users\owner\project\house.skp mail me@x.com 9876543210123 https://x.test/a")
        self.assertTrue(r["used"])
        self.assertEqual(r["source"], "DuckDuckGo")
        sent = " ".join(self.calls).lower()
        for leak in ("users", "owner", "house.skp", "me%40", "@", "9876543210123", "x.test", "c%3a"):
            self.assertNotIn(leak, sent)
        self.assertIn("bauhaus", sent)
        self.assertTrue(r["query"].startswith("the Bauhaus style"), r["query"])

    def test_wikipedia_fallback(self):
        def fetch(url, t):
            if "duckduckgo" in url:
                return {"AbstractText": ""}
            if "search/page" in url:
                return {"pages": [{"key": "Japandi", "title": "Japandi"}]}
            return {"extract": "Japandi is a design hybrid.", "title": "Japandi", "content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/Japandi"}}}
        kb.FETCH = fetch
        r = kb.lookup_web("what is japandi")
        self.assertEqual((r["used"], r["source"], r["title"]), (True, "Wikipedia", "Japandi"))

    def test_offline_falls_back_and_says_so(self):
        def boom(url, t):
            raise OSError("no network")
        kb.FETCH = boom
        r = kb.lookup_web("what is japandi")
        self.assertFalse(r["used"])
        self.assertIn("offline", r["error"])

    def test_nothing_to_look_up(self):
        kb.FETCH = lambda url, t: self.fail("must not call the web")
        self.assertFalse(kb.lookup_web(r"C:\Users\x\y.skp 12345678")["used"])

    def test_only_two_hosts(self):
        with self.assertRaises(ValueError):
            self.real("https://evil.example/x", 1)
        self.assertEqual(kb.HOSTS, ("api.duckduckgo.com", "en.wikipedia.org"))


if __name__ == "__main__":
    unittest.main()
