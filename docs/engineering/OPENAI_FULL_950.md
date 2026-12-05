# OpenAI 低延遲模型在 28 段追蹤中的表現

本實驗補足 [#940](https://github.com/Polalalabear/amidst/pull/940) 只縮放 N5 延遲的限制。沿用 [#937](https://github.com/Polalalabear/amidst/pull/937) 單次、固定左右順序、低細節的 gpt-6.1-terra 請求，逐對使用實答與實測等待時間。追蹤器在離線重播中依到達時間採用證據。未測攝影機串流、擷取、排隊與 UI 的端到端時間。

## 設計

- 對齊 [#946 的固定版本](https://github.com/Polalalabear/amidst/blob/629533e14ea02f96d82ddfad4094d6a725020808/scripts/evaluation/tracker_calibrated_open_vlm.py)。以凍結 pairs.json 為準，E 有 1,403 對供追蹤使用，K 有 389 對供校準。沿用的 160 對逐一核對設定、成員指紋、圖像及來源影格 SHA。其他題重新詢問。合成裁切圖不含評分標籤。
- 比較直接採用類別、用 K 校準、校準後加入 DT 空間權重。兩個顯示門檻為預登 0.5 及探索 0.2。校準逐一留出整個劇本家族，以其餘家族的自監督 P1/N1 建表。棄答依固定規則映為 0.5，再套用校準表。無效回覆不提供證據。
- 六組決策完成後才讀 GT。沿用 E3 重建與 E6 原始標籤，驗證 B1 與逐段時間覆蓋。相比區間由 16 家族成對重抽樣。身分維持 UNCONFIRMED，實體通行性 UNKNOWN。這是既有合成場景的探索性比較。
- 模型回覆費用、這次新增帳本費用、單次部署成本各有不同分母。全題庫含校準和重播不一定會觸發的候選。雲端請求計時包含網路，Colab 計時需另列硬體。開源的零 API 費未計硬體成本。

## 重現

在包含本 PR 的獨立 clone 執行。需專案 Python 環境、完整 docs/contracts 和下述 LOCAL 輸入。用 gh 從兩份固定提交取得依賴，程式先核對檔案雜湊。即使來源 PR 後續更新也使用以下版本。

```sh
set -eu
export PYTHONPATH=src
E="${AMIDST_ARTIFACTS:-$HOME/amidst/local/evidence}"
D="$E/openai-full-950-deps"
mkdir -p "$D"
get_helper() {
  gh api -H 'Accept: application/vnd.github.raw+json' \
    "repos/Polalalabear/amidst/contents/scripts/evaluation/$1.py?ref=$2" > "$D/$1.py"
}
get_helper tracker_propb_lowlat_vlm 7df2325f2e326f680029a749d1f53da625205f6f
get_helper tracker_calibrated_open_vlm 629533e14ea02f96d82ddfad4094d6a725020808
run() { python scripts/evaluation/openai_full_950.py "$@" --deps "$D" --evidence "$E"; }
python -m pytest -q tests/evaluation/test_openai_full_950.py
# 已有完整 LOCAL 回覆時只需離線評分
run score
```

若缺回覆，先核對本次用途的授權與累計帳本，執行 `run dry`。這會建立輸出目錄、驗證可重用答案並寫入估算。僅在預算內執行 `run ask --limit 3` 檢查服務，再執行 `run ask` 補剩餘 ID。兩者均重新乾跑，透過 ApiGuard 逐筆記錄，禁止並行啟動第二份收集器。已有 ID 會跳過，包括失敗記錄。缺題或來源不符時評分停止。新呼叫的回答與延遲可能改變，逐位重現需要原始快取。

輸入根目錄為 LOCAL evidence。使用 tracker-n5-cloud-20261201/r1 的 pairs.json、tracker-propb-20261205 的試跑回答與原裁切來源、tracker-n6-20261130 的 Re-ID 分數、e8-pack-20261128 的 pack 和 mac_index.json、tracker-n3-reid-20261201 的凍結輸出、e3-gt-rebuilt-20261130、e6-formal-20261127 與 f4-658-20261122 的評分資料。來源 pin 沿用上述兩份程式。缺少 LOCAL 輸入時不能僅由 GitHub 重新評分。
