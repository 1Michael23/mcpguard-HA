"""No invisible formatting characters in the source ("Trojan Source", CVE-2021-42574).

Zero-width and bidirectional control characters make code read differently from how it runs.
Where code needs one (for example to strip them from agent-controlled names), write it as an
escape such as \\u200b, never as the character itself.
"""

from __future__ import annotations

from pathlib import Path
import unicodedata

ROOT = Path(__file__).resolve().parents[2]
CHECKED = {".py", ".ts", ".js", ".json", ".yaml", ".yml", ".md", ".toml", ".nix", ".svg", ".sh", ".ini", ".css"}
SKIPPED = {".git", "node_modules", "__pycache__", ".demo", ".hypothesis", "dev-config", "result", ".direnv"}


def _files() -> list[Path]:
    found: list[Path] = []
    stack = [ROOT]
    while stack:
        for path in stack.pop().iterdir():
            if path.name in SKIPPED or path.is_symlink():
                continue
            if path.is_dir():
                stack.append(path)
            elif path.suffix in CHECKED:
                found.append(path)
    return found


def test_no_invisible_format_characters() -> None:
    files = _files()
    assert any(f.name == "mcpguard-panel.ts" for f in files), "the scan should reach the panel source"
    problems = []
    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        for line_no, line in enumerate(text.splitlines(), 1):
            bad = sorted({f"U+{ord(ch):04X}" for ch in line if unicodedata.category(ch) == "Cf"})
            if bad:
                problems.append(f"{path.relative_to(ROOT)}:{line_no}: {', '.join(bad)}")
    assert not problems, "invisible formatting characters (write them as escapes):\n" + "\n".join(problems)
