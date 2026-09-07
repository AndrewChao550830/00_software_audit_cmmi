# Skill: generate-management-remediation

This skill transforms a technical compliance audit report (typically a consolidated JSON report) into a management-oriented remediation plan.

## Trigger
Use this skill after the consolidation process has created a `consolidated_full.json` report and before final delivery to stakeholders.

## Logic Flow
1. **Parse Technical Gaps**: Read the `gap_matrix` and `exec_summary` from the `consolidated_full.json` report.
2. **Translate Language**: Convert "Gap/Issue" language (e.g., "Lack of X") into "Objective/Action" language (e.g., "Implement X to achieve Y").
3. **Artifact Mapping**: For each high/critical gap, map it to specific industry-standard documents:
    - RBAC/Auth $\rightarrow$ Permission Matrix, Auth Tech Spec.
    - Traceability $\rightarrow$ RTM (Requirement Traceability Matrix), Baseline Doc.
    - Hardcoding $\rightarrow$ Config Dictionary, Deployment Guide.
    - Governance $\rightarrow$ InfoSec Policy, Risk Assessment Report.
4. **Categorization**: Group actions into themes: Identity & Access, Quality Assurance, System Stability, and Organizational Governance.
5. **Prioritization**: Assign a roadmap (Immediate $\rightarrow$ Short-term $\rightarrow$ Strategic) based on the `severity` in the gap matrix.
6. **Output Generation**: Produce a Markdown file `remediation_plan_management.md` following a professional management report structure.

## Execution Steps
1. **Input**: Locate `local_test_output/consolidated_full.json`.
2. **Analysis**:
   - Extract `gap_id`, `issue`, `severity`, and `root_cause`.
   - Extract `top_3_critical_risks`.
3. **Synthesis**:
   - Create a mapping table: Gap $\rightarrow$ Technical Refactoring $\rightarrow$ Management Remediation $\rightarrow$ Goal.
   - For each identified gap, generate a dual-track plan:
     - **Technical Implementation Path**:
       - Refactoring Goal (Current Anti-pattern $\rightarrow$ Target Pattern)
       - Affected Modules/Files
       - Step-by-Step Implementation Steps
       - Validation Criteria (How to prove it's fixed)
     - **Document Supplement Plan**:
       - Document Type
       - Key Content (Bullet points)
       - Purpose/Goal
4. **Formatting**: Use a table for the roadmap and headers for the detailed plans.
5. **Save**: Write the result to `local_test_output/remediation_plan_management.md`.

## Output Format
The final output must contain:
- Executive Summary
- Gap-to-Remediation Mapping Table (including Technical Refactoring column)
- Detailed Technical Implementation & Document Supplement Plan (by category)
- Implementation Roadmap (Phased approach, linking technical fix to doc delivery)
