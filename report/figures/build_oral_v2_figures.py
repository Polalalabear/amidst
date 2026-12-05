#!/usr/bin/env python3
"""Generate clean 16:9 vector SVG diagrams for the revised oral presentation (#907).

Outputs (into report/figures/, zero trailing whitespace):
  - fig_dt_architecture_v2.svg : Digital Twin + System Architecture + Agent Role Evolution + GT Isolation
  - fig_delay_propagation.svg  : Study 2 Latency Timeline (98/186 expired) & State Overwrite Error Propagation
  - fig_world_tracker_mech.svg : Study 3 World-Coordinate Belief Tracker Mechanism + Bayes Update Formula
"""
from __future__ import annotations

from pathlib import Path

OUT = Path(__file__).resolve().parent

FONT = "'PingFang TC','Noto Sans TC','Heiti TC',sans-serif"
MONO = "'SF Mono','Menlo',monospace"


def _write(name: str, svg: str) -> None:
    cleaned = "\n".join(line.rstrip() for line in svg.strip().splitlines()) + "\n"
    (OUT / name).write_text(cleaned, encoding="utf-8", newline="\n")
    print(f"wrote {name} ({len(cleaned)} bytes)")


def build_dt_architecture() -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 760" width="1600" height="760">
  <defs>
    <marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#475569"/>
    </marker>
    <marker id="arr-blue" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#1d4ed8"/>
    </marker>
    <marker id="arr-orange" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#c2410c"/>
    </marker>
  </defs>
  <rect width="1600" height="760" rx="16" fill="#ffffff"/>

  <!-- Top: Digital Twin Foundation -->
  <rect x="30" y="22" width="1540" height="118" rx="14" fill="#eff6ff" stroke="#2563eb" stroke-width="2.5"/>
  <text x="56" y="56" font-family="{FONT}" font-size="22" font-weight="700" fill="#1e3a8a">數位孿生基礎層（合成 3D 場域：8 台固定鏡頭、5 fps、可重複重播）</text>
  <rect x="56" y="72" width="340" height="52" rx="8" fill="#ffffff" stroke="#93c5fd" stroke-width="1.5"/>
  <text x="226" y="96" text-anchor="middle" font-family="{FONT}" font-size="16" font-weight="700" fill="#1e40af">攝影機內外參標定</text>
  <text x="226" y="116" text-anchor="middle" font-family="{FONT}" font-size="13" fill="#475569">2D 偵測框腳點投影至共同世界座標</text>

  <rect x="420" y="72" width="340" height="52" rx="8" fill="#ffffff" stroke="#93c5fd" stroke-width="1.5"/>
  <text x="590" y="96" text-anchor="middle" font-family="{FONT}" font-size="16" font-weight="700" fill="#1e40af">場景幾何與兩層鏡頭圖</text>
  <text x="590" y="116" text-anchor="middle" font-family="{FONT}" font-size="13" fill="#475569">鏡頭位置、視角覆蓋、區域連通先驗</text>

  <rect x="784" y="72" width="360" height="52" rx="8" fill="#ffffff" stroke="#93c5fd" stroke-width="1.5"/>
  <text x="964" y="96" text-anchor="middle" font-family="{FONT}" font-size="16" font-weight="700" fill="#1e40af">受控困難劇本與凍結偵測</text>
  <text x="964" y="116" text-anchor="middle" font-family="{FONT}" font-size="13" fill="#475569">28 段（16 家族）逐影格同條件比較</text>

  <rect x="1168" y="72" width="376" height="52" rx="8" fill="#fef2f2" stroke="#dc2626" stroke-width="2" stroke-dasharray="6 4"/>
  <text x="1356" y="96" text-anchor="middle" font-family="{FONT}" font-size="16" font-weight="700" fill="#991b1b">Ground Truth Isolation</text>
  <text x="1356" y="116" text-anchor="middle" font-family="{FONT}" font-size="13" fill="#991b1b">GT 僅供評分端，推論與排序嚴格禁止讀取</text>

  <!-- Middle Left: Production Pipeline -->
  <rect x="30" y="168" width="960" height="392" rx="14" fill="#f8fafc" stroke="#0f766e" stroke-width="2.5"/>
  <rect x="50" y="184" width="290" height="32" rx="6" fill="#0f766e"/>
  <text x="195" y="206" text-anchor="middle" font-family="{FONT}" font-size="16" font-weight="700" fill="#ffffff">正式系統已整合（8785 工作台）</text>

  <!-- Step boxes inside Production -->
  <rect x="54" y="236" width="190" height="104" rx="10" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.8"/>
  <text x="149" y="266" text-anchor="middle" font-family="{FONT}" font-size="17" font-weight="700" fill="#0f172a">感知與索引</text>
  <text x="149" y="292" text-anchor="middle" font-family="{FONT}" font-size="14" fill="#334155">RT-DETR R18 偵測</text>
  <text x="149" y="314" text-anchor="middle" font-family="{FONT}" font-size="14" fill="#334155">上半身 HSV 顏色</text>
  <text x="149" y="332" text-anchor="middle" font-family="{FONT}" font-size="12" fill="#64748b">綁定來源／時鐘／雜湊</text>

  <line x1="244" y1="288" x2="288" y2="288" stroke="#475569" stroke-width="2.2" marker-end="url(#arr)"/>

  <rect x="292" y="236" width="210" height="104" rx="10" fill="#ffffff" stroke="#0f766e" stroke-width="2"/>
  <text x="397" y="266" text-anchor="middle" font-family="{FONT}" font-size="17" font-weight="700" fill="#0f766e">規則基準 B1（預設）</text>
  <text x="397" y="292" text-anchor="middle" font-family="{FONT}" font-size="14" fill="#334155">4 m 地面連續性</text>
  <text x="397" y="314" text-anchor="middle" font-family="{FONT}" font-size="14" fill="#334155">0.4 s 切最高框換鏡</text>
  <text x="397" y="332" text-anchor="middle" font-family="{FONT}" font-size="12" fill="#0f766e">確定性退路（Fallback）</text>

  <line x1="502" y1="288" x2="546" y2="288" stroke="#475569" stroke-width="2.2" marker-end="url(#arr)"/>

  <rect x="550" y="236" width="200" height="104" rx="10" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.8"/>
  <text x="650" y="266" text-anchor="middle" font-family="{FONT}" font-size="17" font-weight="700" fill="#0f172a">Q1–Q3 查找解析</text>
  <text x="650" y="292" text-anchor="middle" font-family="{FONT}" font-size="14" fill="#334155">預設固定句型（$0）</text>
  <text x="650" y="314" text-anchor="middle" font-family="{FONT}" font-size="14" fill="#334155">可選 LLM 解析＋驗證</text>
  <text x="650" y="332" text-anchor="middle" font-family="{FONT}" font-size="12" fill="#64748b">結果牆點選建立種子</text>

  <line x1="750" y1="288" x2="784" y2="288" stroke="#475569" stroke-width="2.2" marker-end="url(#arr)"/>

  <rect x="788" y="236" width="180" height="104" rx="10" fill="#ecfdf5" stroke="#059669" stroke-width="2"/>
  <text x="878" y="266" text-anchor="middle" font-family="{FONT}" font-size="17" font-weight="700" fill="#065f46">工作台與證據鏈</text>
  <text x="878" y="292" text-anchor="middle" font-family="{FONT}" font-size="14" fill="#065f46">8 鏡同步＋俯視圖</text>
  <text x="878" y="314" text-anchor="middle" font-family="{FONT}" font-size="14" fill="#065f46">逐筆影格回看</text>
  <text x="878" y="332" text-anchor="middle" font-family="{FONT}" font-size="12" fill="#047857">身分一律 UNCONFIRMED</text>

  <!-- Agent Role Evolution Bar inside Production/Research bridge -->
  <rect x="54" y="376" width="914" height="162" rx="12" fill="#fff7ed" stroke="#ea580c" stroke-width="2"/>
  <text x="78" y="408" font-family="{FONT}" font-size="18" font-weight="700" fill="#9a3412">AI Agent 角色演進（全部付費呼叫經 ApiGuard 預算控管，失敗自動退回規則）</text>

  <rect x="78" y="424" width="265" height="96" rx="8" fill="#ffffff" stroke="#fdba74" stroke-width="1.5"/>
  <text x="210" y="450" text-anchor="middle" font-family="{FONT}" font-size="15" font-weight="700" fill="#c2410c">研究一（Q4 單格感知）</text>
  <text x="210" y="474" text-anchor="middle" font-family="{FONT}" font-size="13" fill="#334155">看圖補齊偵測漏框／遮擋</text>
  <text x="210" y="496" text-anchor="middle" font-family="{FONT}" font-size="14" font-weight="700" fill="#15803d">F1：0.52 → 0.96（離線有效）</text>

  <line x1="343" y1="472" x2="380" y2="472" stroke="#c2410c" stroke-width="2.2" marker-end="url(#arr-orange)"/>

  <rect x="384" y="424" width="265" height="96" rx="8" fill="#ffffff" stroke="#fdba74" stroke-width="1.5"/>
  <text x="516" y="450" text-anchor="middle" font-family="{FONT}" font-size="15" font-weight="700" fill="#c2410c">研究二（Q5 直接決策）</text>
  <text x="516" y="474" text-anchor="middle" font-family="{FONT}" font-size="13" fill="#334155">直接覆寫追蹤器狀態與換鏡</text>
  <text x="516" y="496" text-anchor="middle" font-family="{FONT}" font-size="14" font-weight="700" fill="#b91c1c">延遲過期＋錯誤傳播（未贏規則）</text>

  <line x1="649" y1="472" x2="686" y2="472" stroke="#c2410c" stroke-width="2.2" marker-end="url(#arr-orange)"/>

  <rect x="690" y="424" width="256" height="96" rx="8" fill="#ffffff" stroke="#ea580c" stroke-width="2"/>
  <text x="818" y="450" text-anchor="middle" font-family="{FONT}" font-size="15" font-weight="700" fill="#9a3412">研究三（非同步觀測證據）</text>
  <text x="818" y="474" text-anchor="middle" font-family="{FONT}" font-size="13" fill="#334155">不改狀態，只輸出校準似然比</text>
  <text x="818" y="496" text-anchor="middle" font-family="{FONT}" font-size="14" font-weight="700" fill="#1d4ed8">與本機 Re-ID 互補降錯 −56.8 s</text>

  <!-- Middle Right: Research Prototype (N-series) -->
  <rect x="1016" y="168" width="554" height="392" rx="14" fill="#eef2ff" stroke="#4338ca" stroke-width="2.5" stroke-dasharray="8 5"/>
  <rect x="1038" y="184" width="330" height="32" rx="6" fill="#4338ca"/>
  <text x="1203" y="206" text-anchor="middle" font-family="{FONT}" font-size="16" font-weight="700" fill="#ffffff">研究評估原型（離線評估程式，尚未入工作台）</text>

  <rect x="1040" y="236" width="506" height="92" rx="10" fill="#ffffff" stroke="#a5b4fc" stroke-width="1.8"/>
  <text x="1062" y="266" font-family="{FONT}" font-size="17" font-weight="700" fill="#312e81">1. 世界座標信念追蹤器（N1 骨架）</text>
  <text x="1062" y="292" font-family="{FONT}" font-size="14" fill="#334155">跨鏡頭統一至世界地面座標、多人互斥指派、明確「不在任何畫面」狀態</text>
  <text x="1062" y="314" font-family="{FONT}" font-size="13" fill="#4f46e5">不確定時拒絕誤鎖，單靠結構約束即大幅壓低盲區誤鎖</text>

  <rect x="1040" y="344" width="506" height="92" rx="10" fill="#ffffff" stroke="#a5b4fc" stroke-width="1.8"/>
  <text x="1062" y="374" font-family="{FONT}" font-size="17" font-weight="700" fill="#312e81">2. 本機 Re-ID 暫時證據（N6 / OSNet-AIN）</text>
  <text x="1062" y="400" font-family="{FONT}" font-size="14" fill="#334155">等待雲端期間即時提供外觀似然比（Mac M3 實測 91–239 ms）</text>
  <text x="1062" y="422" font-family="{FONT}" font-size="13" fill="#4f46e5">拉升覆蓋與跟對率（+24.1 pp），雲端到達後自動取代不疊加</text>

  <rect x="1040" y="452" width="506" height="86" rx="10" fill="#ffffff" stroke="#4338ca" stroke-width="2"/>
  <text x="1062" y="482" font-family="{FONT}" font-size="17" font-weight="700" fill="#312e81">3. 雲端 VLM 非同步似然比＋晚到回溯（N3-L）</text>
  <text x="1062" y="508" font-family="{FONT}" font-size="14" fill="#334155">兩兩比對校準似然比回溯更新信念（不改寫已輸出之即時紀錄）</text>
  <text x="1062" y="528" font-family="{FONT}" font-size="13" fill="#1d4ed8">同覆蓋率下顯示正確率 82.2% vs B1 76.8%，盲區誤鎖大幅下降</text>

  <!-- Arrow from Agent Evolution to Research Prototype -->
  <line x1="946" y1="494" x2="1036" y2="494" stroke="#1d4ed8" stroke-width="2.8" marker-end="url(#arr-blue)"/>

  <!-- Bottom: Isolated Evaluation Layer -->
  <line x1="30" y1="590" x2="1570" y2="590" stroke="#dc2626" stroke-width="2.5" stroke-dasharray="10 6"/>
  <rect x="30" y="610" width="1540" height="126" rx="14" fill="#fef2f2" stroke="#dc2626" stroke-width="2"/>
  <text x="56" y="644" font-family="{FONT}" font-size="20" font-weight="700" fill="#991b1b">隔離評分端（Ground Truth 僅在此層讀取；架構守門 CI 強制檢查）</text>
  <text x="56" y="676" font-family="{FONT}" font-size="16" fill="#7f1d1d">• 統一評分器（e3_scoring.py）：逐 0.2 s tick 計算跟對率、錯人秒、同色混淆秒、盲區誤鎖秒、失聯秒</text>
  <text x="56" y="706" font-family="{FONT}" font-size="16" fill="#7f1d1d">• 統計與可追溯：16 家族 Cluster Bootstrap 95% 信賴區間、預先登記假設與判準（C1–C5）、輸入與結果雜湊鎖定</text>
</svg>"""


def build_delay_propagation() -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 680" width="1600" height="680">
  <defs>
    <marker id="a1" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#334155"/>
    </marker>
    <marker id="a-red" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#dc2626"/>
    </marker>
  </defs>
  <rect width="1600" height="680" rx="16" fill="#ffffff"/>

  <!-- Panel 1: Latency Timeline -->
  <rect x="32" y="24" width="1536" height="304" rx="14" fill="#fff7ed" stroke="#ea580c" stroke-width="2"/>
  <text x="60" y="62" font-family="{FONT}" font-size="23" font-weight="700" fill="#9a3412">瓶頸一：雲端回應延遲時間軸（E5 模擬即時：98 / 186 筆答案過期，跟對率 65.1% → 24.8%）</text>

  <!-- Timeline axis -->
  <line x1="90" y1="162" x2="1490" y2="162" stroke="#334155" stroke-width="3" marker-end="url(#a1)"/>
  <text x="1505" y="168" font-family="{FONT}" font-size="16" font-weight="700" fill="#334155">時間 t</text>

  <!-- Ticks -->
  <circle cx="160" cy="162" r="8" fill="#1d4ed8"/>
  <text x="160" y="138" text-anchor="middle" font-family="{FONT}" font-size="16" font-weight="700" fill="#1d4ed8">t = 0.0 s</text>
  <rect x="75" y="182" width="190" height="72" rx="8" fill="#dbeafe" stroke="#2563eb" stroke-width="1.5"/>
  <text x="170" y="210" text-anchor="middle" font-family="{FONT}" font-size="15" font-weight="700" fill="#1e3a8a">擷取畫面並發問</text>
  <text x="170" y="234" text-anchor="middle" font-family="{FONT}" font-size="13" fill="#1e40af">目標在「走廊」鏡頭</text>

  <circle cx="520" cy="162" r="8" fill="#d97706"/>
  <text x="520" y="138" text-anchor="middle" font-family="{FONT}" font-size="16" font-weight="700" fill="#b45309">t ≈ 1.6 s</text>
  <rect x="410" y="182" width="220" height="72" rx="8" fill="#fef3c7" stroke="#d97706" stroke-width="1.5"/>
  <text x="520" y="210" text-anchor="middle" font-family="{FONT}" font-size="15" font-weight="700" fill="#92400e">目標離開走廊進盲區</text>
  <text x="520" y="234" text-anchor="middle" font-family="{FONT}" font-size="13" fill="#92400e">雲端 VLM 仍在推論中</text>

  <circle cx="900" cy="162" r="8" fill="#059669"/>
  <text x="900" y="138" text-anchor="middle" font-family="{FONT}" font-size="16" font-weight="700" fill="#065f46">t ≈ 3.2 s</text>
  <rect x="785" y="182" width="230" height="72" rx="8" fill="#d1fae5" stroke="#059669" stroke-width="1.5"/>
  <text x="900" y="210" text-anchor="middle" font-family="{FONT}" font-size="15" font-weight="700" fill="#065f46">目標已走進 101 教室</text>
  <text x="900" y="234" text-anchor="middle" font-family="{FONT}" font-size="13" fill="#065f46">系統持續失聯等待回答</text>

  <circle cx="1320" cy="162" r="9" fill="#dc2626"/>
  <text x="1320" y="138" text-anchor="middle" font-family="{FONT}" font-size="16" font-weight="700" fill="#991b1b">t ≈ 4.8 s（p50）</text>
  <rect x="1185" y="182" width="270" height="72" rx="8" fill="#fee2e2" stroke="#dc2626" stroke-width="2"/>
  <text x="1320" y="210" text-anchor="middle" font-family="{FONT}" font-size="15" font-weight="700" fill="#991b1b">答案終於抵達：已過期！</text>
  <text x="1320" y="234" text-anchor="middle" font-family="{FONT}" font-size="13" fill="#991b1b">指回舊鏡頭／舊框 → 作廢（失聯 510.6 s）</text>

  <!-- Latency bracket -->
  <path d="M 160 102 L 160 90 L 1320 90 L 1320 102" fill="none" stroke="#dc2626" stroke-width="2"/>
  <rect x="570" y="74" width="340" height="30" rx="6" fill="#dc2626"/>
  <text x="740" y="95" text-anchor="middle" font-family="{FONT}" font-size="15" font-weight="700" fill="#ffffff">雲端 API 延遲：p50 ≈ 4.8 s，p95 ≈ 10.5 s</text>

  <text x="60" y="302" font-family="{FONT}" font-size="16" font-weight="600" fill="#7c2d12">實證補充：即使事後把延遲歸零近似重算，E5 AO-L 跟對率也僅 57.4%（仍低於 B1 75.9%）→ 延遲不是唯一原因。</text>

  <!-- Panel 2: Direct Overwrite & Error Propagation -->
  <rect x="32" y="352" width="1536" height="304" rx="14" fill="#fef2f2" stroke="#dc2626" stroke-width="2"/>
  <text x="60" y="390" font-family="{FONT}" font-size="23" font-weight="700" fill="#991b1b">瓶頸二與三：單次決策直接覆寫追蹤狀態 → 錯誤換鏡與數秒錯誤傳播</text>

  <rect x="64" y="422" width="290" height="128" rx="10" fill="#ffffff" stroke="#fca5a5" stroke-width="2"/>
  <text x="209" y="454" text-anchor="middle" font-family="{FONT}" font-size="17" font-weight="700" fill="#0f172a">1. 交錯或盲區發問</text>
  <text x="209" y="484" text-anchor="middle" font-family="{FONT}" font-size="14" fill="#334155">目標短暫被擋或不在畫面</text>
  <text x="209" y="508" text-anchor="middle" font-family="{FONT}" font-size="14" fill="#334155">同色路人 A／B 在別台鏡頭</text>
  <text x="209" y="532" text-anchor="middle" font-family="{FONT}" font-size="13" fill="#991b1b">模型極少回 NOT_VISIBLE（僅 3.7%–4.0%）</text>

  <line x1="354" y1="486" x2="416" y2="486" stroke="#dc2626" stroke-width="3" marker-end="url(#a-red)"/>

  <rect x="422" y="422" width="330" height="128" rx="10" fill="#fee2e2" stroke="#dc2626" stroke-width="2"/>
  <text x="587" y="454" text-anchor="middle" font-family="{FONT}" font-size="17" font-weight="700" fill="#991b1b">2. 單次誤判直接覆寫狀態</text>
  <text x="587" y="484" text-anchor="middle" font-family="{FONT}" font-size="14" fill="#7f1d1d">Agent 選了錯誤鏡頭的同色路人</text>
  <text x="587" y="508" text-anchor="middle" font-family="{FONT}" font-size="14" fill="#7f1d1d">追蹤器立刻重置「作用中鏡頭＋座標」</text>
  <text x="587" y="532" text-anchor="middle" font-family="{FONT}" font-size="13" font-weight="700" fill="#991b1b">E3 34% 採納 SELECT 選在目標不可見鏡頭</text>

  <line x1="752" y1="486" x2="814" y2="486" stroke="#dc2626" stroke-width="3" marker-end="url(#a-red)"/>

  <rect x="820" y="422" width="340" height="128" rx="10" fill="#ffffff" stroke="#dc2626" stroke-width="2"/>
  <text x="990" y="454" text-anchor="middle" font-family="{FONT}" font-size="17" font-weight="700" fill="#991b1b">3. 錯誤連續傳播數秒～十餘秒</text>
  <text x="990" y="484" text-anchor="middle" font-family="{FONT}" font-size="14" fill="#334155">後續 4 m 連續性一路緊跟錯的人</text>
  <text x="990" y="508" text-anchor="middle" font-family="{FONT}" font-size="14" fill="#334155">例如 E8 E3-C2 單次錯選釀 11.6 s 錯鏡</text>
  <text x="990" y="532" text-anchor="middle" font-family="{FONT}" font-size="13" font-weight="700" fill="#991b1b">Laya B 補資訊後仍多 +228 s 錯鏡</text>

  <line x1="1160" y1="486" x2="1222" y2="486" stroke="#334155" stroke-width="3" marker-end="url(#a1)"/>

  <rect x="1228" y="422" width="310" height="128" rx="10" fill="#eef2ff" stroke="#4338ca" stroke-width="2.2"/>
  <text x="1383" y="454" text-anchor="middle" font-family="{FONT}" font-size="17" font-weight="700" fill="#312e81">架構啟示 → 研究三</text>
  <text x="1383" y="484" text-anchor="middle" font-family="{FONT}" font-size="14" fill="#1e1b4b">不能讓單次模型回答</text>
  <text x="1383" y="508" text-anchor="middle" font-family="{FONT}" font-size="14" fill="#1e1b4b">直接覆寫追蹤器狀態！</text>
  <text x="1383" y="532" text-anchor="middle" font-family="{FONT}" font-size="13" font-weight="700" fill="#4338ca">應改為「信念維護＋證據融合」</text>

  <text x="60" y="618" font-family="{FONT}" font-size="16" font-weight="600" fill="#7f1d1d">核心結論：單格感知強（研究一 F1 0.96）無法直接轉化為連續追蹤強；責任分配與狀態維護架構才是成敗關鍵。</text>
</svg>"""


def build_world_tracker_mech() -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 720" width="1600" height="720">
  <defs>
    <marker id="m-slate" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#334155"/>
    </marker>
    <marker id="m-indigo" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#4338ca"/>
    </marker>
    <marker id="m-teal" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#0f766e"/>
    </marker>
  </defs>
  <rect width="1600" height="720" rx="16" fill="#ffffff"/>

  <!-- Left: Multi-camera Input -->
  <rect x="30" y="34" width="290" height="396" rx="14" fill="#f8fafc" stroke="#64748b" stroke-width="2"/>
  <text x="175" y="72" text-anchor="middle" font-family="{FONT}" font-size="20" font-weight="700" fill="#0f172a">1. 多鏡頭觀測投影</text>
  <rect x="52" y="96" width="246" height="86" rx="8" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.5"/>
  <text x="175" y="126" text-anchor="middle" font-family="{FONT}" font-size="16" font-weight="700" fill="#1e40af">8 台鏡頭 RT-DETR 框</text>
  <text x="175" y="152" text-anchor="middle" font-family="{FONT}" font-size="14" fill="#475569">經攝影機標定反投影</text>
  <text x="175" y="172" text-anchor="middle" font-family="{FONT}" font-size="13" fill="#64748b">→ 統一至世界地面座標 (x, y)</text>

  <rect x="52" y="202" width="246" height="96" rx="8" fill="#ecfdf5" stroke="#0f766e" stroke-width="1.8"/>
  <text x="175" y="232" text-anchor="middle" font-family="{FONT}" font-size="16" font-weight="700" fill="#0f766e">本機 Re-ID 暫時證據</text>
  <text x="175" y="256" text-anchor="middle" font-family="{FONT}" font-size="14" fill="#065f46">OSNet-AIN 餘弦相似度</text>
  <text x="175" y="280" text-anchor="middle" font-family="{FONT}" font-size="13" fill="#047857">Mac M3：91–239 ms 即時送達</text>

  <rect x="52" y="318" width="246" height="92" rx="8" fill="#fff7ed" stroke="#ea580c" stroke-width="1.8"/>
  <text x="175" y="348" text-anchor="middle" font-family="{FONT}" font-size="16" font-weight="700" fill="#9a3412">雲端 VLM 兩兩比對</text>
  <text x="175" y="372" text-anchor="middle" font-family="{FONT}" font-size="14" fill="#7c2d12">gpt-6.1-terra 校準似然比</text>
  <text x="175" y="394" text-anchor="middle" font-family="{FONT}" font-size="13" fill="#c2410c">非同步晚到（p50 8.1 s）取代本機</text>

  <!-- Arrows to center -->
  <line x1="320" y1="140" x2="386" y2="140" stroke="#334155" stroke-width="2.5" marker-end="url(#m-slate)"/>
  <line x1="320" y1="250" x2="386" y2="250" stroke="#0f766e" stroke-width="2.5" marker-end="url(#m-teal)"/>
  <line x1="320" y1="364" x2="386" y2="364" stroke="#4338ca" stroke-width="2.5" stroke-dasharray="6 4" marker-end="url(#m-indigo)"/>

  <!-- Center: Joint World-Coordinate Belief Core -->
  <rect x="394" y="34" width="710" height="396" rx="14" fill="#eef2ff" stroke="#4338ca" stroke-width="2.5"/>
  <text x="749" y="72" text-anchor="middle" font-family="{FONT}" font-size="21" font-weight="700" fill="#312e81">2. 世界座標信念狀態維護與聯合指派（N1 + N3-L）</text>

  <rect x="420" y="96" width="318" height="132" rx="10" fill="#ffffff" stroke="#818cf8" stroke-width="1.8"/>
  <text x="579" y="126" text-anchor="middle" font-family="{FONT}" font-size="16" font-weight="700" fill="#312e81">多人互斥與「不在畫面」狀態</text>
  <text x="440" y="156" font-family="{FONT}" font-size="14" fill="#334155">• 同一時刻每個人只在一個世界位置</text>
  <text x="440" y="182" font-family="{FONT}" font-size="14" fill="#334155">• 同一偵測框最多指派給一個人</text>
  <text x="440" y="208" font-family="{FONT}" font-size="14" fill="#334155">• 明確保留「目標不在任何畫面」假設</text>

  <rect x="760" y="96" width="318" height="132" rx="10" fill="#ffffff" stroke="#818cf8" stroke-width="1.8"/>
  <text x="919" y="126" text-anchor="middle" font-family="{FONT}" font-size="16" font-weight="700" fill="#312e81">晚到證據回溯（不改寫歷史即時輸出）</text>
  <text x="780" y="156" font-family="{FONT}" font-size="14" fill="#334155">• 保留窗（30 s）內抵達的雲端答案</text>
  <text x="780" y="182" font-family="{FONT}" font-size="14" fill="#334155">• 回到取證時刻 tₑ 取代本機暫時 LR</text>
  <text x="780" y="208" font-family="{FONT}" font-size="14" fill="#334155">• 依已到達資料重播更新當前信念 bₜ</text>

  <!-- Core Formula Box -->
  <rect x="420" y="250" width="658" height="156" rx="10" fill="#1e1b4b"/>
  <text x="446" y="284" font-family="{FONT}" font-size="16" font-weight="700" fill="#c7d2fe">核心貝氏信念更新（校準對數似然比整合，截斷於 [1/20, 20] 防單點暴衝）：</text>
  <text x="749" y="330" text-anchor="middle" font-family="{MONO}" font-size="22" font-weight="700" fill="#ffffff">bₜ(h) ∝ bₜ⁻(h) · P_pos(zₜ | h) · Λ_evid(zₜ | h)</text>
  <text x="446" y="366" font-family="{FONT}" font-size="14" fill="#e0e7ff">• bₜ⁻(h)：由上一時刻轉移之預測信念（盲區中隨時間擴散）　• P_pos：世界座標位置與互斥關聯似然</text>
  <text x="446" y="392" font-family="{FONT}" font-size="14" fill="#fde68a">• Λ_evid：等待期用本機 Re-ID 暫代 Λ_reid；雲端 VLM 抵達後以 Λ_vlm 覆寫取代（不重複疊加）</text>

  <!-- Arrow to Right -->
  <line x1="1104" y1="232" x2="1170" y2="232" stroke="#334155" stroke-width="2.5" marker-end="url(#m-slate)"/>

  <!-- Right: Unified Q4/Q5 Readout -->
  <rect x="1178" y="34" width="392" height="396" rx="14" fill="#ecfdf5" stroke="#059669" stroke-width="2.5"/>
  <text x="1374" y="72" text-anchor="middle" font-family="{FONT}" font-size="20" font-weight="700" fill="#065f46">3. Q4／Q5 統一讀出</text>

  <rect x="1202" y="96" width="344" height="102" rx="10" fill="#ffffff" stroke="#6ee7b7" stroke-width="1.8"/>
  <text x="1374" y="126" text-anchor="middle" font-family="{FONT}" font-size="16" font-weight="700" fill="#065f46">顯示門檻 τ 決策（取代硬鎖）</text>
  <text x="1374" y="152" text-anchor="middle" font-family="{FONT}" font-size="14" fill="#334155">最高後驗機率 ≥ τ → 輸出目標框（Q4）</text>
  <text x="1374" y="178" text-anchor="middle" font-family="{FONT}" font-size="14" fill="#334155">所有候選 &lt; τ → 誠實留白不誤鎖</text>

  <rect x="1202" y="214" width="344" height="96" rx="10" fill="#ffffff" stroke="#6ee7b7" stroke-width="1.8"/>
  <text x="1374" y="244" text-anchor="middle" font-family="{FONT}" font-size="16" font-weight="700" fill="#065f46">跨鏡切換由信念自然導出（Q5）</text>
  <text x="1374" y="270" text-anchor="middle" font-family="{FONT}" font-size="14" fill="#334155">依各鏡頭可見後驗切換顯示畫面</text>
  <text x="1374" y="294" text-anchor="middle" font-family="{FONT}" font-size="13" fill="#047857">Q4 與 Q5 皆是同一世界信念的讀法</text>

  <rect x="1202" y="326" width="344" height="84" rx="10" fill="#065f46"/>
  <text x="1374" y="356" text-anchor="middle" font-family="{FONT}" font-size="15" font-weight="700" fill="#ffffff">本專題實證效果（28 段探索性）</text>
  <text x="1374" y="382" text-anchor="middle" font-family="{FONT}" font-size="14" fill="#a7f3d0">τ=0.5 錯誤 −60.1%；τ=0.2 跟對 76.86%</text>

  <!-- Bottom: Implemented vs Full Design Scope -->
  <rect x="30" y="460" width="1540" height="232" rx="14" fill="#f8fafc" stroke="#94a3b8" stroke-width="2"/>
  <text x="58" y="498" font-family="{FONT}" font-size="20" font-weight="700" fill="#0f172a">誠實切分：目前已實作驗證範圍 vs. 完整架構設計（TRACKING_ARCHITECTURE.md）</text>

  <rect x="58" y="518" width="720" height="150" rx="10" fill="#ecfdf5" stroke="#10b981" stroke-width="1.8"/>
  <text x="82" y="550" font-family="{FONT}" font-size="17" font-weight="700" fill="#065f46">✓ 本專題已實作並完成離線評估（N1／N3／N3-L／#910／#911）</text>
  <text x="82" y="580" font-family="{FONT}" font-size="15" fill="#064e3b">• 世界座標投影、多人互斥指派與「不在任何畫面」狀態（N1）</text>
  <text x="82" y="608" font-family="{FONT}" font-size="15" fill="#064e3b">• 雲端 VLM 兩兩比對校準似然比閉迴路＋30 s 保留窗晚到回溯（N3）</text>
  <text x="82" y="636" font-family="{FONT}" font-size="15" fill="#064e3b">• 本機 OSNet-AIN 暫時證據（Mac 實測延遲）＋ τ 門檻帕累托掃描（N3-L）</text>

  <rect x="812" y="518" width="730" height="150" rx="10" fill="#fffbeb" stroke="#f59e0b" stroke-width="1.8"/>
  <text x="836" y="550" font-family="{FONT}" font-size="17" font-weight="700" fill="#92400e">◷ 完整設計已定稿、列為未來工作（尚未接入 N1 實作）</text>
  <text x="836" y="580" font-family="{FONT}" font-size="15" fill="#78350f">• 3D Navmesh 測地通行時間軟先驗與鏡頭靜態可視遮擋圖 Vc(x) 負證據</text>
  <text x="836" y="608" font-family="{FONT}" font-size="15" fill="#78350f">• 價值導向預取發問（#897 已凍結預登）與 Tracklet 層級 Min-Cost Flow 平滑</text>
  <text x="836" y="636" font-family="{FONT}" font-size="15" fill="#78350f">• 數位孿生合成資料微調 Re-ID、獨立新場景驗證與正式整合進 8785 工作台</text>
</svg>"""


def main() -> None:
    _write("fig_dt_architecture_v2.svg", build_dt_architecture())
    _write("fig_delay_propagation.svg", build_delay_propagation())
    _write("fig_world_tracker_mech.svg", build_world_tracker_mech())


if __name__ == "__main__":
    main()
