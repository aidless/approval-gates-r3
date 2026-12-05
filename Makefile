# --- acceptance_backfill (EVAL_ACCEPTANCE_STANDARD.md P4) ---
# 证据来源: tests/
# 命令逐字取自该来源，未增删任何参数。
.PHONY: eval verify audit

eval:
	python3 -m pytest tests -q

verify:
	python3 scripts/make_descriptive_tables.py
	python3 scripts/verify_claim_ledger.py .

audit:
	python3 scripts/test_analysis_v5.py
	python3 scripts/test_harness_v5_audit.py
