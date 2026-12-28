"""Run: python3 -m unittest discover -s skills/prepare-manager-qna/scripts"""
import copy, json, os, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from build_manager_qna import build, problems, rich  # noqa: E402

SPEC = json.load(open(os.path.join(HERE, "spec.example.json"), encoding="utf-8"))


class Qna(unittest.TestCase):
    def broken(self, change):
        s = copy.deepcopy(SPEC)
        change(s)
        return " | ".join(problems(s, HERE))

    def test_example_builds(self):
        self.assertEqual(problems(SPEC, HERE), [])
        page = build(SPEC, HERE)
        self.assertEqual(page.count("<details open>"), 9)
        self.assertIn('<a href="https://staging.shop.example/login">', page)

    def test_refuses_missing_parts(self):
        self.assertIn("hand is missing", self.broken(lambda s: s.pop("hand")))
        self.assertIn("correct is missing", self.broken(lambda s: s.pop("correct")))
        self.assertIn("add a screenshot", self.broken(lambda s: s.pop("no_image")))
        self.assertIn("topic release", self.broken(lambda s: s["groups"][0]["questions"].pop(0)))
        self.assertIn("no step has a link", self.broken(lambda s: s["hand"].update(steps=["a", "b", "c"])))
        self.assertIn("unknown field: hands", self.broken(lambda s: s.update(hands=1)))

    def test_gaps_are_shown_and_required(self):
        self.assertIn("gaps: list the facts", self.broken(lambda s: s.pop("gaps")))
        self.assertIn("Find this before the meeting", build(SPEC, HERE))
        self.assertNotIn("Find this before the meeting", build({**SPEC, "gaps": []}, HERE))

    def test_one_hand_test_for_each_ticket(self):
        two = {**SPEC, "hand": [{**SPEC["hand"], "heading": h} for h in ("SHOP-28: address", "SHOP-31: discount")]}
        self.assertEqual(problems(two, HERE), [])
        self.assertIn("<h3>SHOP-31: discount</h3>", build(two, HERE))
        self.assertIn("hand 1: heading is missing", self.broken(lambda s: s.update(hand=[s["hand"]])))

    def test_limits(self):
        q = SPEC["groups"][0]["questions"][0]
        self.assertIn("15 questions", self.broken(lambda s: s["groups"][0]["questions"].extend([q] * 6)))
        self.assertIn("46 words", self.broken(lambda s: s["groups"][0]["questions"][0].update(a="w " * 46)))

    def test_skipped_topic_needs_a_reason(self):
        drop = lambda s, why: (s["groups"][2]["questions"].pop(1), s.update(skip_topics={"automation": why}))
        self.assertEqual(self.broken(lambda s: drop(s, "no suite exists")), "")
        self.assertIn("topic automation", self.broken(lambda s: drop(s, "")))

    def test_escapes_html(self):
        self.assertEqual(rich('<script>x</script> <b>y</b>'), "&lt;script&gt;x&lt;/script&gt; <b>y</b>")
        self.assertNotIn("<a", rich('<a href="javascript:x">y</a>'))


if __name__ == "__main__":
    unittest.main()
