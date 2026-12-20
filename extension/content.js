// Đọc videoId + thời gian phát hiện tại của YouTube và gửi cho background.
(function () {
  function getVideoId() {
    const url = new URL(location.href);
    const v = url.searchParams.get("v");
    if (v) return v;
    const m = location.pathname.match(/^\/(?:shorts|live)\/([\w-]{11})/);
    return m ? m[1] : null;
  }

  function getVideo() {
    const vids = Array.from(document.querySelectorAll("video"));
    if (!vids.length) return null;
    return (
      vids.find((v) => !v.paused) ||
      document.querySelector("#movie_player video") ||
      vids[0]
    );
  }

  let lastSent = 0;
  let timer = null;

  function send() {
    lastSent = Date.now();
    const video = getVideo();
    const player = document.querySelector("#movie_player");
    const state = {
      videoId: getVideoId(),
      time: video ? video.currentTime : 0,
      paused: video ? video.paused : true,
      rate: video ? video.playbackRate : 1,
      ad: !!(player && player.classList.contains("ad-showing")),
    };
    try {
      chrome.runtime.sendMessage({ type: "state", state });
    } catch (e) {
      // extension vừa được reload -> script cũ mất kết nối; bản mới sẽ được nạp lại vào tab
      stop();
    }
  }

  // timeupdate do trình phát video bắn (~4 lần/giây), không bị Chrome làm chậm khi tab ẩn
  // như setInterval, nên vẫn đồng bộ đúng khi thu nhỏ trình duyệt.
  function onTimeUpdate() {
    if (Date.now() - lastSent >= 400) send();
  }

  const events = ["play", "pause", "seeked", "ratechange", "loadedmetadata"];

  function stop() {
    clearInterval(timer);
    document.removeEventListener("timeupdate", onTimeUpdate, true);
    events.forEach((ev) => document.removeEventListener(ev, send, true));
    window.removeEventListener("yt-navigate-finish", send);
  }

  timer = setInterval(send, 1000); // khi tạm dừng / ngoài trang xem video
  document.addEventListener("timeupdate", onTimeUpdate, true);
  // Sự kiện media không nổi bọt, nên bắt ở pha capture để gửi ngay khi tua/dừng/phát.
  events.forEach((ev) => document.addEventListener(ev, send, true));
  window.addEventListener("yt-navigate-finish", send);
  send();
})();
