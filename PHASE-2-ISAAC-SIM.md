# 第二階段：接入 Isaac Sim

## 狀態

已完成最小可用的 Isaac Sim 串接：

- 使用 Docker 執行 Isaac Sim 6.0.1 runtime。
- 以 localhost-only port 8766 提供 bridge。
- 控制台後端可透過 SIMULATOR_MODE=isaac 切換到 IsaacSimAdapter。
- 沒有提供 USD 時，bridge 會建立簡單的地面、機器人和障礙物示範場景。
- 已驗證健康檢查、狀態讀取、設定目的地、開始移動和停止。
- 已加入示範障礙物的 2D 碰撞阻擋，碰撞前會停止並進入 error。
- Mock 模式仍然保留，方便沒有啟動 Isaac Sim 時開發前端。

## 目前資料流

瀏覽器 → 本機控制台 API 8765 → IsaacSimAdapter → localhost bridge 8766 → Docker 裡的 Isaac Sim。

## 尚未包含

- 真實機器人資產或 USD/URDF 匯入。
- 真實輪式機器人的物理控制器。
- 相機、LiDAR 和 ROS 2 topic。
- 多機器人和路徑規劃。

下一階段再把 /World/Robot 示範方塊替換成實際機器人，並把 tick() 的簡單平移邏輯換成 Isaac Sim 的輪式機器人控制器。