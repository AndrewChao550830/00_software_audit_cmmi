# Project: Software Audit CMMI

## Project Overview
This project performs compliance audits based on multiple frameworks (CMMI, ISO 27001, OWASP, etc.) on software source code and documentation.

## Workflow: Audit & Remediation Pipeline
1. **Audit Execution**: Run the audit suite across all frameworks.
2. **Consolidation**: Execute the consolidator to create `local_test_output/consolidated_full.json`.
3. **Management Transformation**: Invoke the `generate-management-remediation` skill (located in `skills/pipelines/`) to translate technical gaps into a management-oriented remediation plan.
4. **Final Delivery**: Review and deliver `local_test_output/remediation_plan_management.md` to stakeholders.

## Coding Standards
- Follow TDD (Test-Driven Development).
- Ensure all audit results are consolidated before generating management reports.
- Maintain a strict mapping between Gaps (Technical) and Remediation (Management).
