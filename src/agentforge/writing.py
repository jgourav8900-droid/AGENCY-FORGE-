"""Local prose review suggestions; no text is changed automatically."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

FILLER = {"actually", "basically", "clearly", "definitely", "obviously", "simply", "very", "really"}
PATTERNS = [
    (
        "meta_preface",
        re.compile(r"\b(?:it is|it's) (?:important|worth|interesting) to note that\b", re.I),
        "Remove the preface and state the point directly.",
    ),
    (
        "empty_conclusion",
        re.compile(r"\b(?:in conclusion|to summarize|to sum up)\b[:,]?\s*", re.I),
        "Remove the announcement and keep the conclusion itself.",
    ),
    (
        "formulaic_transition",
        re.compile(r"\b(?:furthermore|moreover|additionally)\b[:,]?\s*", re.I),
        "Use a direct transition or connect the ideas without a signpost.",
    ),
    (
        "false_contrast",
        re.compile(r"\bnot only\b.*?\bbut also\b", re.I),
        "Check whether the paired contrast adds meaning; state the two facts plainly if not.",
    ),
    (
        "corporate_verb",
        re.compile(r"\b(?:utilize|leverage|foster)\b", re.I),
        "Prefer a plain verb such as use, support, or help when it keeps the meaning.",
    ),
    (
        "inflated_metaphor",
        re.compile(r"\b(?:landscape|tapestry|realm|pivotal|transformative)\b", re.I),
        "Replace broad emphasis with the specific thing that changed.",
    ),
    (
        "vague_quantity",
        re.compile(r"\b(?:various|numerous|a wide range of)\b", re.I),
        "Name the items or give a count when the source supports it.",
    ),
]
REPLACEMENTS = [
    (re.compile(r"\bdue to the fact that\b", re.I), "because"),
    (re.compile(r"\bin order to\b", re.I), "to"),
    (re.compile(r"\bat this point in time\b", re.I), "now"),
    (re.compile(r"\bmake use of\b", re.I), "use"),
    (re.compile(r"\butilize\b", re.I), "use"),
    (re.compile(r"\bleverage\b", re.I), "use"),
    (re.compile(r"\bit is important to note that\s*", re.I), ""),
    (re.compile(r"\bit's important to note that\s*", re.I), ""),
    (re.compile(r"\bit is worth noting that\s*", re.I), ""),
    (re.compile(r"\bin conclusion[:,]?\s*", re.I), ""),
    (re.compile(r"\bto summarize[:,]?\s*", re.I), ""),
    (re.compile(r"\bfurthermore[:,]?\s*", re.I), ""),
    (re.compile(r"\bmoreover[:,]?\s*", re.I), ""),
    (re.compile(r"\badditionally[:,]?\s*", re.I), ""),
]


def review_writing(path: str | Path, propose_rewrite: bool = False) -> dict[str, Any]:
    source = Path(path).resolve()
    if not source.is_file() or source.stat().st_size > 1_000_000:
        raise ValueError("Writing review needs an existing file no larger than 1 MB.")
    content = source.read_text(encoding="utf-8", errors="replace")
    findings: list[dict[str, Any]] = []
    in_frontmatter = False
    in_fence = False
    for number, line in enumerate(content.splitlines(), 1):
        if number == 1 and line.strip() == "---":
            in_frontmatter = True
            continue
        if in_frontmatter:
            if line.strip() == "---":
                in_frontmatter = False
            continue
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or not line.strip() or line.lstrip().startswith(("#", "|", ">", "- ", "* ")):
            continue
        scan = re.sub(r"`[^`]*`|https?://\S+|\[[^\]]*\]\([^)]*\)", "", line)
        line_words = re.findall(r"\b[\w'-]+\b", scan)
        for sentence in re.split(r"(?<=[.!?])\s+", scan):
            words = re.findall(r"\b[\w'-]+\b", sentence)
            if len(words) > 42:
                findings.append(
                    {
                        "line": number,
                        "code": "long_sentence",
                        "message": f"This sentence has {len(words)} words; consider splitting it.",
                    }
                )
        found = sorted({word.lower().strip(".,:;!?()[]{}\"'") for word in line_words} & FILLER)
        if found:
            findings.append(
                {
                    "line": number,
                    "code": "filler_word",
                    "message": "Review filler word(s): " + ", ".join(found),
                }
            )
        for code, pattern, message in PATTERNS:
            match = pattern.search(scan)
            if match:
                findings.append(
                    {
                        "line": number,
                        "code": code,
                        "matched_text": match.group(0).strip(),
                        "message": message,
                    }
                )
    result = {
        "file": str(source),
        "findings": findings,
        "changed_file": False,
        "note": "Heuristic review only. It does not infer authorship; check false positives and preserve the writer's voice and facts.",
    }
    if propose_rewrite:
        proposed = content
        for pattern, replacement in REPLACEMENTS:
            proposed = pattern.sub(replacement, proposed)
        result["proposed_text"] = proposed
        result["rewrite_note"] = (
            "Only low-risk phrase substitutions were proposed. The source file was not changed; inspect the result before using it."
        )
    return result
