import json
import tempfile
import unittest
from pathlib import Path

from app import ROOT
from club_content import load_content


class CatalogQualityTests(unittest.TestCase):
    def reject(self, mutate, message):
        raw = json.loads((ROOT / "content.json").read_text(encoding="utf-8"))
        mutate(raw)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "content.json"
            path.write_text(json.dumps(raw), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, message):
                load_content(path)

    def test_invalid_css_tint_is_rejected(self):
        self.reject(lambda raw: raw["learners"][0].update(tint="red; color: white"), "hex tint")

    def test_duplicate_choices_are_rejected(self):
        def duplicate(raw):
            activity = next(game for game in raw["learners"][0]["games"] if "rounds" in game)
            choices = activity["rounds"][0]["choices"]
            choices[1] = choices[0]
        self.reject(duplicate, "duplicate choices")
