"""The owner's Master Bible in the interior KB: found for its own questions, ranked below the curated rules, owner rules win."""
import unittest

from architect_engine.interior_kb import kb


class MasterBible(unittest.TestCase):
    def test_imported_as_weighted_reference(self):
        mb = [c for c in kb.chunks() if c['id'].startswith('mb-')]
        self.assertGreaterEqual(len(mb), 100)
        self.assertTrue(all(c['weight'] < 1 and 60 < len(c['text']) < 1400 for c in mb))

    def test_its_questions_find_it(self):
        for q, cid in (('how far can a WC move from the soil shaft', 'mb-hard-constraints'),
                       ('pooja room vastu walk in closet', 'mb-ch49'), ('stair blondel formula riser tread', 'mb-formulas-all-stair-blondel-formula')):
            self.assertIn(cid, [c['id'] for c in kb.retrieve(q, k=6)], q)

    def test_owner_hvac_rule_governs(self):
        self.assertIn('1 TR per 100 sq ft', kb.by_id('mb-formulas-all-ac-tonnage-india')['text'])


if __name__ == '__main__':
    unittest.main()
