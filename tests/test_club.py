import json
import re
import shutil
import tempfile
import unittest
from http.client import HTTPConnection
from html import escape
from pathlib import Path
from threading import Thread

from app import ROOT, ClubServer, build_resources
from club_content import Explore, load_content
from game import build_views


class ContentTests(unittest.TestCase):
    def setUp(self):
        self.catalog = json.loads((ROOT / "content.json").read_text(encoding="utf-8"))

    def load(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "content.json"
            path.write_text(json.dumps(self.catalog), encoding="utf-8")
            return load_content(path)

    def test_choice_list_cannot_be_a_single_string(self):
        self.catalog["learners"][0]["games"][0]["rounds"][0]["choices"] = "MST"
        with self.assertRaisesRegex(ValueError, r"Letter Sounds, round 1 requires at least two choices"):
            self.load()

    def test_blank_choice_names_the_activity(self):
        self.catalog["learners"][0]["games"][0]["rounds"][0]["choices"][0] = "  "
        with self.assertRaisesRegex(ValueError, r"Letter Sounds, round 1 requires a label"):
            self.load()

    def test_wrong_answer_index_names_the_round(self):
        self.catalog["learners"][0]["games"][0]["rounds"][0]["answer"] = -1
        with self.assertRaisesRegex(ValueError, r"Rocket / Letter Sounds, round 1.+index"):
            self.load()

    def test_missing_narration_names_the_round(self):
        prompt = self.catalog["learners"][0]["games"][0]["rounds"][0]["prompt"]
        del self.catalog["narration"][prompt]
        with self.assertRaisesRegex(ValueError, r"Letter Sounds, round 1 is missing narration"):
            self.load()

    def test_clip_ids_cannot_reference_other_files(self):
        self.catalog["narration"][self.catalog["homePrompt"]] = "../../index.html"
        with self.assertRaisesRegex(ValueError, "Invalid narration clip ID"):
            self.load()

    def test_missing_observation_names_the_activity(self):
        del self.catalog["learners"][0]["games"][0]["learning"]["observation"]
        with self.assertRaisesRegex(ValueError, r"Rocket / Letter Sounds.+observation prompt"):
            self.load()


class GameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.content = load_content(ROOT / "content.json")
        cls.views = build_views(cls.content)

    def test_every_bundled_recording_has_a_catalog_entry(self):
        shipped = {file.relative_to(ROOT).as_posix() for file in (ROOT / "audio/teacher").glob("*.mp3")}
        self.assertEqual(shipped, set(self.content.narration.values()))

    def test_every_button_has_a_destination_and_every_view_has_audio(self):
        clips = set(self.content.narration.values())
        for path, view in self.views.items():
            with self.subTest(path=path):
                for destination in re.findall(r'data-view="([^"]+)"', view.html):
                    self.assertIn(destination, self.views)
                if path != "guide":
                    self.assertIn(view.prompt_audio, clips)
                if view.audio is not None:
                    self.assertIn(view.audio, clips)

    def test_guide_covers_every_activity_and_returns_home(self):
        guide = self.views["guide"]
        self.assertIn('data-view="guide"', self.views["home"].html)
        self.assertIn('data-view="home"', guide.html)
        self.assertIsNone(guide.prompt_audio)
        self.assertIsNone(guide.audio)
        self.assertEqual(
            re.findall(r"<h3>(.*?)</h3>", guide.html),
            [escape(game.name) for learner in self.content.learners for game in learner.games],
        )
        for learner in self.content.learners:
            for game in learner.games:
                self.assertIn(escape(game.learning.objective), guide.html)
                self.assertIn(escape(game.learning.observation), guide.html)

    def test_all_activities_resolve_choices(self):
        for learner_index, learner in enumerate(self.content.learners):
            for game_index, game in enumerate(learner.games):
                path = f"learner/{learner_index}/game/{game_index}"
                if isinstance(game, Explore):
                    for choice_index, choice in enumerate(game.choices):
                        with self.subTest(game=game.name, choice=choice_index):
                            view = self.views[f"{path}/choice/{choice_index}"]
                            self.assertEqual(view.feedback, choice.message)
                    continue

                for round_index, question in enumerate(game.rounds):
                    for choice_index in range(len(question.choices)):
                        with self.subTest(game=game.name, round=round_index, choice=choice_index):
                            view = self.views[f"{path}/round/{round_index}/choice/{choice_index}"]
                            if choice_index == question.answer:
                                self.assertEqual(view.focus, ".next")
                                self.assertIn('class="choice correct"', view.html)
                                self.assertEqual(view.html.count(" disabled"), len(question.choices))
                            else:
                                self.assertEqual(view.feedback, question.hint or learner.teacher.retry)
                                self.assertRegex(view.html, r'class="next" [^>]* hidden>')
                self.assertIn(f'data-view="{path}/round/0"', self.views[f"{path}/finish"].html)


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.resources = build_resources()
        cls.server = ClubServer(("127.0.0.1", 0), cls.resources)
        cls.addClassCleanup(cls.server.server_close)
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.addClassCleanup(cls.thread.join)
        cls.addClassCleanup(cls.server.shutdown)

    def request(self, method, path):
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            connection.request(method, path, headers={"Host": "localhost"})
            response = connection.getresponse()
            return response.status, response.headers, response.read()
        finally:
            connection.close()

    def test_http_and_offline_views_match(self):
        status, headers, body = self.request("GET", "/api/offline")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get_content_type(), "application/json")
        for path, expected in json.loads(body)["views"].items():
            with self.subTest(path=path):
                self.assertEqual(json.loads(self.resources[f"/api/view/{path}"][1]), expected)

    def test_head_sends_headers_without_a_body(self):
        status, headers, body = self.request("HEAD", "/")
        self.assertEqual(status, 200)
        self.assertEqual(int(headers["Content-Length"]), len(self.resources["/"][1]))
        self.assertEqual(body, b"")

    def test_unknown_and_malformed_urls_are_handled(self):
        for path in ("/content.json", "/../app.py", "/api/view/learner/42"):
            self.assertEqual(self.request("GET", path)[0], 404)
        self.assertEqual(self.request("GET", "http://[broken")[0], 400)
        self.assertEqual(self.request("GET", "/")[0], 200)

    def test_worker_revision_changes_when_a_bundled_asset_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            for name in ("browser.js", "content.json", "index.html", "manifest.webmanifest", "sw.js"):
                shutil.copyfile(ROOT / name, target / name)
            for name in ("audio", "icons"):
                shutil.copytree(ROOT / name, target / name)
            (target / "style.css").write_bytes((ROOT / "style.css").read_bytes() + b"\n")
            modified = build_resources(target)
        original_worker = self.resources["/sw.js"][1]
        self.assertNotIn(b"__CLUB_REVISION__", original_worker)
        self.assertNotEqual(original_worker, modified["/sw.js"][1])


if __name__ == "__main__":
    unittest.main()
