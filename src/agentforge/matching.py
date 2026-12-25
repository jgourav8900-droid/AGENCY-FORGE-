"""Small, deterministic token normalization shared by skill and role routing."""

from __future__ import annotations

import re

ALIASES = {
    "qa": "test",
    "quality": "test",
    "tests": "test",
    "testing": "test",
    "tested": "test",
    "pytest": "test",
    "checks": "check",
    "checking": "check",
    "bugs": "bug",
    "debugging": "debug",
    "regressions": "regression",
    "fixes": "fix",
    "fixing": "fix",
    "verification": "verify",
    "verified": "verify",
    "auth": "security",
    "authentication": "security",
    "authorization": "security",
    "oauth": "security",
    "permissions": "permission",
    "secrets": "secret",
    "vulnerabilities": "vulnerability",
    "vulnerable": "vulnerability",
    "databases": "database",
    "postgresql": "postgres",
    "sqlite": "database",
    "queries": "query",
    "schemas": "schema",
    "dependencies": "dependency",
    "deployments": "deploy",
    "deployment": "deploy",
    "pipelines": "pipeline",
    "releases": "release",
    "documentation": "docs",
    "guides": "guide",
    "configurations": "config",
    "configs": "config",
    "endpoints": "endpoint",
    "interfaces": "interface",
    "migrations": "migration",
    "architectures": "architecture",
    "designs": "design",
    "fuzzing": "fuzz",
    "scans": "scan",
    "audits": "audit",
    "reviews": "review",
}


def normalize_terms(value: str) -> set[str]:
    return {ALIASES.get(word.lower(), word.lower()) for word in re.findall(r"[a-zA-Z0-9_]+", value)}
