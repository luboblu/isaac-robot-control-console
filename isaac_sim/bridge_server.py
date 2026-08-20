"""Minimal localhost bridge to run with Isaac Sim's python.bat.

Example from the Isaac Sim installation directory on Windows:

    python.bat C:\\path\\to\\project\\isaac_sim\\bridge_server.py --usd C:\\path\\to\\warehouse.usd --robot-prim /World/Robot

The bridge moves the translation of one robot prim on the X/Y plane. Replace
the movement code with a robot-specific controller after selecting the actual
robot asset.
"""

from __future__ import annotations

import argparse
import json
import math
import threading
import time
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from isaacsim import SimulationApp


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


class IsaacRobotBridge:
    def __init__(self, usd_path: str | None, robot_prim_path: str) -> None:
        self.simulation_app = SimulationApp({"headless": False})
        import omni.usd
        from pxr import Gf, UsdGeom

        self.omni_usd = omni.usd
        self.Gf = Gf
        self.UsdGeom = UsdGeom
        self.robot_prim_path = robot_prim_path
        self.lock = threading.RLock()
        self.last_tick = time.monotonic()
        self.status = "idle"
        self.message = "等待任務"
        self.battery = 84.0
        self.speed = 9.0
        self.target: dict[str, float] | None = None
        self.obstacles = (
            (35.0, 16.0, 3.0, 2.0),
            (55.0, 42.0, 3.0, 2.0),
            (76.0, 20.0, 3.0, 2.0),
        )
        if usd_path:
            self.omni_usd.get_context().open_stage(usd_path)
            self.simulation_app.update()
        else:
            self._create_demo_scene()

    def _create_demo_scene(self) -> None:
        """沒有 USD 時建立一個可直接展示和控制的簡單倉庫場景。"""
        context = self.omni_usd.get_context()
        context.new_stage()
        self.simulation_app.update()
        stage = context.get_stage()
        if stage is None:
            raise RuntimeError("Isaac Sim 無法建立場景")

        from pxr import Gf, UsdGeom, UsdLux

        UsdGeom.Xform.Define(stage, "/World")

        ground = UsdGeom.Cube.Define(stage, "/World/Ground")
        ground.CreateSizeAttr(1.0)
        UsdGeom.XformCommonAPI(ground.GetPrim()).SetTranslate(Gf.Vec3d(50, 30, -0.5))
        UsdGeom.XformCommonAPI(ground.GetPrim()).SetScale(Gf.Vec3f(50, 30, 0.5))
        ground.CreateDisplayColorAttr().Set([Gf.Vec3f(0.12, 0.15, 0.18)])

        robot = UsdGeom.Cube.Define(stage, self.robot_prim_path)
        robot.CreateSizeAttr(1.0)
        UsdGeom.XformCommonAPI(robot.GetPrim()).SetTranslate(Gf.Vec3d(18, 24, 1.0))
        UsdGeom.XformCommonAPI(robot.GetPrim()).SetScale(Gf.Vec3f(1.6, 1.1, 1.0))
        robot.CreateDisplayColorAttr().Set([Gf.Vec3f(0.1, 0.7, 0.95)])

        for index, (x, y, width, height) in enumerate(self.obstacles, start=1):
            obstacle = UsdGeom.Cube.Define(stage, f"/World/Obstacle{index}")
            obstacle.CreateSizeAttr(1.0)
            UsdGeom.XformCommonAPI(obstacle.GetPrim()).SetTranslate(Gf.Vec3d(x, y, 1.0))
            UsdGeom.XformCommonAPI(obstacle.GetPrim()).SetScale(Gf.Vec3f(width, height, 1.0))
            obstacle.CreateDisplayColorAttr().Set([Gf.Vec3f(0.85, 0.35, 0.12)])

        light = UsdLux.DistantLight.Define(stage, "/World/Light")
        light.CreateIntensityAttr(2500)
        light.CreateAngleAttr(45)
        self.simulation_app.update()

    def _would_collide(self, x: float, y: float) -> bool:
        """簡單 2D 障礙物檢查，避免示範機器人穿過方塊。"""
        robot_half_x = 0.8
        robot_half_y = 0.55
        padding = 0.15
        for obstacle_x, obstacle_y, width, height in self.obstacles:
            if (
                abs(x - obstacle_x) <= width / 2 + robot_half_x + padding
                and abs(y - obstacle_y) <= height / 2 + robot_half_y + padding
            ):
                return True
        return False

    def _prim(self):
        stage = self.omni_usd.get_context().get_stage()
        return stage.GetPrimAtPath(self.robot_prim_path) if stage else None

    def _position(self) -> tuple[float, float, float]:
        prim = self._prim()
        if not prim or not prim.IsValid():
            return 0.0, 0.0, 0.0
        transform = self.UsdGeom.Xformable(prim).ComputeLocalToWorldTransform(0)
        translation = transform.ExtractTranslation()
        return float(translation[0]), float(translation[1]), float(translation[2])

    def _set_position(self, x: float, y: float, z: float) -> None:
        prim = self._prim()
        if not prim or not prim.IsValid():
            return
        self.UsdGeom.XformCommonAPI(prim).SetTranslate(self.Gf.Vec3d(x, y, z))

    def snapshot(self) -> dict[str, Any]:
        with self.lock:
            x, y, z = self._position()
            return {
                "robot": {
                    "id": "AMR-001",
                    "name": "Isaac Sim Rover",
                    "x": round(x, 2),
                    "y": round(y, 2),
                    "z": round(z, 2),
                    "battery": round(self.battery, 1),
                    "status": self.status,
                    "target": self.target,
                    "speed": self.speed if self.status in {"moving", "docking"} else 0.0,
                    "message": self.message,
                },
                "updated_at": now_iso(),
            }

    def command(self, command_name: str) -> tuple[bool, str]:
        with self.lock:
            if command_name == "start":
                if self.status in {"moving", "docking", "charging"}:
                    return False, "機器人目前不能開始"
                self.target = self.target or {"x": 82.0, "y": 42.0}
                self.status = "moving"
                self.message = "Isaac Sim 已開始移動"
            elif command_name == "stop":
                self.status = "stopped"
                self.message = "Isaac Sim 已停止"
            elif command_name == "dock":
                self.target = {"x": 8.0, "y": 8.0}
                self.status = "docking"
                self.message = "Isaac Sim 正在前往充電站"
            elif command_name == "reset":
                _, _, z = self._position()
                self._set_position(18.0, 24.0, z)
                self.target = None
                self.status = "idle"
                self.battery = 84.0
                self.message = "Isaac Sim 狀態已重設"
            else:
                return False, "不支援的指令"
            return True, self.message

    def set_target(self, x: float, y: float) -> tuple[bool, str]:
        with self.lock:
            if self.status in {"charging", "docking"}:
                return False, "機器人正在回充"
            self.target = {"x": float(x), "y": float(y)}
            self.message = f"目的地已設定為 ({x:.1f}, {y:.1f})"
            return True, self.message

    def tick(self) -> None:
        now = time.monotonic()
        delta = min(now - self.last_tick, 0.5)
        self.last_tick = now
        with self.lock:
            if self.status == "charging":
                self.battery = min(100.0, self.battery + 18.0 * delta)
                if self.battery >= 99.9:
                    self.battery = 100.0
                    self.status = "idle"
                    self.message = "充電完成"
                return
            if self.status not in {"moving", "docking"} or not self.target:
                return
            x, y, z = self._position()
            dx = self.target["x"] - x
            dy = self.target["y"] - y
            distance = math.hypot(dx, dy)
            step = self.speed * delta
            if distance <= step:
                self._set_position(self.target["x"], self.target["y"], z)
                if self.status == "docking":
                    self.status = "charging"
                    self.message = "已抵達充電站，開始充電"
                else:
                    self.status = "idle"
                    self.message = "已抵達目的地"
                self.target = None
            else:
                direction_x = dx / distance
                direction_y = dy / distance
                substeps = max(1, math.ceil(step / 0.5))
                for index in range(1, substeps + 1):
                    progress = step * index / substeps
                    next_x = x + direction_x * progress
                    next_y = y + direction_y * progress
                    if self._would_collide(next_x, next_y):
                        self.status = "error"
                        self.target = None
                        self.message = "偵測到障礙物，已停止"
                        return
                    self._set_position(next_x, next_y, z)
                self.battery = max(0.0, self.battery - 0.6 * delta)


BRIDGE: IsaacRobotBridge | None = None


class BridgeHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args: Any) -> None:
        print(f"[{now_iso()}] {fmt % args}")

    def send_json(self, payload: dict[str, Any], status: HTTPStatus = HTTPStatus.OK) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def read_json(self) -> dict[str, Any]:
        size = int(self.headers.get("Content-Length", "0"))
        return json.loads(self.rfile.read(size).decode("utf-8") or "{}")

    def do_GET(self) -> None:
        if BRIDGE is None:
            self.send_json({"ok": False, "message": "bridge 尚未啟動"}, HTTPStatus.SERVICE_UNAVAILABLE)
            return
        if self.path == "/health":
            self.send_json({"ok": True, "service": "isaac-sim-bridge"})
        elif self.path == "/status":
            self.send_json(BRIDGE.snapshot())
        else:
            self.send_json({"ok": False, "message": "找不到路徑"}, HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        if BRIDGE is None:
            self.send_json({"success": False, "message": "bridge 尚未啟動"}, HTTPStatus.SERVICE_UNAVAILABLE)
            return
        try:
            payload = self.read_json()
            if self.path == "/command":
                success, message = BRIDGE.command(str(payload.get("command", "")))
            elif self.path == "/target":
                success, message = BRIDGE.set_target(float(payload["x"]), float(payload["y"]))
            else:
                self.send_json({"success": False, "message": "找不到路徑"}, HTTPStatus.NOT_FOUND)
                return
            self.send_json({"success": success, "message": message, "state": BRIDGE.snapshot()}, HTTPStatus.OK if success else HTTPStatus.CONFLICT)
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
            self.send_json({"success": False, "message": str(error)}, HTTPStatus.BAD_REQUEST)


def main() -> None:
    global BRIDGE
    parser = argparse.ArgumentParser()
    parser.add_argument("--usd", default=None, help="要載入的 USD 場景")
    parser.add_argument("--robot-prim", default="/World/Robot", help="機器人 prim 路徑")
    parser.add_argument("--host", default="0.0.0.0", help="bridge 監聽介面；容器外部仍由 Docker 限制為 localhost")
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    BRIDGE = IsaacRobotBridge(args.usd, args.robot_prim)
    server = ThreadingHTTPServer((args.host, args.port), BridgeHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"Isaac Sim bridge 已啟動：http://127.0.0.1:{args.port}")
    try:
        while BRIDGE.simulation_app.is_running():
            BRIDGE.tick()
            BRIDGE.simulation_app.update()
            time.sleep(0.01)
    finally:
        server.shutdown()
        BRIDGE.simulation_app.close()


if __name__ == "__main__":
    main()

