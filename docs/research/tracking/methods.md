# 跨鏡追蹤與模型分流的研究依據

縮短首次查找、在一秒內更新畫面、減少十分鐘內的錯鎖時間，分別涉及檢索、顯示延遲和持續追蹤。以下依系統的決策順序整理四篇 2024 至 2025 年研究，分開說明論文方法、現有設計與下一個可驗證的假設。

[2026 模型與分流技術](model-selection.md)涵蓋多模態檢索、人物再識別、分散式追蹤及合成場景轉移。

## 分數如何進入追蹤器？

[SigLIP 2](https://huggingface.co/google/siglip2-base-patch16-224) 以影像向量比較兩張裁切。[Qwen3-VL-Embedding](https://huggingface.co/Qwen/Qwen3-VL-Embedding-2B/blob/main/scripts/qwen3_vl_embedding.py) 取最後一個有效符號的表示，計算餘弦相似度。[Qwen3-VL-Reranker](https://huggingface.co/Qwen/Qwen3-VL-Reranker-2B/blob/main/scripts/qwen3_vl_reranker.py) 則將查詢和候選放入同一次推論，取肯定與否定的分數差。[Qwen3.5-2B](https://huggingface.co/Qwen/Qwen3.5-2B) 沿用二選一讀出，另比較加入相對位置、時間與鏡頭關係的效果。

同一模型在[衣著條件檢索](text-retrieval.md)和[兩張裁切是否同人](evidence-role.md)面對不同問題。檢索允許多個正確畫面，同人排序要分開服裝相似的不同人。追蹤器對每款模型各自估計似然比，再按回答抵達時間更新路徑。

## 影像進來後，每秒能處理幾格？

Zhao 等人提出 RT-DETR，將不同尺度的特徵交給混合編碼器處理，並可藉由改變解碼層數調整推論速度。見 [DETRs Beat YOLOs on Real-time Object Detection，CVPR 2024](https://openaccess.thecvf.com/content/CVPR2024/papers/Zhao_DETRs_Beat_YOLOs_on_Real-time_Object_Detection_CVPR_2024_paper.pdf)。

本系統以人物框建立可查詢的時間索引。若要為[教學樓的 100 路攝影機](../../deployment/campus-sizing.md)減少運算量，應固定影像、採樣時刻、批次等待上限和後段追蹤器，一次只改一項偵測設定。記錄完整管線每秒完成格數、漏掉遠端小人物的比例，以及首次正確顯示的 p95。把解析度降低一半時，也要檢查人物裁切高度是否仍足以供後段比對。

## 要不要把相似的人接成同一條軌跡？

Xie 等人結合多鏡頭幾何一致性、平面投影、影像框重疊和依追蹤狀態調整的人物再識別。見 [A Robust Online Multi-Camera People Tracking System With Geometric Consistency and State-aware Re-ID Correction，CVPR Workshops 2024](https://openaccess.thecvf.com/content/CVPR2024W/AICity/papers/Xie_A_Robust_Online_Multi-Camera_People_Tracking_System_With_Geometric_Consistency_CVPRW_2024_paper.pdf)。

本研究以相機連通性、移動距離與時間降低不合理候選的權重。試點可在重疊視角先量測同一人足點投影的誤差分布，再分別關閉幾何或外觀證據，觀察遮擋後的重取和正確換鏡。無重疊視角另以通道拓撲和通行時間評分，避免把跨樓層的人投影到同一地面。

## 候選分數偏低時要保留誰？

Shim 等人的 TrackTrack 從現有軌跡出發分配偵測框，也考慮低分框與部分被抑制的偵測結果，並利用現有軌跡決定何時建立新軌跡。見 [Focusing on Tracks for Online Multi-Object Tracking，CVPR 2025](https://openaccess.thecvf.com/content/CVPR2025/papers/Shim_Focusing_on_Tracks_for_Online_Multi-Object_Tracking_CVPR_2025_paper.pdf)。

[初篩回放](laya-cascade.md)顯示只讓一人通過會排除部分正解。可另測遮擋後暫時保留前兩名，待兩條路徑分開後再選人。先算有正確候選的時點中，篩後還能找回多少，再量整段錯鎖與恢復時間。缺偵測的題目另列，才能分辨候選在哪一關遺失。

## 哪些判斷值得送第二個模型？

Dekoninck、Baader 與 Vechev 研究如何結合直接選模型和依序複判，指出估計回答品質是決策關鍵。見 [A Unified Approach to Routing and Cascading for LLMs，ICML 2025](https://proceedings.mlr.press/v267/dekoninck25a.html)。

在追蹤中可比較三種策略。第一種由本機追蹤器依穩定度決定是否提問。第二種讓 Laya 先排序，再交由較慢的模型比對。第三種保留所有符合條件的候選，供較慢的模型逐一比對。第一關若能判斷何時證據不足，就可把這些時點連同完整候選交給第二關。以留出的場景校準信心，並將選項順序反轉，檢查首選是否仍指向同一位候選人。

等候成本須按題計算。記錄每題從首次送出到最後可採納回答的時間，再對整批求 p50 和 p95。即時模式另看證據到達時畫面是否已經切換。所有方法沿用[同一批次的分母與延遲定義](README.md)，候選題與影片逐格追蹤各自比較。這四篇論文提供方法依據，以下[配置選擇](configuration.md)採用本研究的回放結果。
