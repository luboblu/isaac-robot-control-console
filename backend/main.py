from __future__ import annotations

import json
import math
import mimetypes
import os
import sqlite3
import threading
import time
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

try:
    from .isaac_sim_adapter import IsaacSimAdapter, IsaacSimBridgeError
except ImportError:
    from isaac_sim_adapter import IsaacSimAdapter, IsaacSimBridgeError


PROJECT_ROOT = Path(__file__).resolve().parents[1]
FRONTEND_ROOT = PROJECT_ROOT / "frontend"
DATA_ROOT = PROJECT_ROOT / "data"
DATABASE_PATH = DATA_ROOT / "robot_console.db"
HOST = "127.0.0.1"
PORT = 8765


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


class RobotStore:
    """本機狀態、狀態機、Mock Simulator 與 SQLite 紀錄。"""

    MAP_WIDTH = 100.0
    MAP_HEIGHT = 60.0
    DOCKING_STATION = {"x": 8.0, "y": 8.0}

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.lock = threading.RLock()
        self.last_tick = time.monotonic()
        self.mode = os.getenv("SIMULATOR_MODE", "mock").strip().lower()
        if self.mode not in {"mock", "isaac"}:
            self.mode = "mock"
        self.isaac_adapter = (
            IsaacSimAdapter(os.getenv("ISAAC_BRIDGE_URL", "http://127.0.0.1:8766"))
            if self.mode == "isaac"
            else None
        )
        self.state: dict[str, Any] = {
            "id": "AMR-001",
            "name": "Warehouse Rover",
            "x": 18.0,
            "y": 24.0,
            "battery": 84.0,
            "status": "idle",
            "target": None,
            "speed": 9.0,
            "message": "等待任務",
        }
        self._setup_database()
        self._restore_state()
        self._append_log("system", True, "控制台已啟動")

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _setup_database(self) -> None:
        DATA_ROOT.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS robot_state (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    x REAL NOT NULL,
                    y REAL NOT NULL,
                    battery REAL NOT NULL,
                    status TEXT NOT NULL,
                    target_x REAL,
                    target_y REAL,
                    speed REAL NOT NULL,
                    message TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS activity_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    command TEXT NOT NULL,
                    success INTEGER NOT NULL,
                    message TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    def _restore_state(self) -> None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM robot_state WHERE id = ?", (self.state["id"],)
            ).fetchone()
        if row is None:
            self._save_state()
            return
        with self.lock:
            self.state.update(
                {
                    "name": row["name"],
                    "x": row["x"],
                    "y": row["y"],
                    "battery": row["battery"],
                    "status": row["status"] if row["status"] not in {"moving", "docking"} else "stopped",
                    "target": (
                        {"x": row["target_x"], "y": row["target_y"]}
                        if row["target_x"] is not None and row["target_y"] is not None
                        else None
                    ),
                    "speed": row["speed"],
                    "message": row["message"],
                }
            )

    def _save_state(self) -> None:
        with self._connect() as connection:
            target = self.state["target"] or {}
            connection.execute(
                """
                INSERT INTO robot_state
                    (id, name, x, y, battery, status, target_x, target_y, speed, message, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name,
                    x=excluded.x,
                    y=excluded.y,
                    battery=excluded.battery,
                    status=excluded.status,
                    target_x=excluded.target_x,
                    target_y=excluded.target_y,
                    speed=excluded.speed,
                    message=excluded.message,
                    updated_at=excluded.updated_at
                """,
                (
                    self.state["id"],
                    self.state["name"],
                    self.state["x"],
                    self.state["y"],
                    self.state["battery"],
                    self.state["status"],
                    target.get("x"),
                    target.get("y"),
                    self.state["speed"],
                    self.state["message"],
                    now_iso(),
                ),
            )

    def _append_log(self, command: str, success: bool, message: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO activity_logs (command, success, message, created_at) VALUES (?, ?, ?, ?)",
                (command, int(success), message, now_iso()),
            )

    def _remote_snapshot(self, payload: dict[str, Any]) -> dict[str, Any]:
        """把 Isaac Sim 回傳的狀態同步到本機 API 使用的格式。"""
        remote_robot = dict(payload.get("robot") or {})
        with self.lock:
            for key in ("id", "name", "x", "y", "battery", "status", "target", "speed", "message"):
                if key in remote_robot:
                    self.state[key] = remote_robot[key]
            self._save_state()
        return {
            "robot": remote_robot,
            "updated_at": payload.get("updated_at", now_iso()),
            "simulator": {"mode": "isaac", "connected": True},
        }

    def _remote_failure(self, error: Exception) -> dict[str, Any]:
        with self.lock:
            robot = dict(self.state)
            robot["message"] = f"Isaac Sim bridge 未連線：{error}"
            return {
                "robot": robot,
                "updated_at": now_iso(),
                "simulator": {"mode": "isaac", "connected": False},
            }

    def health(self) -> dict[str, Any]:
        if self.isaac_adapter is None:
            return {
                "ok": True,
                "service": "robot-control-console",
                "simulator": {"mode": "mock", "connected": True},
            }
        try:
            self.isaac_adapter.health()
            return {
                "ok": True,
                "service": "robot-control-console",
                "simulator": {"mode": "isaac", "connected": True},
            }
        except IsaacSimBridgeError as error:
            return {
                "ok": False,
                "service": "robot-control-console",
                "simulator": {"mode": "isaac", "connected": False},
                "message": str(error),
            }

    def snapshot(self) -> dict[str, Any]:
        if self.isaac_adapter is not None:
            try:
                return self._remote_snapshot(self.isaac_adapter.snapshot())
            except IsaacSimBridgeError as error:
                return self._remote_failure(error)
        with self.lock:
            robot = dict(self.state)
            robot["battery"] = round(robot["battery"], 1)
            robot["x"] = round(robot["x"], 1)
            robot["y"] = round(robot["y"], 1)
            robot["speed"] = round(robot["speed"], 1)
            return {
                "robot": robot,
                "updated_at": now_iso(),
                "simulator": {"mode": "mock", "connected": True},
            }

    def logs(self, limit: int = 20) -> list[dict[str, Any]]:
        safe_limit = max(1, min(int(limit), 100))
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT id, command, success, message, created_at FROM activity_logs ORDER BY id DESC LIMIT ?",
                (safe_limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def set_target(self, x: Any, y: Any) -> tuple[bool, str]:
        if self.isaac_adapter is not None:
            try:
                result = self.isaac_adapter.set_target(float(x), float(y))
                success = bool(result.get("success"))
                message = str(result.get("message", "Isaac Sim 已處理目的地"))
                if success:
                    self._remote_snapshot(result)
                self._append_log("set_target", success, message)
                return success, message
            except (TypeError, ValueError, IsaacSimBridgeError) as error:
                message = str(error)
                self._append_log("set_target", False, message)
                return False, message
        try:
            target_x = float(x)
            target_y = float(y)
        except (TypeError, ValueError):
            return False, "目的地座標必須是數字"

        if not (0 <= target_x <= self.MAP_WIDTH and 0 <= target_y <= self.MAP_HEIGHT):
            return False, "目的地超出倉庫範圍"

        with self.lock:
            if self.state["status"] in {"charging", "docking"}:
                return False, "機器人正在回充，請先重設或等待完成"
            self.state["target"] = {"x": target_x, "y": target_y}
            self.state["message"] = f"目的地已設定為 ({target_x:.1f}, {target_y:.1f})"
            self._save_state()
            self._append_log("set_target", True, self.state["message"])
        return True, "目的地已設定"

    def command(self, command_name: str) -> tuple[bool, str]:
        command_name = str(command_name or "").lower().strip()
        if self.isaac_adapter is not None:
            try:
                result = self.isaac_adapter.command(command_name)
                success = bool(result.get("success"))
                message = str(result.get("message", "Isaac Sim 已處理指令"))
                if success and isinstance(result.get("state"), dict):
                    self._remote_snapshot(result["state"])
                self._append_log(command_name or "unknown", success, message)
                return success, message
            except IsaacSimBridgeError as error:
                message = str(error)
                self._append_log(command_name or "unknown", False, message)
                return False, message
        with self.lock:
            status = self.state["status"]

            if command_name == "start":
                if status in {"moving", "docking"}:
                    return self._reject(command_name, "機器人已經在移動")
                if status == "charging":
                    return self._reject(command_name, "機器人正在回充")
                if status == "error":
                    return self._reject(command_name, "機器人發生錯誤，請先重設")
                if self.state["target"] is None:
                    self.state["target"] = {"x": 82.0, "y": 42.0}
                self.state["status"] = "moving"
                self.state["message"] = "已開始前往目的地"

            elif command_name == "stop":
                if status not in {"moving", "docking"}:
                    return self._reject(command_name, "機器人目前沒有正在執行的移動任務")
                self.state["status"] = "stopped"
                self.state["message"] = "機器人已停止"

            elif command_name == "dock":
                if status == "charging":
                    return self._reject(command_name, "機器人已經在充電")
                self.state["target"] = dict(self.DOCKING_STATION)
                self.state["status"] = "docking"
                self.state["message"] = "正在前往充電站"

            elif command_name == "reset":
                self.state.update(
                    {
                        "x": 18.0,
                        "y": 24.0,
                        "battery": 84.0,
                        "status": "idle",
                        "target": None,
                        "message": "系統已重設，等待任務",
                    }
                )

            else:
                return self._reject(command_name or "unknown", "不支援的指令")

            self._save_state()
            self._append_log(command_name, True, self.state["message"])
            return True, self.state["message"]

    def _reject(self, command_name: str, message: str) -> tuple[bool, str]:
        self._append_log(command_name, False, message)
        return False, message

    def tick(self) -> None:
        if self.isaac_adapter is not None:
            return
        now = time.monotonic()
        delta = min(now - self.last_tick, 0.5)
        self.last_tick = now
        if delta <= 0:
            return

        with self.lock:
            status = self.state["status"]
            if status == "charging":
                old_battery = self.state["battery"]
                self.state["battery"] = min(100.0, old_battery + (18.0 * delta))
                if self.state["battery"] >= 99.9:
                    self.state["battery"] = 100.0
                    self.state["status"] = "idle"
                    self.state["message"] = "充電完成，等待任務"
                    self._append_log("charge_complete", True, self.state["message"])
                self._save_state()
                return

            if status not in {"moving", "docking"} or not self.state["target"]:
                return

            target = self.state["target"]
            dx = target["x"] - self.state["x"]
            dy = target["y"] - self.state["y"]
            distance = math.hypot(dx, dy)
            step = self.state["speed"] * delta

            if distance <= step:
                self.state["x"] = target["x"]
                self.state["y"] = target["y"]
                if status == "docking":
                    self.state["status"] = "charging"
                    self.state["battery"] = min(100.0, self.state["battery"] + 8.0)
                    self.state["message"] = "已抵達充電站，開始充電"
                    self._append_log("dock_arrived", True, self.state["message"])
                else:
                    self.state["status"] = "idle"
                    self.state["message"] = "已抵達目的地"
                    self._append_log("arrived", True, self.state["message"])
                self.state["target"] = None
            else:
                self.state["x"] += dx / distance * step
                self.state["y"] += dy / distance * step
                if status == "moving":
                    self.state["battery"] = max(0.0, self.state["battery"] - (0.6 * delta))
                    if self.state["battery"] <= 5.0:
                        self.state["status"] = "error"
                        self.state["target"] = None
                        self.state["message"] = "電量過低，請回充"
                        self._append_log("low_battery", False, self.state["message"])
            self._save_state()


STORE = RobotStore(DATABASE_PATH)


class RequestHandler(BaseHTTPRequestHandler):
    server_version = "RobotControlConsole/0.1"

    def log_message(self, format_string: str, *args: Any) -> None:
        print(f"[{now_iso()}] {format_string % args}")

    def _send_json(self, payload: dict[str, Any], status: HTTPStatus = HTTPStatus.OK) -> None:
        encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(encoded)

    def _send_error_json(self, message: str, status: HTTPStatus) -> None:
        self._send_json({"success": False, "message": message}, status)

    def _read_json(self) -> dict[str, Any]:
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length > 1_000_000:
            raise ValueError("請求內容太大")
        raw = self.rfile.read(content_length)
        data = json.loads(raw.decode("utf-8") or "{}")
        if not isinstance(data, dict):
            raise ValueError("請求格式必須是 JSON 物件")
        return data

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        if path == "/api/health":
            self._send_json(STORE.health())
            return
        if path == "/api/status":
            self._send_json(STORE.snapshot())
            return
        if path == "/api/logs":
            query = parse_qs(parsed.query)
            try:
                limit = int(query.get("limit", [20])[0])
            except (TypeError, ValueError):
                limit = 20
            self._send_json({"logs": STORE.logs(limit)})
            return
        self._serve_static(path)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        try:
            payload = self._read_json()
            if parsed.path == "/api/command":
                success, message = STORE.command(payload.get("command", ""))
            elif parsed.path == "/api/target":
                success, message = STORE.set_target(payload.get("x"), payload.get("y"))
            else:
                self._send_error_json("找不到 API 路徑", HTTPStatus.NOT_FOUND)
                return
        except (ValueError, json.JSONDecodeError) as error:
            self._send_error_json(str(error), HTTPStatus.BAD_REQUEST)
            return
        except Exception as error:  # pragma: no cover - 防止單一請求讓伺服器停止
            print(f"[{now_iso()}] API error: {error}")
            self._send_error_json("伺服器發生未預期錯誤", HTTPStatus.INTERNAL_SERVER_ERROR)
            return

        status = HTTPStatus.OK if success else HTTPStatus.CONFLICT
        self._send_json({"success": success, "message": message, "state": STORE.snapshot()}, status)

    def _serve_static(self, path: str) -> None:
        relative_path = "index.html" if path in {"", "/"} else path.lstrip("/")
        if relative_path.startswith("api/") or ".." in Path(relative_path).parts:
            self._send_error_json("找不到資源", HTTPStatus.NOT_FOUND)
            return
        file_path = FRONTEND_ROOT / relative_path
        if not file_path.is_file():
            self._send_error_json("找不到頁面", HTTPStatus.NOT_FOUND)
            return
        content = file_path.read_bytes()
        content_type = mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type in {"application/javascript", "application/json"}:
            content_type += "; charset=utf-8"
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


def simulator_loop() -> None:
    while True:
        try:
            STORE.tick()
        except Exception as error:  # pragma: no cover
            print(f"[{now_iso()}] simulator tick error: {error}")
        time.sleep(0.2)


def main() -> None:
    threading.Thread(target=simulator_loop, daemon=True, name="mock-simulator").start()
    server = ThreadingHTTPServer((HOST, PORT), RequestHandler)
    print(f"虛擬倉庫機器人控制台已啟動（模擬器模式：{STORE.mode}）")
    print(f"瀏覽器網址：http://{HOST}:{PORT}")
    print("按 Ctrl+C 停止伺服器")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n正在停止伺服器...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

