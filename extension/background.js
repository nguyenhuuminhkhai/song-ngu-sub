// Chuyển trạng thái video từ content script sang app overlay trên máy (127.0.0.1:8765),
// và tự bật app qua Native Messaging khi app chưa chạy.
const ENDPOINT = "http://127.0.0.1:8765/state";
const NATIVE_HOST = "com.songngusub.app";

// Mỗi video trong mỗi tab chỉ tự bật app 1 lần: nếu người dùng chủ động tắt app
// thì không bật lại cho tới khi họ mở video khác (hoặc bấm "Mở app" trong popup).
const autoLaunched = new Set();

function launchApp() {
  return new Promise((resolve) => {
    chrome.runtime.sendNativeMessage(NATIVE_HOST, { action: "launch" }, (resp) => {
      const err = chrome.runtime.lastError;
      resolve(err ? { ok: false, error: err.message } : resp || { ok: true });
    });
  });
}

function post(body) {
  fetch(ENDPOINT, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  }).catch(() => {
    // app chưa chạy
    if (!body.videoId || body.closed) return;
    const key = body.tabId + ":" + body.videoId;
    if (autoLaunched.has(key)) return;
    autoLaunched.add(key);
    launchApp();
  });
}

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg && msg.type === "state" && sender.tab) {
    post({ ...msg.state, tabId: sender.tab.id });
  } else if (msg && msg.type === "launch") {
    launchApp().then(sendResponse); // từ nút "Mở app" trong popup
    return true;
  }
});

chrome.tabs.onRemoved.addListener((tabId) => post({ tabId, closed: true }));

// Khi tiện ích được cài / cập nhật / tải lại, script trong các tab YouTube đang mở bị ngắt kết nối.
// Nạp lại script vào các tab đó để người dùng không phải F5.
chrome.runtime.onInstalled.addListener(async () => {
  const tabs = await chrome.tabs.query({ url: ["https://www.youtube.com/*", "https://m.youtube.com/*"] });
  for (const tab of tabs) {
    chrome.scripting
      .executeScript({ target: { tabId: tab.id }, files: ["content.js"] })
      .catch(() => {}); // tab đang ngủ / bị trình duyệt giải phóng
  }
});
