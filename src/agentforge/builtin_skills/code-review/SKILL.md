---
name: Code review
description: Review a change for correctness, regressions, security issues, and missing tests.
---
# Code review
1. Read the diff and the surrounding code before judging it.
2. Trace changed behavior through callers, inputs, failure paths, and compatibility boundaries.
3. Prioritize concrete defects and cite file/line evidence; separate findings from questions.
4. Check tests for the changed behavior and identify important untested cases.
5. Report findings by severity, then give a concise summary when no material issue is found.
