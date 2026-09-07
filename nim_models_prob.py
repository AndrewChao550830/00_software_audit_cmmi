import sys, time, json
sys.path.insert(0, r"c:\Shares\Coding\Assets\00_software_audit_cmmi")
import local_audit_runner as lar
import requests

cfg = dict(lar.CONFIG)
cfg["MAX_RETRIES"] = 0  # 測試期間關閉重試，統計真實失敗率
cfg["TIMEOUT"] = 180
ENDPOINT = cfg["MODEL_ENDPOINT"]
HEADERS = {"Content-Type": "application/json", "anthropic-version": "2023-06-01", "x-api-key": cfg["API_KEY"]}

CANDIDATES = [
    "deepseek-ai/deepseek-v4-flash-0731",
    "deepseek-ai/deepseek-v4-pro-0813",
    "nvidia/nemotron-3-super-120b-a12b",
    "nvidia/nemotron-3-ultra-550b-a55b",
    "nvidia/nemotron-nano-3-30b-a3b",
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "nvidia/llama-3.1-nemotron-ultra-253b-v1",
    "moonshotai/kimi-k2.6",
    "moonshotai/kimi-k3",
    "minimaxai/minimax-m3",
    "mistralai/mistral-large-2-instruct",
    "openai/gpt-oss-20b",
]

# 01-ai/yi-large
# adept/fuyu-8b
# ai21labs/jamba-1.5-large-instruct
# aisingapore/sea-lion-7b-instruct
# bigcode/starcoder2-15b
# databricks/dbrx-instruct
# deepseek-ai/deepseek-coder-6.7b-instruct
# deepseek-ai/deepseek-v4-flash-0731
# deepseek-ai/deepseek-v4-pro-0813
# google/codegemma-1.1-7b
# google/codegemma-7b
# google/deplot
# google/diffusiongemma-26b-a4b-it
# google/gemma-2b
# google/gemma-3-12b-it
# google/gemma-3-4b-it
# google/gemma-4-31b-it
# google/recurrentgemma-2b
# ibm/granite-3.0-3b-a800m-instruct
# ibm/granite-3.0-8b-instruct
# ibm/granite-34b-code-instruct
# ibm/granite-8b-code-instruct
# meta/codellama-70b
# meta/llama-3.2-11b-vision-instruct
# meta/llama-3.2-90b-vision-instruct
# meta/llama-guard-4-12b
# meta/llama2-70b
# meta/muse-glimmer-30b
# microsoft/kosmos-2
# microsoft/phi-3-vision-128k-instruct
# microsoft/phi-3.5-moe-instruct
# minimaxai/minimax-m3
# mistralai/codestral-22b-instruct-v0.1
# mistralai/mistral-7b-instruct-v0.3
# mistralai/mistral-large
# mistralai/mistral-large-2-instruct
# mistralai/mistral-nemotron
# mistralai/mixtral-8x22b-v0.1
# moonshotai/kimi-k2.6
# moonshotai/kimi-k3
# nv-mistralai/mistral-nemo-12b-instruct
# nvidia/ai-synthetic-video-detector
# nvidia/cosmos-reason2-8b
# nvidia/embed-qa-4
# nvidia/ising-calibration-1.5-31b
# nvidia/llama-3.1-nemoguard-8b-content-safety
# nvidia/llama-3.1-nemoguard-8b-topic-control
# nvidia/llama-3.1-nemotron-51b-instruct
# nvidia/llama-3.1-nemotron-70b-instruct
# nvidia/llama-3.1-nemotron-safety-guard-8b-v3
# nvidia/llama-3.1-nemotron-ultra-253b-v1
# nvidia/llama-3.2-nemoretriever-1b-vlm-embed-v1
# nvidia/llama-3.2-nv-embedqa-1b-v1
# nvidia/llama-nemotron-embed-vl-1b-v2
# nvidia/llama3-chatqa-1.5-70b
# nvidia/mistral-nemo-minitron-8b-8k-instruct
# nvidia/nemotron-3-embed-1b
# nvidia/nemotron-3-nano-omni-30b-a3b-reasoning
# nvidia/nemotron-3-super-120b-a12b
# nvidia/nemotron-3-ultra-550b-a55b
# nvidia/nemotron-3.5-content-safety
# nvidia/nemotron-3.5-lightning-30b-a3b
# nvidia/nemotron-4-340b-instruct
# nvidia/nemotron-4-340b-reward
# nvidia/nemotron-nano-3-30b-a3b
# nvidia/nemotron-parse
# nvidia/neva-22b
# nvidia/nv-embedqa-mistral-7b-v2
# nvidia/nvclip
# nvidia/riva-translate-4b-instruct
# nvidia/riva-translate-4b-instruct-v1.1
# nvidia/riva-translate-4b-instruct-v2
# nvidia/vila
# openai/gpt-oss-20b
# poolside/laguna-xs-2.1
# snowflake/arctic-embed-l
# writer/palmyra-creative-122b
# writer/palmyra-fin-70b-32k
# writer/palmyra-med-70b
# writer/palmyra-med-70b-32k
# zyphra/zamba2-7b-instruct
# 本次修改重點：

# ## 1. 等待時間加長
# - **`TIMEOUT: 300 → 900` 秒**：NIM 免費上游冷啟動/排隊時回應很慢，300 秒常被誤判失敗。你說手動測可以通，很可能就是超過 300 秒被掐斷。

# ## 2. 重試退避延遲（新增 `RETRY_WAIT_SECONDS: 20`）
# 之前重試之間**零等待**，上游還沒恢復就連打，9 次一下子燒光全失敗。現在每次重試前會遞增等待：
# - 第 1 次重試前等 20 秒 → 第 2 次等 40 秒 → 第 3 次等 60 秒...（20 × 第N次）
# - 配合 `MAX_RETRIES=8`，整體可容忍上游好幾分鐘的不可用

# ## 3. 耗時顯示（方便診斷）
# 成功與失敗訊息都會顯示該次呼叫實際耗時：
# ```
# ✅ 呼叫成功（model=..., 耗時312秒）
# ⚠️ 第 2 次呼叫上游失敗（model=..., 耗時298秒）...
# ```
# 這樣你一眼就能看出失敗原因是「等待不夠（接近 TIMEOUT 的秒數）」還是「上游秒拒（耗時很短）」。

# ## 建議觀察
# 下次跑的時候注意失敗訊息裡的「耗時」：
# - 若失敗時耗時都**接近 900 秒** → TIMEOUT 還要再調大
# - 若耗時**只有幾秒就失敗** → 那是上游真的在拒絕（例如 NIM 對該 model 限流/維護），這時備援跳接 + 退避等待就派上用場

# 若想拉長退避節奏，把 `RETRY_WAIT_SECONDS` 調大即可（例如 30）。

PROMPT = '請分析以下迷你證據並只輸出JSON（不要其他文字）：{"findings": [...至少2條], "risk_level": "low|medium|high", "maturity_score": 1-5}\n證據：專案有README.md與requirements.txt，無測試程式碼，無CI設定。'

def call(model):
    payload = {"model": model, "system": "你是稽核助手，只輸出JSON。", "max_tokens": 2048,
               "messages": [{"role": "user", "content": PROMPT}]}
    t0 = time.time()
    r = requests.post(ENDPOINT, json=payload, headers=HEADERS, timeout=cfg["TIMEOUT"])
    r.raise_for_status()
    raw = r.text
    if raw.lstrip().startswith("event:"):
        text = lar._parse_sse_messages(raw)
    else:
        text = "".join(b.get("text", "") for b in r.json().get("content", []) if isinstance(b, dict))
    return text, time.time() - t0

results = {}
N = 4
for m in CANDIDATES:
    ok, fail, lat, samples = 0, 0, [], []
    for i in range(N):
        try:
            text, dt = call("nvidia_nim/" + m)
            ok += 1
            lat.append(dt)
            if len(samples) < 1:
                samples.append(text[:80])
        except Exception as e:
            fail += 1
            if len(samples) < 1:
                samples.append("FAIL:" + str(e)[:80])
    avg = sum(lat) / len(lat) if lat else 0
    results[m] = (ok, fail, avg, samples)
    print(f"{m}: {ok}/{N} 成功, 平均 {avg:.1f}s, 樣本: {samples}")
