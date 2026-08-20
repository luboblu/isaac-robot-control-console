# AGENTS.md

## 專案目的

這是一個本機虛擬倉庫機器人控制台。使用者可以用瀏覽器查看機器人狀態、指定目的地、開始、停止、回充和重設。

## 架構不可破壞的規則

1. 前端只能呼叫控制台 API 8765，不可直接呼叫 Isaac Sim。
2. 控制台 API 必須維持 localhost-only，預設為 127.0.0.1:8765。
3. Isaac Sim 必須透過 backend/isaac_sim_adapter.py 和 localhost bridge 溝通。
4. Mock 模式必須持續可用，即使 Docker 或 Isaac Sim 沒有啟動。
5. API 的狀態名稱維持 idle、moving、stopped、docking、charging、error。
6. 不要把 API key、密碼、Docker token 或個人資料寫進程式碼。
7. 不要把 Docker ports 綁定到 0.0.0.0；本專案只允許 127.0.0.1 綁定。
8. 不要未經使用者明確同意刪除 Docker image、volume、資料庫或專案檔案。

## 開發模式

Mock 模式：

    .\run.ps1

Isaac Sim 模式：

    1. start-isaac-sim.bat
    2. start-isaac-bridge.bat
    3. .\run-isaac.ps1

控制台 URL：

    http://127.0.0.1:8765

Isaac Sim noVNC URL：

    http://127.0.0.1:16080/vnc.html

## 測試

每次修改後至少執行：

    python -m unittest discover -s tests -v
    python -m py_compile backend\main.py backend\isaac_sim_adapter.py isaac_sim\bridge_server.py
    node --check frontend\app.js

Isaac 模式 smoke test：

    Invoke-RestMethod http://127.0.0.1:8766/health
    Invoke-RestMethod http://127.0.0.1:8766/status
    Invoke-RestMethod http://127.0.0.1:8765/api/health
    Invoke-RestMethod http://127.0.0.1:8765/api/status

## API 合約

控制台：

    GET  /api/health
    GET  /api/status
    GET  /api/logs?limit=20
    POST /api/target       {"x": 60, "y": 36}
    POST /api/command      {"command": "start"}

指令：

    start、stop、dock、reset

回應應保持 JSON，狀態資料放在 state.robot 或 robot 欄位，錯誤要回傳 success=false 和可讀訊息。

## Isaac bridge 規則

bridge 在 Isaac Sim 自己的 Python runtime 中啟動，不能在一般 Python backend 直接 import Isaac Sim。

bridge 預設：

    host 0.0.0.0
    port 8766

Docker Compose 只把容器的 8766 綁到主機 127.0.0.1:8766，因此 host 設定不代表對外公開。

沒有指定 USD 時，bridge 會建立 /World/Robot 和示範障礙物。這是示範場景，不是真實機器人資產。若加入真實 USD，必須確認 robot prim path 和碰撞設定。

## 修改指引

- 優先小幅修改，保留既有 API。
- 新增 simulator 功能時，先在 adapter/bridge 層處理，不要把 Isaac Sim import 放進前端。
- 修改狀態機時，同時更新 SDD.md、README.md 和測試。
- 任何真實機器人、ROS 2、遠端網路或雲端部署功能，都要先更新 SDD 並明確標示安全限制。
- 不要把 generated __pycache__、SQLite runtime data 或 Docker cache 提交到 Git。

## 完成定義

- Mock 模式仍可啟動。
- API 和前端語法檢查通過。
- tests 測試通過。
- Isaac bridge health/status 可用時，控制台回報 simulator.mode=isaac 且 connected=true。
- 文件與實際啟動流程一致。