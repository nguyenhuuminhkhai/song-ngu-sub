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
