// Popup: mở app, gửi lệnh ẩn / hiện / đặt lại cho app Song Ngữ Sub trên máy.
const APP = "http://127.0.0.1:8765";
const DOWNLOAD = "https://github.com/nguyenhuuminhkhai/song-ngu-sub/releases/latest";
const statusEl = document.getElementById("status");
const hintEl = document.getElementById("hint");
const launchBtn = document.getElementById("launch");
const buttons = ["show", "hide", "reset"].map((id) => document.getElementById(id));

function setStatus(ok, text) {
  statusEl.className = ok ? "ok" : "off";
  statusEl.textContent = text;
  buttons.forEach((b) => (b.disabled = !ok));
  launchBtn.hidden = ok;
  if (ok) hintEl.hidden = true;
}

async function refresh() {
  try {
    const info = await (await fetch(APP + "/status")).json();
    setStatus(true, info.visible === false ? "App đang chạy · phụ đề đang ẩn" : "App đang chạy · phụ đề đang hiện");
    return true;
  } catch (e) {
    setStatus(false, "App chưa chạy");
    return false;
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

async function launch() {
  launchBtn.disabled = true;
  statusEl.textContent = "Đang mở app…";
  const resp = await chrome.runtime.sendMessage({ type: "launch" });
  if (resp && resp.ok === false) {
    // host chưa được đăng ký: app chưa từng được chạy trên máy này
    hintEl.hidden = false;
    hintEl.innerHTML =
      'Chưa cài app trên máy. Tải <a href="' + DOWNLOAD + '" target="_blank">Song Ngữ Sub</a>, ' +
      "chạy 1 lần, từ lần sau tiện ích sẽ tự mở app.";
    launchBtn.disabled = false;
    statusEl.textContent = "App chưa chạy";
    return;
  }
  // app cần vài giây để khởi động
  for (let i = 0; i < 10; i++) {
    await new Promise((r) => setTimeout(r, 700));
    if (await refresh()) break;
  }
  launchBtn.disabled = false;
}

launchBtn.addEventListener("click", launch);
buttons.forEach((b) => b.addEventListener("click", () => send(b.id)));
refresh();
