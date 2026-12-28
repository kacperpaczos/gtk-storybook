"""python3 -m unittest test_flowmap   (no display needed)"""

import pathlib
import tempfile
import unittest

import flowmap


class CheckTest(unittest.TestCase):
    def problems(self, edges, shots, missing=None):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            for name, data in shots.items():
                (root / f"{name}.png").parent.mkdir(exist_ok=True)
                (root / f"{name}.png").write_bytes(data)
            flows = {
                "roots": ["a/one"],
                "screens": {"a/one": "One", "a/two": "Two"},
                "missing": missing or {},
                "edge": [{"from": f, "to": t, "label": "x"} for f, t in edges],
            }
            return flowmap.check(flows, root)

    def test_complete(self):
        self.assertEqual(self.problems([("a/one", "a/two")], {"a/one": b"1", "a/two": b"2"}), [])

    def test_missing_with_a_reason_is_fine_but_must_be_reachable(self):
        shots = {"a/one": b"1", "a/two": b"2"}
        gone = {"a/three": ["Three", "needs network"]}
        self.assertEqual(self.problems([("a/one", "a/two")], shots, gone), ["unreachable: a/three"])
        self.assertEqual(self.problems([("a/one", "a/two"), ("a/two", "a/three")], shots, gone), [])

    def test_each_problem_is_named(self):
        found = self.problems([("a/one", "a/typo")], {"a/one": b"1", "a/extra": b"1"})
        self.assertEqual(
            found,
            ["no shot: a/two", "shot not on the map: a/extra.png", "unknown screen in an edge: a/typo", "unreachable: a/two"],
        )

    def test_identical_shots(self):
        found = self.problems([("a/one", "a/two")], {"a/one": b"1", "a/two": b"1"})
        self.assertEqual(found, ["identical shots: a/one, a/two"])

    def test_quotes_in_a_label_reach_the_map(self):
        flows = {"screens": {"a/one": "One", "a/two": "Two"}, "edge": [{"from": "a/one", "to": "a/two", "label": 'Say "hi"'}]}
        data, _ = flowmap.layout(flows)
        self.assertEqual(data["edges"][0]["label"].strip(), 'Say "hi"')


if __name__ == "__main__":
    unittest.main()
