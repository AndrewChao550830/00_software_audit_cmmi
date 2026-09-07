# Skill: skill_audit_consolidator_spec
## Skill Metadata
- Skill ID: audit_consolidator
- Name: 跨框架稽核結果彙整器
- Description: 讀取8套獨立合規稽核的輸出成果，自動交叉辨識同源缺失、統一風險等級、計算整體成熟度，輸出全套跨框架合規報告套件。
- Version: 1.0
- Type: Audit Consolidator

## Input Schema
```json
{
  "audit_results": [
    {
      "framework_name": "string",
      "maturity_score": "number",
      "findings": [
        {
          "finding_id": "string",
          "risk_level": "critical|high|medium|low",
          "description": "string",
          "root_cause_hint": "string",
          "evidence_ref": "string",
          "is_compliant": "boolean"
        }
      ]
    }
  ],
  "org_name": "string",
  "audit_scope": "string",
  "dry_run": "boolean"
}
