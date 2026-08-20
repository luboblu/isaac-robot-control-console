# SDD：虛擬倉庫機器人控制台

版本：0.1.0  
狀態：第一版 MVP 設計與實作  
更新日期：2026-08-20

## 1. 目標

建立一個可以在本機執行的機器人控制台，讓使用者透過瀏覽器查看虛擬倉庫中的機器人狀態，並下達開始、停止、前往指定位置與回充電站等指令。

第一版先使用本機 Mock Simulator 模擬機器人的移動，讓前端、API 和資料紀錄可以在沒有 Isaac Sim、雲端帳號或付費 API 的情況下完成驗證。程式碼會保留 Simulator Adapter 介面，之後再接上 Isaac Sim。

## 2. 範圍

### 包含

- 本機網頁控制台
- 單一虛擬倉庫機器人
- 機器人位置、電量、狀態、目前任務顯示
- 開始、停止、回充電站、重設等控制指令
- 點選倉庫地圖設定目的地
- 基本移動模擬與障礙物碰撞預警
- 本機活動紀錄與任務紀錄
- 未來接 Isaac Sim 的 adapter 抽象層

### 不包含

- 真實機器人控制
- 使用者登入與權限管理
- 多機器人協同
- 雲端部署
- 付費第三方 API
- 第一版直接嵌入 Isaac Sim 的即時 3D 串流

## 3. 使用者故事

1. 作為操作人員，我想在瀏覽器看到機器人目前在哪裡，以便掌握狀態。
2. 作為操作人員，我想點擊倉庫地圖指定目的地，以便派遣機器人。
3. 作為操作人員，我想按下開始、停止或回充電站，以便控制任務。
4. 作為操作人員，我想看到電量和錯誤訊息，以便及早處理異常。
5. 作為開發者，我想在沒有 Isaac Sim 時先使用 Mock Simulator，以便低成本開發和測試。

## 4. 系統架構

```text
瀏覽器
  └─ frontend/index.html + styles.css + app.js
       │ HTTP JSON API
       ▼
本機 Python 伺服器（backend/main.py）
  ├─ Command API：接收控制指令
  ├─ Status API：提供機器人狀態
  ├─ MockSimulatorAdapter：第一版本機模擬
  └─ SQLite：本機儲存活動與任務紀錄

未來：把 MockSimulatorAdapter 換成 IsaacSimAdapter，API 和前端維持不變。
```

## 5. 技術決策

- 使用 Python 標準函式庫 `http.server`，避免第一版必須下載套件或綁定雲端服務。
- 使用原生 HTML、CSS、JavaScript，降低新手學習門檻。
- 使用 SQLite 作為本機資料庫，資料放在 `data/robot_console.db`。
- API 使用 JSON over HTTP；第一版每秒輪詢狀態，避免先引入 WebSocket 複雜度。
- 使用 simulator adapter 介面隔離模擬器，讓未來接 Isaac Sim 時不必重寫前端。
- 伺服器預設只監聽 `127.0.0.1`，不讓外部網路直接控制本機模擬器。

## 6. API 規格

### `GET /api/status`

回傳目前機器人狀態。

```json
{
  "robot": {
    "id": "AMR-001",
    "name": "Warehouse Rover",
    "x": 3.4,
    "y": 2.1,
    "battery": 84,
    "status": "moving",
    "target": {"x": 8, "y": 5},
    "speed": 1.2
  },
  "updated_at": "2026-08-20T12:00:00+08:00"
}
```

### `POST /api/command`

請求：

```json
{"command":"start"}
```

支援指令：`start`、`stop`、`dock`、`reset`。

### `POST /api/target`

請求：

```json
{"x":8,"y":5}
```

設定倉庫地圖中的目的地。

### `GET /api/logs?limit=20`

回傳最近的活動紀錄。

### `GET /api/health`

回傳：

```json
{"ok":true,"service":"robot-control-console"}
```

## 7. 狀態機

```text
idle ── start ──▶ moving ── 抵達目的地 ──▶ idle
  │                  │
  └──── dock ◀───────┘

moving ── stop ──▶ stopped
stopped ── start ──▶ moving
任何狀態 ── reset ──▶ idle
```

## 8. 驗收條件

- 執行 `python backend/main.py` 後，瀏覽器可開啟 `http://127.0.0.1:8765`。
- 頁面能顯示機器人狀態、電量、位置與活動紀錄。
- 點選地圖空白位置後，API 會收到目的地，機器人會在模擬器中逐步移動。
- 點擊「開始」後，機器人會朝目的地前進。
- 點擊「停止」後，機器人停止移動。
- 點擊「回充電站」後，機器人回到 `(1, 1)`，並恢復電量。
- 重新整理頁面後，活動紀錄仍可從 SQLite 讀取。
- API 只監聽 localhost，不需要任何 API key 或信用卡。
- 在未安裝 Isaac Sim 的情況下，Mock Simulator 仍能完整展示 MVP。

## 9. 後續接 Isaac Sim 的方式

新增 `IsaacSimAdapter`，實作和 `MockSimulatorAdapter` 相同的方法：

- `get_state()`
- `set_target(x, y)`
- `command(name)`
- `tick()`

Isaac Sim 負責真實物理、相機和感測器資料；本機 API 和前端仍維持同一組介面。這樣可以先完成系統畫面，再逐步換掉模擬核心。

