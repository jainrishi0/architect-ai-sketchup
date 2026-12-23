"""furnimaker_mesh.gloss: the generator's roughness and metal maps go to the SketchUp material as grey images."""
import os
import sys
import tempfile
import unittest

import numpy as np
import trimesh
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import furnimaker_mesh as fm


def image(green, blue):
    """A 2 x 2 metallic-roughness texture: red unused, the four green and the four blue values given row by row."""
    a = np.zeros((2, 2, 3), np.uint8)
    a[..., 1], a[..., 2] = np.array(green).reshape(2, 2), np.array(blue).reshape(2, 2)
    return Image.fromarray(a, 'RGB')


class Gloss(unittest.TestCase):
    def mesh(self, **maps):
        m = trimesh.creation.box()
        m.visual = trimesh.visual.TextureVisuals(uv=np.zeros((len(m.vertices), 2)), material=trimesh.visual.material.PBRMaterial(**maps))
        return m

    def pixels(self, path):
        with Image.open(path) as im:
            self.assertEqual((im.mode, im.size), ('L', (2, 2)))
            return list(im.getdata())

    def test_roughness_is_the_green_channel_pixel_for_pixel_and_metal_the_blue(self):
        with tempfile.TemporaryDirectory() as d:
            g = fm.gloss(self.mesh(metallicRoughnessTexture=image([10, 140, 200, 77], [0, 255, 0, 255]), roughnessFactor=0.8), d)
            self.assertEqual(self.pixels(g['roughness']), [10, 140, 200, 77])
            self.assertEqual(self.pixels(g['metallic']), [0, 255, 0, 255])  # a map, never one share for the whole piece
            self.assertEqual((g['roughness_factor'], g['metallic_factor']), (0.8, 1.0))

    def test_a_piece_with_no_metal_gets_no_metal_map(self):
        with tempfile.TemporaryDirectory() as d:
            g = fm.gloss(self.mesh(metallicRoughnessTexture=image([128] * 4, [0, 3, 0, 1])), d)
            self.assertIsNone(g['metallic'])
            self.assertEqual(os.listdir(d), ['roughness.png'])

    def test_a_mesh_without_the_map_gives_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(fm.gloss(self.mesh(), d), {})
            self.assertEqual(os.listdir(d), [])


if __name__ == '__main__':
    unittest.main()
