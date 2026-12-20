// Chuyển trạng thái video từ content script sang app overlay trên máy (127.0.0.1:8765).
const ENDPOINT = "http://127.0.0.1:8765/state";

function post(body) {
  fetch(ENDPOINT, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  }).catch(() => {}); // app chưa chạy thì bỏ qua
}

chrome.runtime.onMessage.addListener((msg, sender) => {
  if (msg && msg.type === "state" && sender.tab) {
    post({ ...msg.state, tabId: sender.tab.id });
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
