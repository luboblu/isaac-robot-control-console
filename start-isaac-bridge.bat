@echo off
cd /d "%~dp0"
docker compose -f docker-compose.isaac-sim-local.yml up -d
timeout /t 8 /nobreak >nul
docker exec isaac-lab-ex-local bash -lc "if ! pgrep -f 'isaac_sim/bridge_server.py' > /dev/null; then nohup /root/isaacsim/python.sh /workspace/isaac-robot-control-console/isaac_sim/bridge_server.py --host 0.0.0.0 --port 8766 > /tmp/isaac-bridge.log 2>&1 < /dev/null & fi"
echo.
echo Isaac Sim bridge 啟動指令已送出。
echo 3D 入口：http://127.0.0.1:16080/vnc.html
echo bridge API：http://127.0.0.1:8766/health
pause