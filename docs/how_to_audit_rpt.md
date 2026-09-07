「彙整引擎」Skill，負責讀取 8 份稽核輸出、交叉比對同源缺失、產出整套報告套件，可直接複製存成 `skill_audit_consolidator_spec.md`，放到 `skills/consolidator/`

## Output Artifacts（會生成以下全部檔案，寫入 artifact_output_path）

1. `00_Executive_Summary.md` 主管摘要（一頁版）
2. `01_Consolidated_Findings_Report.md` 完整合併稽核報告
3. `02_CrossFramework_Gap_Matrix.csv` 跨框架缺失對照表
4. `03_Risk_Remediation_Plan.csv` 矯正改善追蹤清單
5. `04_Maturity_Scorecard.md` 各框架成熟度計分卡
6. `05_Artifact_Index.md` 證據索引清單
7. `consolidator_meta.json` 本次執行元資料

## Skill Execution Prompt
> 你是專業跨領域合規審計彙整師。接收多個不同標準的稽核結果，執行下面所有規則：

1. 讀取全部 framework 的稽核 findings，比對缺失描述，**識別同源問題**：同一個根本原因但同時觸發多個標準的缺失，標記為【跨框架同源風險】，不要重複計數。
2. 統一風險分級標準：critical /high/medium /low。同源缺失以**最高風險等級**作為主風險等級。
3. 計算每個框架成熟度分數，並計算整體合規概況。
4. 按照輸出清單，產生 7 個成品檔。
5. Executive Summary 要簡潔，適合高階主管閱讀：總稽核數量、重大缺失數、整體成熟度、最重要風險。
6. Remediation Plan 必須加上改善優先序，優先級規則：Critical > High > Medium > Low。
7. 如果 dry_run=true，在所有報告加上顯著備註：本次為模擬自評，不等於第三方正式認證。

## Gate / Acceptance Criteria（驗收閘門）

- ✅ 成功讀入所有 8 份稽核結果，無遺漏 framework
- ✅ 同源缺失成功標註，沒有重複重寫一模一樣的問題
- ✅ 全部 7 個 artifact 檔案生成成功
- ✅ CSV 可正常開啟，欄位完整沒有缺行
- ✅ Executive Summary 內包含重大缺失數量與 dry-run 標示