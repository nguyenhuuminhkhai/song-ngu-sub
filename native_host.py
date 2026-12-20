"""Native Messaging: cho tiện ích Chrome tự bật app Song Ngữ Sub.

- Mỗi lần app khởi động, nó tự đăng ký "native messaging host" với Chrome / Edge / Brave
  (Windows: registry HKCU; macOS / Linux: file JSON trong thư mục cấu hình trình duyệt).
- Khi tiện ích gọi chrome.runtime.sendNativeMessage(), trình duyệt chạy lại chính app này
  với tham số "chrome-extension://<id>/". Ở chế độ đó app không mở giao diện: nó chỉ bật
  bản app thường (tách khỏi trình duyệt) nếu chưa chạy, trả lời tiện ích rồi thoát.
"""
import json
import os
import struct
import subprocess
import sys
import urllib.request

HOST_NAME = "com.songngusub.app"
PORT = 8765

# Tiện ích nào được phép bật app.
# - bản cài bằng "Load unpacked": ID cố định nhờ trường "key" trong extension/manifest.json
# - khi tiện ích được duyệt trên Chrome Web Store: thêm ID của Store vào đây rồi build lại app
EXTENSION_IDS = [
    "eppchkfphfadhipmclobecgngckclkoj",
]

WIN_REG_KEYS = [
    r"Software\Google\Chrome\NativeMessagingHosts",
    r"Software\Microsoft\Edge\NativeMessagingHosts",
    r"Software\BraveSoftware\Brave-Browser\NativeMessagingHosts",
    r"Software\Chromium\NativeMessagingHosts",
]
MAC_BROWSER_DIRS = ["Google/Chrome", "Microsoft Edge", "BraveSoftware/Brave-Browser", "Chromium"]
LINUX_BROWSER_DIRS = ["google-chrome", "microsoft-edge", "BraveSoftware/Brave-Browser", "chromium"]


def data_dir():
    """Thư mục dữ liệu của app theo từng hệ điều hành."""
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    path = os.path.join(base, "SongNguSub")
    os.makedirs(path, exist_ok=True)
    return path


def is_host_invocation(argv):
    return any(a.startswith("chrome-extension://") for a in argv[1:])


def app_running():
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{PORT}/status", timeout=0.5).close()
        return True
    except OSError:
        return False


def frozen():
    return getattr(sys, "frozen", False)


# ---------------------------------------------------------------- đăng ký

def host_command(script):
    """Đường dẫn trình duyệt sẽ chạy. Bản đóng gói: chính file app. Mã nguồn: script bọc."""
    if frozen():
        return sys.executable
    d = data_dir()
    if sys.platform == "win32":
        path = os.path.join(d, "native-host.bat")
        body = f'@echo off\r\n"{sys.executable}" "{script}" %*\r\n'
    else:
        path = os.path.join(d, "native-host.sh")
        body = f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n'
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(body)
    if sys.platform != "win32":
        os.chmod(path, 0o755)
    return path


def host_manifest(path):
    return {
        "name": HOST_NAME,
        "description": "Song Ngữ Sub launcher",
        "path": path,
        "type": "stdio",
        "allowed_origins": [f"chrome-extension://{i}/" for i in EXTENSION_IDS],
    }


def _write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def register(script):
    """Đăng ký (hoặc cập nhật đường dẫn) host với các trình duyệt. Lỗi thì bỏ qua."""
    try:
        manifest = host_manifest(host_command(script))
        if sys.platform == "win32":
            import winreg
            json_path = os.path.join(data_dir(), HOST_NAME + ".json")
            _write_json(json_path, manifest)
            for key in WIN_REG_KEYS:
                winreg.SetValue(winreg.HKEY_CURRENT_USER, key + "\\" + HOST_NAME, winreg.REG_SZ, json_path)
            return
        if sys.platform == "darwin":
            root, browsers = os.path.expanduser("~/Library/Application Support"), MAC_BROWSER_DIRS
        else:
            root = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
            browsers = LINUX_BROWSER_DIRS
        for b in browsers:
            if os.path.isdir(os.path.join(root, b)):     # chỉ trình duyệt đã cài
                _write_json(os.path.join(root, b, "NativeMessagingHosts", HOST_NAME + ".json"), manifest)
    except Exception:  # noqa: BLE001 - không để lỗi đăng ký làm hỏng app
        pass


# ---------------------------------------------------------------- chế độ host

def _std_fds():
    """fd đọc/ghi của ống nối với trình duyệt (kể cả khi app là bản GUI không có console)."""
    if sys.platform == "win32":
        import ctypes
        import msvcrt
        k32 = ctypes.WinDLL("kernel32")
        k32.GetStdHandle.argtypes = [ctypes.c_uint32]
        k32.GetStdHandle.restype = ctypes.c_void_p
        h_in, h_out = k32.GetStdHandle(0xFFFFFFF6), k32.GetStdHandle(0xFFFFFFF5)  # -10, -11
        return (msvcrt.open_osfhandle(h_in, os.O_RDONLY | os.O_BINARY),
                msvcrt.open_osfhandle(h_out, os.O_WRONLY | os.O_BINARY))
    return 0, 1


def _read_exact(fd, n):
    buf = b""
    while len(buf) < n:
        chunk = os.read(fd, n - len(buf))
        if not chunk:
            break
        buf += chunk
    return buf


def launch_app(script):
    """Bật bản app thường, tách hẳn khỏi tiến trình trình duyệt."""
    if frozen():
        if sys.platform == "win32":
            # explorer chạy app như khi bấm đúp: không dính vào tiến trình của Chrome
            subprocess.Popen(["explorer.exe", sys.executable])
            return
        if sys.platform == "darwin":
            exe = os.path.abspath(sys.executable)
            bundle = exe[: exe.find(".app/") + 4] if ".app/" in exe else None
            if bundle:
                subprocess.Popen(["open", bundle])
                return
        cmd = [sys.executable]
    else:
        py = sys.executable
        if sys.platform == "win32":
            pyw = os.path.join(os.path.dirname(py), "pythonw.exe")
            py = pyw if os.path.exists(pyw) else py
        cmd = [py, script]

    devnull = subprocess.DEVNULL
    if sys.platform == "win32":
        detached, new_group, breakaway = 0x8, 0x200, 0x01000000
        try:
            subprocess.Popen(cmd, stdin=devnull, stdout=devnull, stderr=devnull,
                             creationflags=detached | new_group | breakaway)
        except OSError:      # job của trình duyệt không cho tách -> chạy bình thường
            subprocess.Popen(cmd, stdin=devnull, stdout=devnull, stderr=devnull,
                             creationflags=detached | new_group)
    else:
        subprocess.Popen(cmd, stdin=devnull, stdout=devnull, stderr=devnull, start_new_session=True)


def run_host(script):
    fd_in = fd_out = None
    try:
        fd_in, fd_out = _std_fds()
        n = struct.unpack("<I", _read_exact(fd_in, 4))[0]
        _read_exact(fd_in, n)              # nội dung lệnh không quan trọng: chỉ có "launch"
    except Exception:  # noqa: BLE001
        pass
    started = False
    if not app_running():
        launch_app(script)
        started = True
    try:
        data = json.dumps({"ok": True, "started": started}).encode("utf-8")
        os.write(fd_out, struct.pack("<I", len(data)) + data)
    except Exception:  # noqa: BLE001
        pass
