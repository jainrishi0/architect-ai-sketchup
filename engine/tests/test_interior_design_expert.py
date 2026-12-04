"""The interior-design-expert reference in the interior KB: advisory (INTL, weight 0.6, style guide 0.5), found for its own
questions, ranked below the owner's curated chunks on shared ones, and carrying the corrections made in the CAD repo note."""
import json
import os
import sys
import unittest

from architect_engine.interior_kb import kb

TOOLS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'tools')
DATA = os.path.join(os.path.dirname(kb.__file__), 'data', 'interior_design_expert.json')


class InteriorDesignExpert(unittest.TestCase):
    def ide(self):
        return [c for c in kb.chunks() if c['id'].startswith('ide-')]

    def test_imported_as_advisory_reference(self):
        cs = self.ide()
        self.assertGreaterEqual(len(cs), 20)
        for c in cs:
            with self.subTest(c['id']):
                self.assertIn(c['weight'], (0.5, 0.6))
                self.assertEqual(c['weight'] == 0.5, c['topic'] == 'style')
                self.assertEqual(c['region'], 'INTL')
                self.assertTrue(60 < len(c['text']) < 1400)
                self.assertIn('MIT', c['source'])

    def test_its_questions_find_it(self):
        for q, cid in (('munsell hue value chroma notation', 'ide-munsell-color-system'),
                       ('japandi style palette furniture', 'ide-style-dna-breakdown-japandi')):
            self.assertIn(cid, [c['id'] for c in kb.retrieve(q, k=4)], q)

    def test_owner_values_rank_first(self):
        for q in ('clearance in front of wardrobe', 'blue light bedroom at night colour temperature', 'industrial style cafe',
                  'scandinavian style', 'mid century modern furniture'):
            self.assertFalse(kb.retrieve(q, k=1)[0]['id'].startswith('ide-'), q)

    def test_corrections_carried(self):
        text = ' '.join(c['text'] for c in self.ide())
        self.assertIn('owner value governs', text)
        self.assertIn('Avoid CCT above 3000K', text)
        self.assertIn('li-colour-temp governs at home', text)
        self.assertIn('Lux / (CU × MF)', text)
        self.assertNotIn('Lux / CU × MF', text)


    def test_licence_shipped_with_the_chunks(self):
        with open(DATA, encoding='utf-8') as f:
            self.assertIn('Permission is hereby granted', json.load(f)['licence'])

    def test_splitter_keeps_the_size_limit(self):
        sys.path.insert(0, TOOLS)
        try:
            from import_interior_design_expert import split
        finally:
            sys.path.remove(TOOLS)
        for text in ('; '.join(f'item {i} ' + 'x' * 90 for i in range(40)), 'word ' * 700, 'a' * 3000):
            with self.subTest(text[:12]):
                parts = split(text)
                self.assertTrue(all(len(p) < 1400 for p in parts), [len(p) for p in parts])
                self.assertEqual(''.join(parts).replace('; ', '').replace(' ', ''), text.replace('; ', '').replace(' ', ''))


if __name__ == '__main__':
    unittest.main()
