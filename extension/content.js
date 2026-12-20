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

  function send() {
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
      // extension vừa được reload -> content script cũ mất kết nối
      clearInterval(timer);
    }
  }

  const timer = setInterval(send, 500);
  // Sự kiện media không nổi bọt, nên bắt ở pha capture để gửi ngay khi tua/dừng/phát.
  ["play", "pause", "seeked", "ratechange", "loadedmetadata"].forEach((ev) =>
    document.addEventListener(ev, send, true)
  );
  window.addEventListener("yt-navigate-finish", send);
  send();
})();
