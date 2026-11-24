"""`label_tag`, plus a check on the packaged settings file that supplies the labels.

The default label set used to be duplicated in labels.py; now the settings file is the
only copy, so it is what has to be well-formed."""

import os
import re
import unittest

from . import jsonc
from .labels import label_tag

_PACKAGE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SETTINGS = os.path.join(_PACKAGE, "GitHubPullRequest.sublime-settings")


def _packaged_settings():
    return jsonc.load_file(_SETTINGS)


class LabelTagTest(unittest.TestCase):
    def test_tag(self):
        cases = {
            "with_emoji": ({"emoji": "💡", "label": "suggestion"}, "💡 suggestion"),
            "without_emoji": ({"label": "suggestion"}, "suggestion"),
            "empty_emoji": ({"emoji": "", "label": "note"}, "note"),
        }

        for name, (entry, expected) in cases.items():
            with self.subTest(name):
                self.assertEqual(label_tag(entry), expected)


class PackagedSettingsTest(unittest.TestCase):
    def setUp(self):
        self.settings = _packaged_settings()

    def test_comment_labels_are_well_formed(self):
        labels = self.settings["comment_labels"]

        self.assertTrue(labels)

        for entry in labels:
            with self.subTest(entry.get("label")):
                self.assertIn("label", entry)
                self.assertIn("description", entry)
                self.assertTrue(label_tag(entry))

    def test_ships_the_defaults_the_plugin_reads(self):
        # plugin.py no longer carries fallbacks for these, so a missing key here would
        # silently disable the label picker or the agent command.
        for key in (
            "auto_show_popup",
            "show_gutter_icon",
            "hide_outdated",
            "hide_resolved",
            "gutter_icon",
            "conventional_comments",
            "comment_labels",
            "agent_command",
            "agent_review_prompt",
            "terminal_command",
        ):
            with self.subTest(key):
                self.assertIn(key, self.settings)

    def test_agent_command_is_a_list(self):
        self.assertIsInstance(self.settings["agent_command"], list)
        self.assertTrue(self.settings["agent_command"])

    def test_terminal_command_carries_both_placeholders(self):
        terminal = self.settings["terminal_command"]

        self.assertIsInstance(terminal, list)
        self.assertTrue(any("{command}" in part for part in terminal))
        self.assertTrue(any("{cwd}" in part for part in terminal))

    def test_agent_prompt_only_interpolates_known_placeholders(self):
        # The prompt goes through str.format, so every brace in it must be the {base} or
        # {output} placeholder or the launch fails at format time.
        prompt = self.settings["agent_review_prompt"]

        self.assertIn("{base}", prompt)
        self.assertIn("{output}", prompt)
        self.assertEqual(set(re.findall(r"\{(\w*)\}", prompt)), {"base", "output"})
        self.assertTrue(prompt.format(base="main", output="/tmp/out.json"))


if __name__ == "__main__":
    unittest.main()
