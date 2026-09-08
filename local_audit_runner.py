#!/usr/bin/env python3
# local_audit_runner.py
# 本地離線稽核工作流｜fcc-proxy /v1/messages
# 修復：快取目錄未建立導致FileNotFoundError
# 功能：Markdown清理 + JSON安全解析 + Skill快取 + 證據檔Hash自動判斷原始碼變更、自動失效快取
import os
import json
import re
import time
import hashlib
from pathlib import Path
import requests
from typing import List, Dict, Any

# ===================== 【可機動調整參數區｜切換專案只改這一塊】 =====================
CONFIG = {
    # 目標專案原始碼資料夾 (Windows請用r""原始字串避免反斜線問題)
    "EVIDENCE_PATH": r"C:\Shares\Coding\Assets\12_stg_agentic",
    # Skill 定義檔根目錄（你的00_software_audit_cmmi repo根目錄）
    "SKILL_ROOT": r"C:\Shares\Coding\Assets\00_software_audit_cmmi\skills",
    # 報告輸出目錄
    "OUTPUT_ROOT": r"C:\Shares\Coding\Assets\00_software_audit_cmmi\local_test_output",
    # 快取存放目錄
    "CACHE_DIR": r"C:\Shares\Coding\Assets\00_software_audit_cmmi\local_test_output\cache",
    # 組織名稱、稽核範圍
    "ORG_NAME": "揚沛投資控股",
    "AUDIT_SCOPE": "投資策略分析管理系統原始碼與文件合規自評",
    "DRY_RUN": True,
    # ========= fcc-proxy 設定 =========
    # 需包含完整位址與路徑；若只填 host[:port]，程式會自動補上 /v1/messages
    "MODEL_ENDPOINT": "http://127.0.0.1:8082/v1/messages",
    # 主model（實測可用；2026/09 上游NIM nemotron系列不穩，改用gemma系列）
    "MODEL_NAME": "nvidia_nim/google/gemma-4-31b-it",
    # 失敗自動跳接的備援model清單（依序嘗試；放空清單[]則只用MODEL_NAME不切換）
    "MODEL_FALLBACKS": [
        "nvidia_nim/google/gemma-3-12b-it",
        "nvidia_nim/google/gemma-3-4b-it",
        "nvidia_nim/nvidia/nemotron-3-super-120b-a12b"
    ],
    # 同一model連續失敗幾次後就切換到下一個備援model
    "FAILS_BEFORE_SWITCH": 2,
    # fcc-proxy 的 ANTHROPIC_AUTH_TOKEN（Anthropic-style API key）
    "API_KEY": "freecc",
    "MAX_TOKENS": 8192,
    # 單次請求等待上限（秒）——上游NIM冷啟動/排隊時回應很慢，建議至少600秒
    "TIMEOUT": 900,
    # 呼叫失敗時的重試次數（不含第一次）——上游NIM偶發失敗，建議至少4次
    "MAX_RETRIES": 8,
    # 每次重試前的基本等待秒數（會隨失敗次數遞增：20, 30, 40...），給上游喘息恢復的時間
    "RETRY_WAIT_SECONDS": 20,
    # 是否強制重新跑所有Skill（True=忽略快取，全部重跑；False=有快取就讀取，續跑）
    "FORCE_RERUN": True,
    # 管理改造方案 Skill 定義檔路徑
    "MANAGEMENT_REMEDIATION_SPEC": "pipelines/generate-management-remediation.md",
    # ========= 證據截斷設定（防止超過模型上下文上限）=========
    # 每份證據檔最多放入prompt的字元數（超過會截斷並標記）
    "EVIDENCE_MAX_CHARS_PER_FILE": 3000,
    # 整個證據區塊的字元總預算（約 = 可用token數x3；gemma 128K上下文建議240000以內）
    "EVIDENCE_PROMPT_CHAR_BUDGET": 240000
}
# 8支稽核Skill清單，對應你資料夾內的檔案名稱
AUDIT_SKILLS = [
    {"name": "cmmi_dev", "spec_file": "audit_frameworks/skill_cmmi_v2_engineering_task_spec.md"},
    {"name": "cmmi_svc", "spec_file": "audit_frameworks/skill_cmmi_v2_task_spec.md"},
    {"name": "iso27001", "spec_file": "audit_frameworks/skill_iso27001_ism_management_spec.md"},
    {"name": "owasp", "spec_file": "audit_frameworks/skill_owasp_asvs_top10_audit_spec.md"},
    {"name": "iso25010", "spec_file": "audit_frameworks/skill_iso25010_quality_audit_spec.md"},
    {"name": "iec62304", "spec_file": "audit_frameworks/skill_iec62304_medical_sw_spec.md"},
    {"name": "coso", "spec_file": "audit_frameworks/skill_coso_internal_control_spec.md"},
    {"name": "cobit", "spec_file": "audit_frameworks/skill_cobit_it_governance_spec.md"},
]
CONSOLIDATOR_SPEC = "consolidator/skill_audit_consolidator_spec.md"
# ==================================================================================


def compute_file_hash(file_path: Path) -> str:
    """計算單一檔案sha256 hash"""
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def build_evidence_hash(evidence_dir: str) -> str:
    """
    掃描證據資料夾，對所有文字檔：路徑+檔案內容hash，排序後整體計算總hash
    只要任何檔案增刪/修改，總hash就會變，快取自動失效
    """
    evidence_path = Path(evidence_dir)
    allowed_ext = {".py", ".js", ".ts", ".md", ".txt", ".yaml", ".yml", ".json", ".html", ".css"}
    skip_dirs = {".git", "node_modules", "__pycache__", ".vscode"}
    file_hashes = []

    for root, dirs, files in os.walk(evidence_path):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        for fn in files:
            p = Path(root) / fn
            if p.suffix.lower() in allowed_ext:
                try:
                    fhash = compute_file_hash(p)
                    rel_path = str(p.relative_to(evidence_path)).replace("\\", "/")
                    file_hashes.append(f"{rel_path}:{fhash}")
                except Exception:
                    continue
    file_hashes.sort()
    combined = "\n".join(file_hashes).encode("utf-8")
    return hashlib.sha256(combined).hexdigest()


def strip_markdown_code_block(text: str) -> str:
    pattern_json = re.compile(r"```json\s*\n(.*?)\n```", re.DOTALL)
    match = pattern_json.search(text)
    if match:
        return match.group(1).strip()
    pattern_generic = re.compile(r"```\s*\n(.*?)\n```", re.DOTALL)
    match = pattern_generic.search(text)
    if match:
        return match.group(1).strip()
    return text.strip()


def _extract_first_json_object(text: str) -> str | None:
    """從文字中擷取第一個平衡的 {...} JSON物件（處理JSON前後有說明文字的情況）"""
    start = text.find("{")
    if start == -1:
        return None
    depth = 0
    in_str = False
    esc = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    return None


def safe_parse_json(raw_text: str) -> Any:
    cleaned = strip_markdown_code_block(raw_text)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass
    # 容錯：從混合文字中擷取第一個JSON物件再試一次
    extracted = _extract_first_json_object(cleaned)
    if extracted:
        try:
            return json.loads(extracted)
        except json.JSONDecodeError as e:
            return {
                "parse_error": True,
                "error_msg": str(e),
                "raw_input": raw_text,
                "cleaned_input": extracted
            }
    return {
        "parse_error": True,
        "error_msg": "找不到JSON物件",
        "raw_input": raw_text,
        "cleaned_input": cleaned
    }


def load_skill_spec(skill_root: str, rel_path: str) -> str:
    fp = Path(skill_root) / rel_path
    with open(fp, "r", encoding="utf-8") as f:
        return f.read()


def scan_project_files(evidence_dir: str) -> List[Dict[str, str]]:
    evidence_path = Path(evidence_dir)
    allowed_ext = {".py", ".js", ".ts", ".md", ".txt", ".yaml", ".yml", ".json", ".html", ".css"}
    skip_dirs = {".git", "node_modules", "__pycache__", ".vscode"}
    file_list = []
    for root, dirs, files in os.walk(evidence_path):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        for fn in files:
            p = Path(root) / fn
            if p.suffix.lower() in allowed_ext:
                try:
                    content = p.read_text(encoding="utf-8")
                    rel = str(p.relative_to(evidence_path))
                    file_list.append({"filepath": rel, "content": content})
                except Exception:
                    continue
    return file_list


def get_cache_filepath(cache_dir: str, skill_name: str) -> Path:
    cache_path = Path(cache_dir)
    cache_path.mkdir(parents=True, exist_ok=True)
    return cache_path / f"{skill_name}_result.json"


def get_evidence_hash_path(cache_dir: str) -> Path:
    cache_path = Path(cache_dir)
    cache_path.mkdir(parents=True, exist_ok=True)
    return cache_path / "_evidence_global_hash.json"


def save_evidence_hash(cache_dir: str, hash_val: str):
    fp = get_evidence_hash_path(cache_dir)
    with open(fp, "w", encoding="utf-8") as f:
        json.dump({"evidence_global_hash": hash_val}, f, ensure_ascii=False, indent=2)


def load_saved_evidence_hash(cache_dir: str) -> str | None:
    fp = get_evidence_hash_path(cache_dir)
    if fp.exists():
        with open(fp, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("evidence_global_hash")
    return None


def load_cached_audit_result(cache_dir: str, skill_name: str) -> Dict | None:
    fp = get_cache_filepath(cache_dir, skill_name)
    if fp.exists():
        with open(fp, "r", encoding="utf-8") as f:
            return json.load(f)
    return None


def save_audit_cache(cache_dir: str, skill_name: str, payload: Dict):
    fp = get_cache_filepath(cache_dir, skill_name)
    with open(fp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

def run_management_remediation(remediation_spec: str, consolidated_data: Dict, cfg: Dict, hash_is_valid: bool = False) -> str:
    print("\n==== 啟動 Management Remediation 產生系統改造技術指南 ====")
    cache_fp = Path(cfg["CACHE_DIR"]) / "_management_remediation_result.md"
    if cache_fp.exists() and hash_is_valid and not cfg.get("FORCE_RERUN", False):
        print("✅ 讀取 Management Remediation 快取")
        return cache_fp.read_text(encoding="utf-8")

    input_payload = {
        "consolidated_report": consolidated_data,
        "org_name": cfg["ORG_NAME"],
        "audit_scope": cfg["AUDIT_SCOPE"],
        "dry_run": cfg["DRY_RUN"]
    }
    user_msg = f"""
【Management Remediation 輸入】
{json.dumps(input_payload, ensure_ascii=False, indent=2)}
請依照 generate-management-remediation Skill 規範，產出專業的管理對策報告。
必須包含：
1. Executive Summary
2. Gap-to-Remediation Mapping Table (含 Technical Refactoring 欄位)
3. 詳細技術實作與文件補充計畫 (Technical Implementation & Document Supplement Plan)
4. 實施路徑圖 (Implementation Roadmap)

請直接輸出 Markdown 內容。
"""
    report_text = fcc_proxy_run(remediation_spec, user_msg, cfg)

    cache_fp.parent.mkdir(parents=True, exist_ok=True)
    cache_fp.write_text(report_text, encoding="utf-8")

    out_fp = Path(cfg["OUTPUT_ROOT"]) / "remediation_plan_management.md"
    out_fp.parent.mkdir(parents=True, exist_ok=True)
    out_fp.write_text(report_text, encoding="utf-8")

    print(f"✅ 系統改造技術指南已生成：{out_fp.resolve()}")
    return report_text




def _parse_sse_messages(text: str) -> str:
    """解析 Anthropic 風格 SSE 串流，累積所有 text_delta 內容"""
    parts = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("data:"):
            continue
        data_str = line[len("data:"):].strip()
        try:
            evt = json.loads(data_str)
        except json.JSONDecodeError:
            continue
        if evt.get("type") == "content_block_delta":
            delta = evt.get("delta", {})
            if delta.get("type") == "text_delta":
                parts.append(delta.get("text", ""))
    return "".join(parts)


def fcc_proxy_run(system_prompt: str, user_prompt: str, cfg: Dict) -> str:
    endpoint = str(cfg["MODEL_ENDPOINT"]).rstrip("/")
    # 容錯：使用者只填 host[:port] 時，自動補上 Anthropic 風格的 /v1/messages 路徑
    if not endpoint.endswith("/v1/messages"):
        endpoint = f"{endpoint}/v1/messages"
    payload = {
        "model": cfg["MODEL_NAME"],
        "system": system_prompt,
        "messages": [{"role": "user", "content": user_prompt}],
        "max_tokens": cfg["MAX_TOKENS"]
    }
    headers = {"Content-Type": "application/json", "anthropic-version": "2023-06-01"}
    if cfg.get("API_KEY"):
        headers["x-api-key"] = cfg["API_KEY"]

    # 組成備援model鏈：主model在前，備援model依序在後
    model_chain = [cfg["MODEL_NAME"]] + list(cfg.get("MODEL_FALLBACKS", []) or [])
    fails_before_switch = max(1, int(cfg.get("FAILS_BEFORE_SWITCH", 1)))
    model_idx = 0
    fail_count = 0

    last_err = None
    retry_wait = max(0, int(cfg.get("RETRY_WAIT_SECONDS", 0)))
    total_attempts = 1 + int(cfg.get("MAX_RETRIES", 0))
    for attempt in range(total_attempts):
        current_model = model_chain[model_idx]
        payload["model"] = current_model
        if attempt > 0 and retry_wait > 0:
            # 退避等待：第N次重試前等 retry_wait * N 秒，給上游冷啟動/排隊恢復的時間
            wait_sec = retry_wait * attempt
            print(f"⏳ 等待 {wait_sec} 秒後重試（退避延遲）...")
            time.sleep(wait_sec)
        start_ts = time.time()
        try:
            resp = requests.post(endpoint, json=payload, headers=headers, timeout=cfg["TIMEOUT"])
            resp.raise_for_status()
        except requests.exceptions.RequestException as e:
            status = getattr(getattr(e, "response", None), "status_code", None)
            body = getattr(getattr(e, "response", None), "text", "")[:500]
            last_err = RuntimeError(
                f"fcc-proxy 呼叫失敗：endpoint={endpoint}, model={current_model}, status={status}, error={e}\n回應內容: {body}\n"
                f"請確認 fcc-proxy 已啟動且 CONFIG 的 MODEL_ENDPOINT / API_KEY 設定正確"
            )
            fail_count += 1
            elapsed = time.time() - start_ts
            print(f"⚠️ 第 {attempt + 1} 次呼叫失敗（model={current_model}, status={status}, 耗時{elapsed:.0f}秒），準備重試...")
            if model_idx + 1 < len(model_chain) and fail_count >= fails_before_switch:
                model_idx += 1
                fail_count = 0
                print(f"🔁 自動切換至備援model: {model_chain[model_idx]}")
            continue
        # 回應可能是 JSON 或 SSE 串流
        content_type = resp.headers.get("Content-Type", "")
        raw = resp.text
        if "text/event-stream" in content_type or raw.lstrip().startswith("event:"):
            result_text = _parse_sse_messages(raw)
        else:
            try:
                data = resp.json()
                chunks = []
                for b in data.get("content", []):
                    if not isinstance(b, dict):
                        continue
                    # gemma/nemotron 等 thinking model 可能放在 text 或 thinking 欄位
                    for key in ("text", "thinking"):
                        val = b.get(key)
                        if isinstance(val, str) and val.strip():
                            chunks.append(val)
                result_text = "".join(chunks) or str(data)
            except (json.JSONDecodeError, AttributeError):
                result_text = _parse_sse_messages(raw)
        # 診斷：回應文字為空時印出原始內容前段，方便判斷是否被thinking吃光token
        if not result_text.strip():
            print(f"⚠️ 回應文字內容為空，原始回應前500字元: {raw[:500]}")
        # fcc-proxy 上游失敗時會把錯誤訊息包在 text 內容裡
        provider_fail_markers = ("Provider API request failed", "Invalid request sent to provider")
        if any(m in result_text for m in provider_fail_markers):
            last_err = RuntimeError(f"fcc-proxy 上游供應商請求失敗（可重試）：{result_text[:300]}")
            fail_count += 1
            elapsed = time.time() - start_ts
            print(f"⚠️ 第 {attempt + 1} 次呼叫上游失敗（model={current_model}, 耗時{elapsed:.0f}秒），準備重試...")
            if model_idx + 1 < len(model_chain) and fail_count >= fails_before_switch:
                model_idx += 1
                fail_count = 0
                print(f"🔁 自動切換至備援model: {model_chain[model_idx]}")
            continue
        print(f"✅ 呼叫成功（model={current_model}, 耗時{time.time() - start_ts:.0f}秒）")
        return result_text
    raise last_err or RuntimeError("fcc-proxy 呼叫失敗：未知錯誤")


def build_evidence_digest(evidence_files: List[Dict], cfg: Dict) -> Dict:
    """
    將證據檔截斷為符合模型上下文的摘要：
    - 每份檔案最多 EVIDENCE_MAX_CHARS_PER_FILE 字元
    - 整體不超過 EVIDENCE_PROMPT_CHAR_BUDGET 字元
    回傳 {"files": [...], "truncated_files": n, "omitted_files": n, "total_chars": n}
    """
    per_file_max = int(cfg.get("EVIDENCE_MAX_CHARS_PER_FILE", 3000))
    budget = int(cfg.get("EVIDENCE_PROMPT_CHAR_BUDGET", 240000))
    out_files = []
    truncated = omitted = 0
    used = 0
    for f in evidence_files:
        content = f.get("content", "")
        remaining = budget - used
        if remaining <= 200:  # 剩餘空間不足，後面全部略過
            omitted += 1
            continue
        limit = min(per_file_max, remaining - 100)  # 預留截斷標記的空間
        limit = max(limit, 0)
        if len(content) > limit:
            content = content[:limit] + f"\n...[檔案過長已截斷，原檔{len(f.get('content',''))}字元]"
            truncated += 1
        out_files.append({"filepath": f.get("filepath", ""), "content": content})
        used += len(content)
    return {"files": out_files, "truncated_files": truncated, "omitted_files": omitted, "total_chars": used}


def run_single_audit(skill_name: str, skill_spec: str, evidence_files: List[Dict], cfg: Dict, hash_is_valid: bool) -> Dict:
    cached = load_cached_audit_result(cfg["CACHE_DIR"], skill_name)
    if cached is not None and not cfg["FORCE_RERUN"] and hash_is_valid:
        print(f"\n==== 讀取快取稽核結果：{skill_name} ====")
        return cached

    print(f"\n==== 開始執行稽核：{skill_name} ====")
    input_data = {
        "evidence_path": cfg["EVIDENCE_PATH"],
        "org_name": cfg["ORG_NAME"],
        "audit_scope": cfg["AUDIT_SCOPE"],
        "dry_run": cfg["DRY_RUN"]
    }
    digest = build_evidence_digest(evidence_files, cfg)
    print(f"📊 證據摘要: {len(digest['files'])}份檔案(截斷{digest['truncated_files']}份,略過{digest['omitted_files']}份), 共{digest['total_chars']}字元(約{digest['total_chars']//3} tokens)")
    input_data["evidence_note"] = f"共{len(evidence_files)}份證據檔，因模型上下文限制僅收錄部分內容(截斷{digest['truncated_files']}份,略過{digest['omitted_files']}份)，請基於收錄內容稽核並在結論中註明涵蓋範圍限制。"
    input_data["files"] = digest["files"]
    user_msg = f"""
【稽核輸入參數】
{json.dumps(input_data, ensure_ascii=False, indent=2)}
請依照上方Skill規範，對專案證據產出稽核結果，**只輸出JSON，不要額外說明文字**，包含findings, risk_level, maturity_score。
"""
    result_text = fcc_proxy_run(skill_spec, user_msg, cfg)
    audit_result = safe_parse_json(result_text)
    if isinstance(audit_result, dict) and audit_result.get("parse_error"):
        print(f"⚠️ {skill_name} 回傳內容無法解析為JSON，不寫入快取\n  錯誤: {audit_result.get('error_msg')}\n  原始內容前300字元: {str(audit_result.get('cleaned_input') or audit_result.get('raw_input'))[:300]}")
        return {"skill": skill_name, "result": audit_result}
    output_payload = {"skill": skill_name, "result": audit_result}
    save_audit_cache(cfg["CACHE_DIR"], skill_name, output_payload)
    print(f"✅ {skill_name} 稽核完成，已寫入快取")
    return output_payload


def run_consolidator(consolidator_spec: str, audit_results: List[Dict], cfg: Dict, hash_is_valid: bool = False) -> Dict:
    print("\n==== 啟動 Consolidator 跨框架彙整 ====")
    # 快取：證據未變且已有彙整結果時直接讀取
    cache_fp = Path(cfg["CACHE_DIR"]) / "_consolidator_result.json"
    if cache_fp.exists() and hash_is_valid and not cfg["FORCE_RERUN"]:
        with open(cache_fp, "r", encoding="utf-8") as f:
            print("✅ 讀取Consolidator快取")
            return json.load(f)
    input_payload = {
        "audit_results": audit_results,
        "org_name": cfg["ORG_NAME"],
        "audit_scope": cfg["AUDIT_SCOPE"],
        "dry_run": cfg["DRY_RUN"]
    }
    user_msg = f"""
【Consolidator輸入】
{json.dumps(input_payload, ensure_ascii=False, indent=2)}
依據Consolidator規範，產生整套報告內容，**只輸出JSON，不要額外說明文字**，內含7份報告的文字內容：
exec_summary, full_report, gap_matrix, remediation_plan, maturity_scorecard, artifact_index, meta
"""
    consolidated_raw = fcc_proxy_run(consolidator_spec, user_msg, cfg)
    consolidated = safe_parse_json(consolidated_raw)
    if isinstance(consolidated, dict) and consolidated.get("parse_error"):
        print(f"⚠️ Consolidator 回傳無法解析為JSON，不寫入快取\n  錯誤: {consolidated.get('error_msg')}\n  原始前300字元: {str(consolidated.get('cleaned_input') or consolidated.get('raw_input'))[:300]}")
        return consolidated
    # 原始回應也一併留檔，方便事後提取/比對
    cache_fp.parent.mkdir(parents=True, exist_ok=True)
    with open(cache_fp, "w", encoding="utf-8") as f:
        json.dump(consolidated, f, ensure_ascii=False, indent=2)
    raw_fp = cache_fp.with_name("_consolidator_raw.txt")
    raw_fp.write_text(consolidated_raw, encoding="utf-8")
    print("✅ Consolidator 彙整完成，已寫入快取")
    return consolidated


def _ensure_str(val: Any, fallback: str) -> str:
    """report欄位可能是dict/list（model直接回傳結構），轉為可寫檔的文字"""
    if isinstance(val, str):
        return val
    if val is None:
        return fallback
    return json.dumps(val, ensure_ascii=False, indent=2)


def write_report_files(report_data: Dict, output_dir: str):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    file_map = {
        "00_Executive_Summary.md": _ensure_str(report_data.get("exec_summary"), "# 無主管摘要"),
        "01_Consolidated_Findings_Report.md": _ensure_str(report_data.get("full_report"), "# 無完整報告"),
        "02_CrossFramework_Gap_Matrix.csv": _ensure_str(report_data.get("gap_matrix"), ""),
        "03_Risk_Remediation_Plan.csv": _ensure_str(report_data.get("remediation_plan"), ""),
        "04_Maturity_Scorecard.md": _ensure_str(report_data.get("maturity_scorecard"), "# 無計分卡"),
        "05_Artifact_Index.md": _ensure_str(report_data.get("artifact_index"), "# 無索引"),
        "consolidator_meta.json": json.dumps(report_data.get("meta", {}), ensure_ascii=False, indent=2)
    }
    for fname, content in file_map.items():
        fp = out / fname
        fp.write_text(content, encoding="utf-8")
    print(f"\n📄 全部報告已輸出至：{out.resolve()}")


def main():
    cfg = CONFIG
    print("計算證據檔全域Hash...")
    current_hash = build_evidence_hash(cfg["EVIDENCE_PATH"])
    saved_hash = load_saved_evidence_hash(cfg["CACHE_DIR"])
    hash_is_valid = (saved_hash == current_hash)

    if cfg["FORCE_RERUN"]:
        print("⚠️ FORCE_RERUN=True，忽略Hash檢查，全部重新執行稽核")
        hash_is_valid = False
    elif not hash_is_valid:
        print(f"⚠️ 偵測到原始碼變更，舊Hash:{saved_hash},新Hash:{current_hash}，快取將自動失效")
        save_evidence_hash(cfg["CACHE_DIR"], current_hash)
    else:
        print(f"✅ 證據檔未變更，Hash一致: {current_hash[:16]}...，可使用快取")

    print("載入Skill定義...")
    skill_specs = {}
    for sk in AUDIT_SKILLS:
        skill_specs[sk["name"]] = load_skill_spec(cfg["SKILL_ROOT"], sk["spec_file"])
    consolidator_spec = load_skill_spec(cfg["SKILL_ROOT"], CONSOLIDATOR_SPEC)
    remediation_spec = load_skill_spec(cfg["SKILL_ROOT"], cfg["MANAGEMENT_REMEDIATION_SPEC"])

    print(f"掃描目標專案: {cfg['EVIDENCE_PATH']}")
    evidence = scan_project_files(cfg["EVIDENCE_PATH"])
    print(f"共掃描到 {len(evidence)} 份文字證據檔")

    all_audit_outputs = []
    for sk in AUDIT_SKILLS:
        res = run_single_audit(sk["name"], skill_specs[sk["name"]], evidence, cfg, hash_is_valid)
        all_audit_outputs.append(res)

    final_report = run_consolidator(consolidator_spec, all_audit_outputs, cfg, hash_is_valid)
    write_report_files(final_report, cfg["OUTPUT_ROOT"])
    # 完整彙整JSON也輸出一份，方便程式化提取
    Path(cfg["OUTPUT_ROOT"]).mkdir(parents=True, exist_ok=True)
    with open(Path(cfg["OUTPUT_ROOT"]) / "consolidated_full.json", "w", encoding="utf-8") as f:
        json.dump(final_report, f, ensure_ascii=False, indent=2)

    # --- 新增：生成最終的管理改造方案 (系統改造技術指南) ---
    run_management_remediation(remediation_spec, final_report, cfg, hash_is_valid)

    print("\n🎉 整套稽核工作流執行完畢！")


if __name__ == "__main__":
    main()
