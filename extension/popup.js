// Popup: gửi lệnh ẩn / hiện / đặt lại cho app Song Ngữ Sub trên máy.
const APP = "http://127.0.0.1:8765";
const statusEl = document.getElementById("status");
const buttons = ["show", "hide", "reset"].map((id) => document.getElementById(id));

function setStatus(ok, text) {
  statusEl.className = ok ? "ok" : "off";
  statusEl.textContent = text;
  buttons.forEach((b) => (b.disabled = !ok));
}

async function refresh() {
  try {
    const info = await (await fetch(APP + "/status")).json();
    setStatus(true, info.visible === false ? "App đang chạy · phụ đề đang ẩn" : "App đang chạy · phụ đề đang hiện");
  } catch (e) {
    setStatus(false, "Chưa thấy app. Hãy mở SongNguSub.exe");
  }
}

async function send(action) {
  try {
    await fetch(APP + "/cmd", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action }),
    });
  } catch (e) {
    // app tắt giữa chừng
  }
  setTimeout(refresh, 200);
}

buttons.forEach((b) => b.addEventListener("click", () => send(b.id)));
refresh();
