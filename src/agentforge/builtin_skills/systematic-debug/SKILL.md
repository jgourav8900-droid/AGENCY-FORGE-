---
name: Systematic debugging
description: Trace a reproducible failure to evidence, isolate its cause, and verify a targeted fix.
---
# Systematic debugging
1. Capture the exact failure, inputs, environment, and reproduction steps.
2. Find the narrowest failing boundary and inspect logs or state without exposing secrets.
3. Form one testable cause at a time; prefer a minimal reproduction.
4. Fix the cause, add a regression test, and run focused checks.
5. Summarize root cause, change, verification, and remaining uncertainty.
