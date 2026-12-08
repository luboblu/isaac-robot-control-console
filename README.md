# 虛擬倉庫機器人控制台

一個完全在本機執行的機器人控制系統示範。你可以用瀏覽器查看倉庫機器人的位置、電量和狀態，點選地圖派遣機器人，並選擇使用 Mock 模擬器或 Docker 裡的 NVIDIA Isaac Sim。

這個專案不需要雲端 API、API key、信用卡或付費服務。

## 目前能做什麼

- 瀏覽器控制台：地圖、機器人狀態、電量、速度和活動紀錄。
- Mock 模式：不啟動 Isaac Sim 也能開發和測試。
- Isaac Sim 模式：控制台透過 localhost bridge 控制 Docker 裡的 Isaac Sim。
- 示範場景：地面、藍色機器人方塊和三個障礙物。
- 碰撞阻擋：機器人靠近示範障礙物時停止並進入 error 狀態。
- SQLite 活動紀錄：資料留在本機，不上傳雲端。
- 所有服務預設只監聽 localhost。

## 系統架構

~~~text
瀏覽器
  |
  v
本機控制台 API :8765
  |
  +-- Mock 模式：Python 本機狀態機
  |
  +-- Isaac 模式：IsaacSimAdapter
                           |
                           v
                    Isaac Sim bridge :8766
                           |
                           v
                    Docker 裡的 Isaac Sim
~~~

前端不直接連 Isaac Sim。前端只使用控制台 API，因此未來替換機器人模型或模擬器時，不必重寫前端。

## 需求

Mock 模式：

- Windows 10 或 Windows 11
- Python 3.10 或更新版本

Isaac Sim 模式：

- Docker Desktop
- 可使用 NVIDIA Container Toolkit 的 NVIDIA GPU
- 足夠的硬碟空間。Isaac Sim 映像解壓後可能超過 70GB，實際大小依版本和 Docker cache 而不同。
- 本專案目前使用 unofficial image：j3soon/runai-isaac-lab-ex:3.0.0-beta2.patch1-ros2-jazzy

## 快速開始：Mock 模式

在專案資料夾開啟 PowerShell：

~~~powershell
.\run.ps1
~~~

開啟瀏覽器：

~~~text
http://127.0.0.1:8765
~~~

Mock 模式不需要啟動 Docker，也不需要 Isaac Sim。

## 啟動 Isaac Sim 模式

依序執行：

1. 雙擊 start-isaac-sim.bat。
2. 雙擊 start-isaac-bridge.bat。
3. 開啟 PowerShell，執行：

~~~powershell
.\run-isaac.ps1
~~~

開啟：

- 控制台：http://127.0.0.1:8765
- Isaac Sim noVNC：http://127.0.0.1:16080/vnc.html
- bridge health：http://127.0.0.1:8766/health

停止：

1. 關閉控制台的 PowerShell。
2. 雙擊 stop-isaac-sim.bat。

停止腳本只會停止容器，不會刪除映像和 volumes。

## API

- GET /api/health：控制台和模擬器連線狀態。
- GET /api/status：機器人位置、電量、狀態和目的地。
- GET /api/logs?limit=20：最近活動紀錄。
- POST /api/target，內容為 {"x": 60, "y": 36}：設定目的地。
- POST /api/command，內容為 {"command": "start"}：支援 start、stop、dock、reset。

Isaac bridge 使用相同概念的本機 API：

- GET /health
- GET /status
- POST /target
- POST /command

## 目前限制

目前 Isaac Sim bridge 是可執行的最終 MVP，不是完整的真實機器人控制器：

- 藍色方塊是示範機器人，不是真實 USD 或 URDF 機器人資產。
- 碰撞阻擋目前是 bridge 裡的 2D AABB 安全檢查。
- 還沒有完整 PhysX 輪式機器人、相機、LiDAR、ROS 2 topic 或路徑規劃。
- 不應拿來直接控制真實機器人。

## 專案結構

~~~text
backend/
  main.py                  控制台 API、Mock 狀態機、SQLite
  isaac_sim_adapter.py     一般 Python 到 Isaac bridge 的 HTTP client
frontend/
  index.html               控制台頁面
  app.js                   前端互動和 API 呼叫
  styles.css               頁面樣式
isaac_sim/
  bridge_server.py         Isaac Sim standalone bridge 和示範場景
tests/
  test_mock_store.py       Mock 模式單元測試
data/
  robot_console.db         本機資料庫，已由 Git 忽略
SDD.md                     規格驅動設計
AGENTS.md                  給 AI agent 的操作規範
AGENT_PLAN.md              agent 協作決策
ISAAC-SIM-INTEGRATION.md   Isaac Sim 新手接入說明
~~~

## 開發與測試

執行 Mock 測試：

~~~powershell
python -m unittest discover -s tests -v
~~~

檢查 Python 語法：

~~~powershell
python -m py_compile backend\main.py backend\isaac_sim_adapter.py isaac_sim\bridge_server.py
~~~

檢查前端語法：

~~~powershell
node --check frontend\app.js
~~~

## 清理 Isaac Sim Docker 資源

只有確認不再使用 Isaac Sim 時才清理。這會刪除大型映像和本專案建立的 Isaac volumes，但不會刪除本專案資料夾：

~~~powershell
docker compose -f docker-compose.isaac-sim-local.yml down
docker image rm j3soon/runai-isaac-lab-ex:3.0.0-beta2.patch1-ros2-jazzy
docker volume rm isaac-robot-control-console_isaac_local_cache isaac-robot-control-console_isaac_local_compute_cache isaac-robot-control-console_isaac_local_config isaac-robot-control-console_isaac_local_data isaac-robot-control-console_isaac_local_logs isaac-robot-control-console_isaac_local_pkg
~~~

## 授權與安全

這是本機開發示範專案。不要把 localhost bridge 直接暴露到公網，也不要把真實機器人控制權限直接接到這個未驗證的 MVP。

## 作者與著作權

本專案由 **盧信廷（Lu Bob，GitHub [@luboblu](https://github.com/luboblu)）** 設計與開發。

© 2026 盧信廷 Lu Bob. All rights reserved.

本專案之程式碼、系統設計與文件，著作權及其他智慧財產權均屬作者所有，受中華民國著作權法及相關法律保護。未經作者書面同意，不得重製、改作、散布、公開傳輸或作商業使用。詳見 [LICENSE](LICENSE)。

本專案引用之第三方資料、套件與素材，權利屬原權利人所有，依其授權條款使用。
