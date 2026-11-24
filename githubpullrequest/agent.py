import hashlib
import json
import os
from typing import Dict, List, Optional, Tuple

from .labels import label_tag


def _temp_path(root: str, tmpdir: str, suffix: str) -> str:
    digest = hashlib.sha1(root.encode("utf-8")).hexdigest()[:12]

    return os.path.join(tmpdir, f"githubpullrequest-agent-{digest}{suffix}")


def output_path(root: str, tmpdir: str) -> str:
    """Where the review agent writes its findings for this repository. Derived from the
    root so the launch and the import agree without storing anything."""
    return _temp_path(root, tmpdir, ".json")


def prompt_path(root: str, tmpdir: str) -> str:
    """File holding the review prompt. A terminal takes the command as typed input and
    caps a line at 1024 bytes, so the command reads the prompt from here instead of
    carrying it."""
    return _temp_path(root, tmpdir, ".prompt.md")


def _positive_int(value) -> Optional[int]:
    # bool is an int subclass, and `true` is not a line number. Agents often quote
    # numbers, so a digit string is accepted.
    if isinstance(value, str) and value.strip().isdigit():
        value = int(value.strip())

    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        return None

    return value


def _parse_item(item) -> Tuple[Optional[Dict], Optional[str]]:
    if not isinstance(item, dict):
        return None, "not an object"

    path = item.get("path")
    if not isinstance(path, str) or not path.strip():
        return None, "missing path"

    body = item.get("body")
    if not isinstance(body, str) or not body.strip():
        return None, "missing body"

    line = _positive_int(item.get("line"))
    if line is None:
        return None, "missing or invalid line"

    start_line = item.get("start_line")
    if start_line is not None:
        start_line = _positive_int(start_line)
        if start_line is None:
            return None, "invalid start_line"

        # A reversed range is an obvious slip, not a reason to lose the finding.
        start_line, line = min(start_line, line), max(start_line, line)

    label = item.get("label")
    if not isinstance(label, str):
        label = ""

    path = path.strip()
    if path.startswith("./"):
        path = path[2:]

    return {
        "path": path,
        "line": line,
        "start_line": start_line if start_line is not None else line,
        "label": label.strip(),
        "body": body.strip(),
    }, None


def parse_findings(text: str) -> Tuple[List[Dict], List[str]]:
    """Findings from the agent's JSON file plus one reason per rejected item. Raises
    ValueError when the file as a whole is not a JSON array."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as err:
        raise ValueError(f"not valid JSON: {err}") from None

    if not isinstance(data, list):
        raise ValueError("expected a JSON array of findings")

    findings = []
    skipped = []
    for index, item in enumerate(data, start=1):
        finding, reason = _parse_item(item)
        if finding is None:
            skipped.append(f"item {index}: {reason}")
            continue

        findings.append(finding)

    return findings, skipped


def comment_body(finding: Dict, labels: List[Dict]) -> str:
    """Comment text with the finding's label as a Conventional Comments prefix, using
    the configured entry (emoji included) when one matches."""
    label = finding["label"]
    if not label:
        return finding["body"]

    for entry in labels:
        if entry["label"].lower() == label.lower():
            label = label_tag(entry)
            break

    return f"{label}: {finding['body']}"
