"""pytest collection policy.

`scripts/test_analysis_v5.py` and `scripts/test_harness_v5_audit.py` are
script-form suites: they execute their checks at import time and end with
`sys.exit(0)`. Collecting them makes pytest abort the whole session with
`SystemExit: 0` (verified: `pytest --collect-only -q` -> "2 tests collected,
2 errors"). They are still run, just out of band: `make audit` invokes each
one directly (70 + 94 checks, both `ALL PASS`).

`evidence/` is a pinned third-party source snapshot (mit/agent-governance);
its vendored tests are not this repo's tests and are excluded for the same
reason.

Nothing is deleted or skipped: the suites below keep running on every
`make audit`, and `pytest tests` still collects the two real test functions.
"""
collect_ignore_glob = [
    "scripts/test_*.py",
    "evidence/*",
]
