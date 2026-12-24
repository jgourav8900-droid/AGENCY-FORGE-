---
name: Safe refactoring
description: Improve code structure while preserving observable behavior through small verified steps.
---
# Safe refactoring
1. Identify the behavior and public interfaces that must remain stable.
2. Inspect callers and existing tests before changing structure.
3. Make one cohesive, behavior-preserving change at a time.
4. Run relevant tests and compare the resulting diff for accidental behavior changes.
5. Report what became simpler and any behavior that intentionally changed.
