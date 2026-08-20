@echo off
cd /d "%~dp0"
docker compose -f docker-compose.isaac-sim-local.yml stop
echo.
echo Isaac Sim Docker 容器已停止；映像和 volumes 保留。
pause