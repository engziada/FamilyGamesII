"""
Unit tests for tokens.css structure.

Validates:
- Requirements 6.2: No CSS custom properties defined outside :root or [data-theme] blocks
- Requirements 6.3: All :root blocks have matching closing braces (balanced)

These tests parse tokens.css as plain text and verify structural correctness.
"""

import re
import unittest
from pathlib import Path

# Resolve tokens.css relative to this test file's location
TOKENS_CSS_PATH = Path(__file__).parent.parent / "static" / "css" / "tokens.css"


def load_tokens_css() -> str:
    """Load and return the raw text of tokens.css."""
    return TOKENS_CSS_PATH.read_text(encoding="utf-8")


def strip_comments(css: str) -> str:
    """Remove /* ... */ CSS comments from text."""
    return re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)


def get_block_ranges(css: str):
    """
    Walk the (comment-stripped) CSS character by character, tracking brace depth.

    Returns a list of dicts, each describing a top-level block:
        {
          "selector": str,    # text before the opening brace
          "start": int,       # index of opening '{'
          "end": int,         # index of closing '}'
          "content": str,     # text between braces (exclusive)
        }

    Only top-level blocks (brace depth 0 → 1) are recorded; nested blocks
    (e.g. the :root inside @media) are captured as part of their parent's
    content and not emitted as separate entries.
    """
    blocks = []
    depth = 0
    block_start = None
    selector_end = None

    i = 0
    while i < len(css):
        ch = css[i]
        if ch == "{":
            if depth == 0:
                block_start = i
                selector_end = i
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0 and block_start is not None:
                selector = css[:selector_end].rsplit("}", 1)[-1].strip()
                blocks.append(
                    {
                        "selector": selector,
                        "start": block_start,
                        "end": i,
                        "content": css[block_start + 1 : i],
                    }
                )
                block_start = None
        i += 1

    return blocks, depth  # depth != 0 means unbalanced braces


def is_root_or_data_theme_selector(selector: str) -> bool:
    """
    Return True if the selector is a :root block or a [data-theme] block
    (including @media wrappers that contain them).
    """
    selector = selector.strip()
    return (
        selector == ":root"
        or selector.startswith(":root ")
        or "[data-theme" in selector
        or selector.startswith("@media")  # @media may wrap a :root inside
    )


class TestTokensCssExists(unittest.TestCase):
    """Sanity check — the file must be present."""

    def test_file_exists(self):
        self.assertTrue(
            TOKENS_CSS_PATH.exists(),
            f"tokens.css not found at {TOKENS_CSS_PATH}",
        )


class TestTokensCssBalancedBraces(unittest.TestCase):
    """Requirement 6.3 — every opening brace must have a matching closing brace."""

    def test_braces_are_balanced(self):
        css = strip_comments(load_tokens_css())
        _, remaining_depth = get_block_ranges(css)
        self.assertEqual(
            remaining_depth,
            0,
            "tokens.css has unbalanced braces: one or more :root blocks are not properly closed.",
        )

    def test_no_unclosed_root_block(self):
        """
        A more targeted check: scan for ':root {' occurrences and verify each
        one is followed by a matching closing brace before the next top-level
        selector (or end-of-file).
        """
        raw = load_tokens_css()
        css = strip_comments(raw)

        # Find every :root { opening
        root_opens = [m.start() for m in re.finditer(r":root\s*\{", css)]

        for pos in root_opens:
            brace_pos = css.index("{", pos)
            depth = 0
            closed = False
            for ch in css[brace_pos:]:
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        closed = True
                        break
            self.assertTrue(
                closed,
                f"Found an unclosed :root block starting at position {pos} in tokens.css.",
            )


class TestTokensCssCustomPropertiesScope(unittest.TestCase):
    """
    Requirement 6.2 — CSS custom properties (--*) must only appear inside
    :root { } or [data-theme] blocks, never at the top level.
    """

    def _collect_custom_props_outside_valid_blocks(self):
        """
        Return a list of (line_number, line_text) for every line that declares
        a --* custom property but is NOT inside a :root or [data-theme] block.
        """
        raw = load_tokens_css()
        css = strip_comments(raw)

        blocks, _ = get_block_ranges(css)

        # Build a set of character positions that are inside valid blocks
        valid_ranges = []
        for block in blocks:
            if is_root_or_data_theme_selector(block["selector"]):
                valid_ranges.append((block["start"] + 1, block["end"]))

        def in_valid_block(pos: int) -> bool:
            for start, end in valid_ranges:
                if start <= pos < end:
                    return True
            return False

        violations = []
        for m in re.finditer(r"--[\w-]+\s*:", css):
            if not in_valid_block(m.start()):
                # Map back to original (un-stripped) file for readable error
                # We report the stripped CSS position for simplicity
                snippet = css[max(0, m.start() - 30) : m.end() + 30].replace("\n", " ")
                violations.append(snippet)

        return violations

    def test_no_custom_props_outside_root_or_data_theme(self):
        violations = self._collect_custom_props_outside_valid_blocks()
        self.assertEqual(
            violations,
            [],
            "Found CSS custom properties (--*) declared outside a :root or [data-theme] block:\n"
            + "\n".join(f"  …{v}…" for v in violations),
        )


class TestTokensCssOpacitySubtle(unittest.TestCase):
    """
    Requirement 6.2 (specific variable) — --opacity-subtle must be defined
    inside the primary :root block.
    """

    def test_opacity_subtle_defined_in_root(self):
        raw = load_tokens_css()
        css = strip_comments(raw)

        blocks, _ = get_block_ranges(css)

        found = False
        for block in blocks:
            if block["selector"].strip() == ":root":
                if re.search(r"--opacity-subtle\s*:", block["content"]):
                    found = True
                    break

        self.assertTrue(
            found,
            "--opacity-subtle is not defined inside a top-level :root { } block in tokens.css.",
        )

    def test_opacity_subtle_value_is_correct(self):
        """Verify the value matches the design spec (0.7)."""
        raw = load_tokens_css()
        css = strip_comments(raw)

        match = re.search(r"--opacity-subtle\s*:\s*([^;]+);", css)
        self.assertIsNotNone(match, "--opacity-subtle declaration not found in tokens.css.")
        value = match.group(1).strip()
        self.assertEqual(
            value,
            "0.7",
            f"--opacity-subtle expected value 0.7 but got '{value}'.",
        )


if __name__ == "__main__":
    unittest.main()
