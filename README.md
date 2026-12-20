# Song Ngữ Sub: phụ đề song ngữ nổi trên màn hình

Phụ đề luôn nằm trên cùng màn hình, kể cả khi thu nhỏ hoặc che Chrome.
- Dòng trên: ngôn ngữ gốc của video (video tiếng Anh thì là tiếng Anh, tiếng Nhật thì là tiếng Nhật...)
- Dòng dưới: tiếng Việt (lấy từ phụ đề Việt có sẵn, nếu không có thì dịch tự động)

Gồm 2 phần: **tiện ích trình duyệt** (Chrome / Edge / Brave) và **app** trên máy (Windows / macOS).
App chỉ cần chạy **1 lần** sau khi cài; từ đó tiện ích tự bật app mỗi khi bạn mở video YouTube.

## Cài đặt

Tải ở [Releases](https://github.com/nguyenhuuminhkhai/song-ngu-sub/releases/latest):

**Windows**
1. Tải `SongNguSub.exe`, đặt vào thư mục cố định (vd. `C:\Users\<bạn>\Apps\`), bấm đúp chạy 1 lần.
   Nếu Windows hiện SmartScreen: **More info** → **Run anyway**.

**macOS**
1. Tải `SongNguSub-mac-arm64.dmg` (máy chip Apple M) hoặc `SongNguSub-mac-x86_64.dmg` (máy Intel).
2. Mở file dmg, kéo **SongNguSub** vào **Applications**.
3. Mở app từ Applications. Lần đầu macOS sẽ chặn vì app chưa được Apple ký:
   vào **System Settings → Privacy & Security**, bấm **Open Anyway**.
   App nằm trên thanh menu (góc trên bên phải), không hiện ở Dock.

**Tiện ích** (cả 2 hệ điều hành)
1. Tải `song-ngu-sub-<phiên bản>.zip`, giải nén ra một thư mục.
2. Mở `chrome://extensions` (Edge: `edge://extensions`), bật **Developer mode**,
   bấm **Load unpacked** và chọn thư mục vừa giải nén.

Xong. Mở video YouTube có phụ đề: app tự bật và phụ đề hiện sau vài giây.
Nếu app bị tắt, bấm icon Song Ngữ Sub trên thanh công cụ trình duyệt → **Mở app Song Ngữ Sub**.

## Sử dụng

| Thao tác trên khung phụ đề | Tác dụng |
|---|---|
| Kéo chuột trái | Di chuyển |
| Kéo mép trái/phải | Đổi độ rộng |
| Kéo mép trên/dưới | Đặt chiều cao cố định (kéo thấp hơn chữ thì chữ tự thu nhỏ) |
| Lăn chuột | Phóng to/thu nhỏ cả 2 dòng |
| Ctrl + lăn (macOS: Cmd + lăn) | Chỉ dòng gốc |
| Shift + lăn | Chỉ dòng tiếng Việt |
| Chuột phải | Menu: khoá vị trí, cỡ chữ, màu chữ, nền, đồng bộ, ẩn dòng... |

**Khoá vị trí**: click xuyên qua phụ đề xuống cửa sổ bên dưới.
- Windows: chuột phải vào phụ đề vẫn mở menu để mở khoá.
- macOS: mở khoá từ icon trên thanh menu.

**Popup tiện ích**: mở app, hiện phụ đề (đưa lên trên cùng), ẩn phụ đề, đặt lại vị trí & cỡ chữ.

**Taskbar Windows 11** luôn nằm trên mọi cửa sổ, nên phụ đề được giữ ngay phía trên taskbar.
Muốn phụ đề xuống tận đáy màn hình: bật **Automatically hide the taskbar** trong Taskbar settings.

Cài đặt được lưu ở `%APPDATA%\SongNguSub\config.json` (Windows) hoặc
`~/Library/Application Support/SongNguSub/config.json` (macOS).

## Lưu ý
- Video phải có phụ đề (kể cả phụ đề tự động) thì mới hiện được.
- Nếu phụ đề lệch giờ, chỉnh ở menu **Đồng bộ**.
- Muốn đổi ngôn ngữ dịch, sửa `"target_lang"` trong `config.json` (vd. `"ja"`, `"ko"`).
- Nếu di chuyển file app sang chỗ khác, chạy lại nó 1 lần để tiện ích biết đường dẫn mới.

## Cách tiện ích tự bật app (Native Messaging)
- Mỗi lần chạy, app đăng ký host `com.songngusub.app` với Chrome / Edge / Brave
  (Windows: registry `HKCU\Software\...\NativeMessagingHosts`; macOS: `~/Library/Application Support/<trình duyệt>/NativeMessagingHosts/`).
- Chỉ tiện ích có ID nằm trong `EXTENSION_IDS` (file `native_host.py`) mới được bật app.
  Bản Load unpacked có ID cố định `eppchkfphfadhipmclobecgngckclkoj` nhờ trường `"key"` trong `extension/manifest.json`.
  **Khi tiện ích được duyệt trên Chrome Web Store, thêm ID của Store vào `EXTENSION_IDS` rồi phát hành bản app mới.**

## Phát triển

Chạy từ mã nguồn:
```
python -m pip install -r requirements.txt
python overlay.py        # Windows: hoặc run.bat
```

Build:
- Windows: `tools\build_exe.bat` → `dist\SongNguSub.exe`
- macOS (trên máy Mac): `bash tools/build_mac.sh` → `dist/SongNguSub.app` + `dist/SongNguSub-mac-<arch>.dmg`
- Tiện ích + ảnh cho Store: `python tools/build_store.py` → `store/`
- Icon: `python tools/make_icons.py`

**Tự động**: mỗi khi publish một Release trên GitHub, workflow `.github/workflows/release.yml`
build `SongNguSub.exe`, 2 file dmg cho macOS và zip tiện ích rồi đính kèm vào Release đó.

## Đăng lên Chrome Web Store
- Nộp file `store/song-ngu-sub-<phiên bản>-store.zip` (đã bỏ trường `"key"`).
- Nội dung cần điền: `store/STORE_LISTING.md`; chính sách quyền riêng tư: `store/PRIVACY.md`.
