## 關於 Harness `dependsOn` 機制說明

1. `dependsOn` 寫在 stage 層級，接受**Stage identifier 清單**，不是 Stage 名稱，所以使用 `s01_cmmi_dev_audit` 這種 identifier，是 Harness 原生語法。
2. 循序鏈：
`s01_cmmi_dev_audit` → `s02_cmmi_svc_audit` → `s03_iso27001_audit` → `s04_owasp_audit` → `s05_iso25010_audit` → `s06_iec62304_audit` → `s07_coso_audit` → `s08_cobit_audit` → `s09_final_summary`
3. 搭配原有 `failureStrategy.action: Continue`：
   - 就算前一個 Stage 狀態為 Failed/Warning，**仍然會繼續執行後續 Stage**（適合完整跑完所有稽核再看全部缺失）
   - 如果需要「前 Stage 失敗直接停止整個管線」，只要全域變數 `fail_pipeline_on_audit_failure` 改成 `true`，Harness 遇到 Stage 失敗，後續依賴 Stage 就不會觸發
4. 相容 Harness AI Skill 執行器，不需要額外 Plugin。

## Mermaid（可匯入 Draw.io）管線依賴圖

預覽

查看代碼

```
flowchart LR
    A["s01_cmmi_dev_audit<br/>CMMI DEV"] --> B["s02_cmmi_svc_audit<br/>CMMI SVC"]
    B --> C["s03_iso27001_audit<br/>ISO27001"]
    C --> D["s04_owasp_audit<br/>OWASP ASVS+Top10"]
    D --> E["s05_iso25010_audit<br/>ISO25010"]
    E --> F["s06_iec62304_audit<br/>IEC62304"]
    F --> G["s07_coso_audit<br/>COSO 內控"]
    G --> H["s08_cobit_audit<br/>COBIT2019"]
    H --> I["s09_final_summary<br/>Consolidator 彙整報告"]
```
## 設定前置作業（Harness UI 要先建好）

1. **Slack Connector**
   - 建立 Slack Connector，ID：`slack_account_conn`（YAML 內 connectorRef 參考）
   - 給 Bot 權限：發送訊息到目標頻道，開啟 Webhook / Slack App OAuth
2. **Artifact Repository**
   - 建立 Harness Artifact Repository，填入`harness_artifact_repo_ref`變數
   - 前面 AiSkill 的 outputArtifactPath 會自動上傳到此 Repo，Download Step 再取回本地
3. 變數覆寫：
   - `slack_channel`：可在 UI 直接改成`#audit-management`等目標頻道

## 更新後 Mermaid 圖（可匯入 Draw.io）

預覽

查看代碼

```
flowchart LR
    A["s01_cmmi_dev_audit<br/>CMMI DEV"] --> B["s02_cmmi_svc_audit<br/>CMMI SVC"]
    B --> C["s03_iso27001_audit<br/>ISO27001"]
    C --> D["s04_owasp_audit<br/>OWASP ASVS+Top10"]
    D --> E["s05_iso25010_audit<br/>ISO25010"]
    E --> F["s06_iec62304_audit<br/>IEC62304"]
    F --> G["s07_coso_audit<br/>COSO 內控"]
    G --> H["s08_cobit_audit<br/>COBIT2019"]
    H --> I["s09_final_summary<br/>Consolidator<br/>↓Artifact Download<br/>↓Slack通知"]
```

豆包

你的 AI 助理，為每日工作學習提供助力

## 可選強化方向（下一輪）

你可以選擇其中一項繼續擴充：

1. **新增排程觸發器**：每月 1 號凌晨自動跑完整套稽核（Pipeline Trigger Schedule）
2. 加上**條件判斷**：若稽核發現 Critical 等級缺失，Slack 訊息改為緊急紅色警示
3. 新增 Step 把矯正清單自動匯入 Jira 建立 Issue


# 簡單澄清：不完全是「直接掃 VS Code / GitHub 裡全部腳本」，我用白話講清楚邊界
> ✅ 核心概念：**證據來源可以包含 GitHub Repo 的程式碼、腳本、文件，但不是 Skill 直接去讀 VS Code；VS Code 只是工程師寫程式的本機編輯器，稽核不會讀你本機VS Code。**

## 1. 資料來源在哪裡？
- **VS Code**：只是開發者本機電腦的編輯器，**Pipeline/Skill 不會、也不能掃你電腦 VS Code**。
- **GitHub Repository**：這才是遠端真實證據庫。
  - 可以把 GitHub 作為**證據存放點**：程式碼、README、流程文件、測試報告、變更記錄、issue、PR記錄。
  - Harness Pipeline 在執行時，會先 `git clone` GitHub repo（抓一份到Pipeline執行環境），再交給各Skill讀取分析。

## 2. 兩種不同類型的Skill檢查，要分開理解
### 類型A：程式/腳本安全類（OWASP、ISO25010）
✅ 會讀 repo 內的程式、腳本、API程式：
- OWASP Skill：掃程式原始碼，找常見漏洞、不安全寫法
- ISO25010 Skill：讀程式架構、測試文件，評估軟體品質（可靠度、可維護性）

### 類型B：流程/管理體系類（CMMI、ISO27001、COSO、COBIT、IEC62304）
❗**不是掃程式碼，而是讀Repo裡的流程文件、證據文件**
這些標準看的不是程式本身，是「團隊有沒有落實流程」：
- 需求文件、變更控制單、測試計畫、資安政策、權限清單、內控記錄
- 這些文件**也可以存放在GitHub Repo（docs資料夾）**
> Skill會讀這些Markdown/Word/CSV證據檔，逐條對照標準控制項，判斷符合或不符合。

## 3. 整套Pipeline的真實流程（對應你剛才的問題）
```
GitHub Repo（程式+腳本+流程證據文件）
        ↓
Harness Pipeline啟動 → Git Clone 把Repo拉到執行環境
        ↓
8支Skill循序執行：
├─ OWASP / ISO25010：分析repo內程式、腳本原始碼
└─ CMMI/ISO27001/COSO/COBIT…：讀repo內的流程證據文件
        ↓
每個Skill各自輸出該標準的稽核成果
        ↓
Consolidator彙整所有結果 → 全套跨框架報告
        ↓
打包Artifact + Slack通知
```

## 4. 重要邊界（給主管解釋時可以講）
1. **不會監控工程師本機VS Code**：只抓GitHub上已經commit、推上repo的內容；本機未commit的草稿不會被掃。
2. **不是只有掃Code**：一半的Skill是審「管理流程證據」，不是看腳本漏洞。如果repo沒有放上流程文件，這幾項Skill會直接判定「證據不足、不符合」。
3. 這是**內部自評稽核**，不等於正式第三方認證；是幫團隊提早找出缺失、準備外部審查。

## 5. 補充：可選的觸發方式
- 手動觸發：手動啟動Pipeline，掃當前GitHub主分支
- 自動排程：每月固定時間自動拉取main分支做全套稽核
- （可擴充）PR觸發：每當有程式碼合併進main時，執行輕量版稽核