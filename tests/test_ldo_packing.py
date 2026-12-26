"""Standard-library regression checks for the optional LDO packing trial."""
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from examples.sky130_ldo_01v8 import make_bank_library
from tools import pack_ldo as pack


class PackingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = pack.Placement.load(pack.BASE)
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        with patch.object(make_bank_library, "OUT", Path(tmp.name)):
            make_bank_library.main()
        cls.path = Path(tmp.name) / "bank-library.json"
        cls.lib = json.loads(cls.path.read_text())

    def test_replay_all(self):
        with patch.object(pack, "LIB", self.path):
            self.assertEqual(pack.replay(self.base, self.lib, output=False), 6)

    def test_illegal_spacing_and_margin(self):
        p = self.base
        with self.assertRaisesRegex(ValueError, "axis spacing"):
            pack.validate(p, p, self.lib)
        coords, mode = pack.shelf(p)
        t = pack.materialize(p, coords, mode)
        self.assertFalse(pack.validate(p, t, self.lib).warnings)
        key = min(coords, key=lambda k: coords[k][0])
        coords[key] = (-1, coords[key][1])
        with self.assertRaisesRegex(ValueError, "margin"):
            pack.validate(p, pack.materialize(p, coords, mode), self.lib)

    def test_no_silent_rounding_or_resize(self):
        with self.assertRaises(ValueError):
            pack.units(0.001)
        p = self.base
        resized = p.with_boxes(replace(b, box=replace(b.box, w=1)) if b.id == "PASS_XM61" else b for b in p.boxes)
        with self.assertRaisesRegex(ValueError, "resized"):
            pack.validate(p, resized, self.lib)
