@echo off
cd /d "%~dp0"
docker compose -f docker-compose.isaac-sim-local.yml up -d
echo.
echo Isaac Sim Docker 容器已啟動（只開放本機）。
echo 下一步請雙擊 start-isaac-bridge.bat
echo noVNC：http://127.0.0.1:16080/vnc.html
pause