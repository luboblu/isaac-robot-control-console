const statusLabels = {
  idle: "閒置",
  moving: "移動中",
  stopped: "已停止",
  docking: "前往充電",
  charging: "充電中",
  error: "錯誤",
};

const commandLabels = {
  start: "開始移動",
  stop: "停止",
  dock: "回充電站",
  reset: "重設",
  set_target: "設定目的地",
  arrived: "抵達目的地",
  dock_arrived: "抵達充電站",
  charge_complete: "充電完成",
  low_battery: "低電量",
  system: "系統",
};

const robotMarker = document.querySelector("#robot-marker");
const targetMarker = document.querySelector("#target-marker");
const warehouseMap = document.querySelector("#warehouse-map");
const toast = document.querySelector("#toast");
let toastTimer;
let latestRobot = null;

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

async function requestJSON(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
  });
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.message || "API 請求失敗");
  return payload;
}

function setConnection(online) {
  const pill = document.querySelector("#connection-pill");
  const label = document.querySelector("#connection-text");
  pill.classList.toggle("offline", !online);
  label.textContent = online ? "本機 API 已連線" : "API 未連線";
}

function renderSimulator(payload) {
  const footer = document.querySelector(".footer-note");
  const simulator = payload.simulator || { mode: "mock", connected: true };
  const modeLabel = simulator.mode === "isaac" ? "Isaac Sim" : "Mock";
  const connectionLabel = simulator.connected ? "已連線" : "未連線";
  footer.textContent = "本機模式 · API：127.0.0.1:8765 · 模擬器：" + modeLabel + "（" + connectionLabel + "）";
}

function showToast(message, isError = false) {
  toast.textContent = message;
  toast.style.borderColor = isError ? "rgba(255, 126, 134, 0.5)" : "rgba(101, 230, 165, 0.35)";
  toast.style.background = isError ? "#351d27" : "#102b2b";
  toast.classList.add("visible");
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => toast.classList.remove("visible"), 2600);
}

function percentPosition(x, y) {
  return { left: `${Math.max(0, Math.min(100, x))}%`, bottom: `${Math.max(0, Math.min(100, (y / 60) * 100))}%` };
}

function renderRobot(robot) {
  latestRobot = robot;
  const robotPosition = percentPosition(robot.x, robot.y);
  robotMarker.style.left = robotPosition.left;
  robotMarker.style.bottom = robotPosition.bottom;

  const badge = document.querySelector("#status-badge");
  badge.textContent = statusLabels[robot.status] || robot.status;
  badge.className = `status-badge ${robot.status}`;
  document.querySelector("#robot-name").textContent = robot.name;
  document.querySelector("#battery-value").textContent = `${Math.round(robot.battery)}%`;
  document.querySelector("#battery-fill").style.width = `${robot.battery}%`;
  document.querySelector("#position-value").textContent = `X ${robot.x.toFixed(1)} / Y ${robot.y.toFixed(1)}`;
  document.querySelector("#speed-value").textContent = `${robot.status === "moving" || robot.status === "docking" ? robot.speed.toFixed(1) : "0.0"} u/s`;
  document.querySelector("#message-box").textContent = robot.message;

  if (robot.target) {
    const targetPosition = percentPosition(robot.target.x, robot.target.y);
    targetMarker.style.left = targetPosition.left;
    targetMarker.style.bottom = targetPosition.bottom;
    targetMarker.classList.remove("hidden");
  } else {
    targetMarker.classList.add("hidden");
  }

  const moving = ["moving", "docking"].includes(robot.status);
  document.querySelector('[data-command="start"]').disabled = moving || ["charging", "error"].includes(robot.status);
  document.querySelector('[data-command="stop"]').disabled = !moving;
  document.querySelector('[data-command="dock"]').disabled = robot.status === "charging" || robot.status === "docking";
}

function renderLogs(logs) {
  const body = document.querySelector("#log-body");
  if (!logs.length) {
    body.innerHTML = '<tr><td colspan="4" class="empty-state">目前沒有活動紀錄</td></tr>';
    return;
  }
  body.innerHTML = logs.map((log) => `
    <tr>
      <td>${escapeHtml(new Date(log.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }))}</td>
      <td>${escapeHtml(commandLabels[log.command] || log.command)}</td>
      <td><span class="result ${log.success ? "success" : "fail"}">${log.success ? "成功" : "未執行"}</span></td>
      <td>${escapeHtml(log.message)}</td>
    </tr>`).join("");
}

async function refresh() {
  try {
    const [status, logData] = await Promise.all([requestJSON("/api/status"), requestJSON("/api/logs?limit=12")]);
    renderRobot(status.robot);
    renderSimulator(status);
    renderLogs(logData.logs);
    setConnection(true);
  } catch (error) {
    setConnection(false);
    console.error(error);
  }
}

async function sendCommand(command) {
  try {
    const response = await requestJSON("/api/command", { method: "POST", body: JSON.stringify({ command }) });
    renderRobot(response.state.robot);
    showToast(response.message);
    await refresh();
  } catch (error) {
    showToast(error.message, true);
    await refresh();
  }
}

warehouseMap.addEventListener("click", async (event) => {
  const rect = warehouseMap.getBoundingClientRect();
  const x = ((event.clientX - rect.left) / rect.width) * 100;
  const y = ((rect.bottom - event.clientY) / rect.height) * 60;
  try {
    const response = await requestJSON("/api/target", { method: "POST", body: JSON.stringify({ x, y }) });
    renderRobot(response.state.robot);
    showToast("目的地已設定，按下開始移動");
    await refresh();
  } catch (error) {
    showToast(error.message, true);
  }
});

document.querySelectorAll("[data-command]").forEach((button) => {
  button.addEventListener("click", () => sendCommand(button.dataset.command));
});

refresh();
window.setInterval(refresh, 1000);

