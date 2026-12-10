"""Every Python example in the docs that runs on the simulator is run here, so the
documentation can't drift from the code. Examples that connect to real hardware
("lan" or "dll"), or that are marked with an HTML comment <!-- no-test --> on the line
before them (for example a network scan), are skipped."""
import re
from pathlib import Path

import pytest

DOCS = Path(__file__).parents[1] / "docs"
EXAMPLES = []
for md in sorted(DOCS.rglob("*.md")):
    blocks = re.findall(r"(<!-- no-test -->\n)?```python\n(.*?)```", md.read_text(), re.DOTALL)
    for i, (skip, block) in enumerate(blocks):
        if skip or re.search(r"connect\(\s*\"(lan|dll)\"", block):
            continue
        EXAMPLES.append(pytest.param(block, id=f"{md.relative_to(DOCS)}#{i + 1}"))


@pytest.mark.parametrize("code", EXAMPLES)
def test_doc_example_runs(code):
    exec(compile(code, "<doc example>", "exec"), {"__name__": "__doc_example__"})  # noqa: S102 - our own docs
