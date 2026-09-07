```markdown
# 00_software_audit_cmmi
Harness AI Skill｜跨框架軟體研發合規自動稽核管線

> GitHub Repo：https://github.com/AndrewChao550830/00_software_audit_cmmi.git

## 📖 專案簡介
本專案基於 Harness AI Skill 建構一套**多標準合規自動稽核系統**，一次執行8大產業標準稽核，自動交叉辨識同源缺失、統一風險等級，輸出完整稽核報告套件，稽核完成後自動推送 Slack 通知。

稽核標準清單：
- CMMI V2 工程流程稽核（CMMI DEV）
- CMMI V2 服務流程稽核（CMMI SVC）
- ISO27001 資安管理系統稽核
- OWASP ASVS + Top10 應用安全稽核
- ISO25010 軟體品質模型稽核
- IEC62304 醫療軟體生命週期稽核
- COSO 內部控制框架稽核
- COBIT IT治理框架稽核

稽核結束後由 Consolidator（跨框架彙整器）合併全部稽核結果，產生主管摘要、完整缺失報告、跨框架對照表、矯正計劃、成熟度計分卡等成品。

## 📂 專案目錄結構
```
00_software_audit_cmmi/
├── README.md                     # 專案說明文件
├── sample_evidence/              # 測試用證據範例（流程文件、README等）
├── skills/
│   ├── audit_frameworks/         # 8大核心稽核框架 Skill Spec
│   ├── consolidator/             # 跨框架稽核結果彙整器 Skill
│   ├── pipelines/                # Harness Pipeline YAML 管線定義檔
│   └── auxiliary/                # 選配輔助Skill（程式碼檢查工具）
└── local_test_output/            # 本機測試產物（.gitignore，不提交Git）
```

## 🧩 核心元件說明
1. **audit_frameworks**
存放8套獨立合規稽核Skill，每個Skill負責讀取證據文件，輸出該標準的缺失清單與成熟度分數。

2. **consolidator 彙整器**
接收全部8組稽核輸出，執行：
- 同源缺失識別（同一根因觸發多個標準時，標記跨框架風險，不重複計數）
- 統一風險分級：Critical > High > Medium > Low
- 自動生成全套報告工件

3. **pipelines**
Harness管線定義，循序執行各稽核Stage，全部稽核完成後執行彙整、打包Artifact、Slack通知。
> `pipeline_03_final_artifact_slack.yaml`：最終完整版（Stage依賴 + Artifact打包 + Slack通知）

4. **auxiliary**
擴充輔助Skill，可選用：程式碼標準檢查、Code Renderer、依賴套件安全掃描。

## ⚙️ 管線變數設定
```yaml
variables:
  - name: evidence_root_path
    value: ../../sample_evidence   # 證據文件根目錄
  - name: org_name
    value: 揚沛投資控股
  - name: audit_scope
    value: 軟體研發與IT系統內部合規自評
  - name: dry_run_mode
    value: true  # true=模擬自評；false=正式稽核
secrets:
  - name: slack_webhook # Slack通知Webhook，機密資訊不寫明文
```

## 🚀 本地驗證步驟（PowerShell）
### 1. 切換至Pipeline資料夾
```powershell
cd skills/pipelines
```
### 2. 批量驗證所有Skill相對路徑
```powershell
$paths = @(
    "../audit_frameworks/skill_cmmi_v2_engineering_task_spec.md",
    "../audit_frameworks/skill_cmmi_v2_task_spec.md",
    "../audit_frameworks/skill_iso27001_ism_management_spec.md",
    "../audit_frameworks/skill_owasp_asvs_top10_audit_spec.md",
    "../audit_frameworks/skill_iso25010_quality_audit_spec.md",
    "../audit_frameworks/skill_iec62304_medical_sw_spec.md",
    "../audit_frameworks/skill_coso_internal_control_spec.md",
    "../audit_frameworks/skill_cobit_it_governance_spec.md",
    "../consolidator/skill_audit_consolidator_spec.md",
    "../auxiliary/my-code-standard.yaml",
    "../auxiliary/skill_code_renderer.yaml",
    "../auxiliary/skill_dep_security.yaml",
    "../../sample_evidence"
)
Write-Host "`n==== 路徑檢查結果 ====`n"
foreach ($p in $paths) {
    $ok = Test-Path $p
    if($ok) { Write-Host "✅ $p" } else { Write-Host "❌ $p" }
}
```

## 📤 Git 提交 & 推送
```powershell
# 返回專案根目錄
cd ../..
git add .
git commit -m "重構專案資料夾結構，修正Skill相對路徑，清理重複consolidator檔案"
git push origin main
```

## 📄 Consolidator 輸出成品清單
執行完畢會產生以下報告工件：
1. `00_Executive_Summary.md`｜主管摘要（一頁版）
2. `01_Consolidated_Findings_Report.md`｜完整合併稽核報告
3. `02_CrossFramework_Gap_Matrix.csv`｜跨框架缺失對照表
4. `03_Risk_Remediation_Plan.csv`｜矯正改善追蹤清單
5. `04_Maturity_Scorecard.md`｜各框架成熟度計分卡
6. `05_Artifact_Index.md`｜證據索引清單
7. `consolidator_meta.json`｜本次稽核執行元資料

## ⚠️ 重要備註
1. VSCode無法Ctrl點擊跳轉specRef是編輯器限制，**以PowerShell Test-Path驗證為標準**。
2. Slack Webhook 請放在 Harness Secret，**禁止明文寫入YAML**。
3. `dry_run_mode=true` 為模擬自評，報告會標註「不等同第三方正式認證」。
4. `local_test_output/` 已加入 `.gitignore`，本機產生的報告不會提交到遠端Repo。

## 📌 授權
MIT License