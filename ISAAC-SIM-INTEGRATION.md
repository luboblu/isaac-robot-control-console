# Isaac Sim 接入控制台：新手操作

這個專案現在有兩種模式：

- Mock：不啟動 Isaac Sim 也能測試網頁和 API。
- Isaac：控制台透過 localhost bridge 控制 Docker 裡的 Isaac Sim。

## 第一次啟動

1. 雙擊 start-isaac-sim.bat，啟動本機 Docker 容器。
2. 雙擊 start-isaac-bridge.bat，啟動 Isaac Sim 和 bridge。
3. 另開 PowerShell，在專案資料夾執行：

    .\run-isaac.ps1

4. 開啟 http://127.0.0.1:8765。
5. 另開 http://127.0.0.1:16080/vnc.html，可以看到 Isaac Sim 的 3D 畫面。

## 這條資料流在做什麼

    瀏覽器
      ↓
    控制台 API：127.0.0.1:8765
      ↓
    IsaacSimAdapter
      ↓
    bridge：127.0.0.1:8766
      ↓
    Docker 裡的 Isaac Sim

前端不直接碰 Isaac Sim，所以之後換機器人、加相機或 LiDAR 時，前端 API 可以維持不變。

## 測試 bridge

    Invoke-RestMethod http://127.0.0.1:8766/health
    Invoke-RestMethod http://127.0.0.1:8766/status

在控制台點選地圖設定目的地，再按「開始移動」。控制台地圖和 Isaac Sim 場景中的藍色方塊會同步移動。

如果要回到不依賴 Isaac Sim 的模式，關閉 Isaac 模式的後端，改執行：

    .\run.ps1

## 停止

- 關閉後端 PowerShell 視窗。
- 雙擊 stop-isaac-sim.bat。
- 目前不會刪除 Docker 映像；要釋放空間，等確認使用完後再另外執行清理。