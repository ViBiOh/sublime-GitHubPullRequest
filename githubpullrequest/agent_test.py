import json
import unittest

from . import agent


def _item(**overrides):
    base = {"path": "a.py", "line": 5, "label": "issue", "body": "bad"}
    base.update(overrides)

    return base


class OutputPathTest(unittest.TestCase):
    def test_stable_per_root_and_distinct_across_roots(self):
        first = agent.output_path("/repo/a", "/tmp")

        self.assertEqual(first, agent.output_path("/repo/a", "/tmp"))
        self.assertNotEqual(first, agent.output_path("/repo/b", "/tmp"))
        self.assertTrue(first.startswith("/tmp/githubpullrequest-agent-"))
        self.assertTrue(first.endswith(".json"))

    def test_prompt_path_sits_beside_output(self):
        prompt = agent.prompt_path("/repo/a", "/tmp")

        self.assertNotEqual(prompt, agent.output_path("/repo/a", "/tmp"))
        self.assertTrue(prompt.endswith(".prompt.md"))


class ParseFindingsTest(unittest.TestCase):
    def test_item_validation(self):
        cases = {
            "valid single line": (
                _item(),
                {"path": "a.py", "line": 5, "start_line": 5},
                None,
            ),
            "valid range": (
                _item(start_line=2),
                {"path": "a.py", "line": 5, "start_line": 2},
                None,
            ),
            "dot slash path": (
                _item(path="./a.py"),
                {"path": "a.py", "line": 5, "start_line": 5},
                None,
            ),
            "missing label is allowed": (
                _item(label=None),
                {"path": "a.py", "line": 5, "start_line": 5, "label": ""},
                None,
            ),
            "missing path": (_item(path=""), None, "missing path"),
            "blank body": (_item(body="  "), None, "missing body"),
            "quoted line": (
                _item(line="5", start_line="2"),
                {"path": "a.py", "line": 5, "start_line": 2},
                None,
            ),
            "reversed range is swapped": (
                _item(start_line=9),
                {"path": "a.py", "line": 9, "start_line": 5},
                None,
            ),
            "word line": (_item(line="five"), None, "missing or invalid line"),
            "bool line": (_item(line=True), None, "missing or invalid line"),
            "zero line": (_item(line=0), None, "missing or invalid line"),
            "bad start": (_item(start_line="x"), None, "invalid start_line"),
        }
        for name, (item, expected, reason) in cases.items():
            with self.subTest(name):
                findings, skipped = agent.parse_findings(json.dumps([item]))

                if expected is None:
                    self.assertEqual(findings, [])
                    self.assertEqual(skipped, [f"item 1: {reason}"])

                    continue

                self.assertEqual(skipped, [])
                for key, value in expected.items():
                    self.assertEqual(findings[0][key], value)

    def test_non_object_item_is_skipped_and_numbered(self):
        findings, skipped = agent.parse_findings(json.dumps([_item(), "oops"]))

        self.assertEqual(len(findings), 1)
        self.assertEqual(skipped, ["item 2: not an object"])

    def test_whole_file_errors(self):
        cases = {
            "invalid json": "{nope",
            "object instead of array": '{"findings": []}',
        }
        for name, text in cases.items():
            with self.subTest(name), self.assertRaises(ValueError):
                agent.parse_findings(text)


class CommentBodyTest(unittest.TestCase):
    def test_label_handling(self):
        labels = [{"emoji": "⚠️", "label": "issue"}, {"label": "nitpick"}]
        cases = {
            "configured with emoji": ("Issue", "⚠️ issue: bad"),
            "configured without emoji": ("nitpick", "nitpick: bad"),
            "unknown label kept verbatim": ("weird", "weird: bad"),
            "no label": ("", "bad"),
        }
        for name, (label, expected) in cases.items():
            with self.subTest(name):
                finding = {"label": label, "body": "bad"}

                self.assertEqual(agent.comment_body(finding, labels), expected)


if __name__ == "__main__":
    unittest.main()
