"""Run with:  python -m unittest discover tests"""
import importlib.util
import json
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"

sys.path.insert(0, str(SCRIPTS))  # so the scripts can import each other
import story  # noqa: E402
import timeline  # noqa: E402
import timeline_chart  # noqa: E402
import visit_story  # noqa: E402

BUNDLE = json.loads((ROOT / "data" / "visit_bundle.json").read_text(encoding="utf-8"))


class TestOneVisit(unittest.TestCase):
    def test_events_are_in_time_order(self):
        times = [e[0] for e in timeline.build_events(BUNDLE)]
        self.assertEqual(times, sorted(times))

    def test_visit_starts_with_arrival_and_ends_with_discharge(self):
        events = timeline.build_events(BUNDLE)
        self.assertTrue(events[0][1].startswith("Arrives"))
        self.assertTrue(events[-1][1].startswith("Discharged"))

    def test_metrics_match_the_timestamps(self):
        m = dict(timeline.metrics(BUNDLE))
        self.assertEqual(m["ED length of stay (arrive -> discharge)"], "3h 16m")
        self.assertEqual(m["Door-to-EKG (arrive -> EKG recorded)"], "9 min")

    def test_every_reference_points_at_something_in_the_bundle(self):
        ids = {f"{e['resource']['resourceType']}/{e['resource']['id']}" for e in BUNDLE["entry"]}

        def refs(node):
            if isinstance(node, dict):
                for k, v in node.items():
                    if k == "reference":
                        yield v
                    else:
                        yield from refs(v)
            elif isinstance(node, list):
                for item in node:
                    yield from refs(item)

        for ref in refs(BUNDLE):
            self.assertIn(ref, ids, f"dangling reference: {ref}")


class TestChart(unittest.TestCase):
    def setUp(self):
        self.svg = ET.fromstring(timeline_chart.render(BUNDLE))
        self.ns = {"s": "http://www.w3.org/2000/svg"}

    def test_one_dot_per_moment(self):
        dots = [c for c in self.svg.findall(".//s:circle", self.ns) if c.get("fill") != "none"]
        moments = sum(len(set(s["times"])) for s in story.steps(BUNDLE))
        self.assertEqual(len(dots), moments)

    def test_one_caption_per_step(self):
        caps = [t for t in self.svg.iter("{http://www.w3.org/2000/svg}text")
                if "cap" in (t.get("class") or "")]
        self.assertEqual(len(caps), len(story.steps(BUNDLE)))

    def test_one_bar_per_metric(self):
        bars = [r for r in self.svg.findall(".//s:rect", self.ns)
                if r.get("fill") == timeline_chart.MEASURE]
        self.assertEqual(len(bars), len(timeline.metric_spans(BUNDLE)))



class TestStory(unittest.TestCase):
    def test_steps_are_in_time_order_and_in_known_lanes(self):
        steps = story.steps(BUNDLE)
        starts = [s["times"][0] for s in steps]
        self.assertEqual(starts, sorted(starts))
        for s in steps:
            self.assertIn(s["lane"], story.LANE_IDS)

    def test_every_step_explains_itself(self):
        for s in story.steps(BUNDLE):
            for key in ("short", "text", "field", "why", "raw"):
                self.assertTrue(s[key], f"step at {s['times'][0]} is missing {key}")

    def test_plain_numbers_match_the_metrics(self):
        plain = [m["value"] for m in story.measures(BUNDLE)]
        self.assertEqual(plain, [v for _, v in timeline.metrics(BUNDLE)])


class TestStoryPage(unittest.TestCase):
    def test_page_carries_all_steps_as_data(self):
        html = visit_story.render(BUNDLE)
        self.assertTrue(html.startswith("<!DOCTYPE html>"))
        raw = html.split('id="data">', 1)[1].split("</script>", 1)[0]
        data = json.loads(raw)
        self.assertEqual(len(data["steps"]), len(story.steps(BUNDLE)))
        self.assertEqual(len(data["measures"]), len(timeline.metric_spans(BUNDLE)))


if __name__ == "__main__":
    unittest.main()
