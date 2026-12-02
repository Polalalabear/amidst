# N6 LIVE 媒體與校正來源

1. 原交付 `character.glb` 658,080 bytes、`scene.glb` 33,941,072 bytes，含 8 台相機。
2. Blender 世界 `(x,y,z)` 映到 glTF `(x,z,-y)`；單位為 m。
3. 行走 1.2 m/s、跑步 2.5 m/s；GLB 以 idle／walk／run 動畫分段定位。
4. Baked GLB 的逐檔記錄在 [素材 manifest](N6_LIVE_ASSETS_MANIFEST_20261115.json)，23 張比較圖在 [截圖清單](N6_LIVE_ASSETS_SCREENSHOTS_20261115.json)。
5. 重建以 `export_n6_live_assets.py`、`package_n6_gltf.py`、`verify_n6_geometry.py`、`compare_n6_rgb.py`、`manifest_n6_assets.py` 的順序處理新輸出。原命令、輸入 SHA 和驗收範圍存於 [歷史收據](https://github.com/Polalalabear/amidst/blob/5800c020be374516182b4aa99a6d8e985ccabf6b/docs/operations/N6_LIVE_ASSETS_20261115.md)，驗證範圍限於展示素材及標定。
