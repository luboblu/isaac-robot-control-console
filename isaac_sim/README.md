# Isaac Sim 整合準備

這個資料夾是第二階段的 Isaac Sim 連接層。目前主控制台仍使用 Mock Simulator；原因是本機尚未偵測到 Isaac Sim 安裝環境。

## 官方建議的執行方式

Isaac Sim 的 Python 應使用安裝目錄內的 `python.bat`（Windows），不能直接用一般 Python 執行。官方 standalone 流程會先啟動 `SimulationApp`，再載入 Isaac Sim 模組。

## 這一階段新增的內容

- `backend/isaac_sim_adapter.py`：一般 Python 控制台使用的 localhost bridge client。
- `bridge_server.py`：預留在 Isaac Sim Python 環境中執行的橋接服務。
- 控制台和 Isaac Sim 之間使用 `127.0.0.1:8766` 的 JSON HTTP 通訊，不需要雲端 API 或信用卡。

## 預計啟動流程

```text
1. 啟動 Isaac Sim 的 python.bat 與 bridge_server.py
2. bridge_server.py 載入 USD 場景和 /World/Robot
3. 控制台改用 IsaacSimAdapter
4. 網頁按鈕 → 控制台 API → localhost bridge → Isaac Sim
```

## 目前尚未做的事

- 指定實際機器人 USD/URDF
- 確認場景中的 robot prim path
- 在你的電腦上啟動 Isaac Sim
- 驗證 Isaac Sim 內的真實移動、物理和感測器

這些項目必須在 Isaac Sim 安裝完成並知道你的場景/機器人路徑後才能驗證。

