# Nội dung điền vào Chrome Web Store Developer Dashboard

## Package
Tải lên: `song-ngu-sub-<phiên bản>-store.zip` (bản đã bỏ trường "key"; KHÔNG nộp bản zip không có chữ -store)

Sau khi được duyệt: lấy ID của tiện ích trên Store, thêm vào `EXTENSION_IDS` trong `native_host.py`, build và phát hành bản app mới để tiện ích bản Store cũng tự bật được app.

## Store listing

**Tên** (lấy từ manifest): Song Ngữ Sub

**Mô tả ngắn** (lấy từ manifest):
Phụ đề song ngữ (gốc + tiếng Việt) nổi trên màn hình, luôn hiện kể cả khi thu nhỏ trình duyệt. Cần app Song Ngữ Sub trên máy.

**Mô tả chi tiết:**
```
Song Ngữ Sub hiển thị phụ đề video thành 2 dòng nổi trên màn hình máy tính:
• Dòng trên: ngôn ngữ gốc của video (video tiếng Anh thì hiện tiếng Anh, tiếng Nhật thì hiện tiếng Nhật...)
• Dòng dưới: tiếng Việt

Khung phụ đề luôn nằm trên cùng màn hình: bạn có thể thu nhỏ trình duyệt, làm việc ở cửa sổ khác mà vẫn đọc được phụ đề.

Tuỳ chỉnh:
• Kéo để di chuyển, kéo mép để đổi độ rộng/chiều cao
• Lăn chuột để đổi cỡ chữ từng dòng
• Đổi màu chữ, độ đậm của nền, ẩn từng dòng
• Chỉnh lệch thời gian ±0.5 giây
• Khoá vị trí để chuột click xuyên qua

QUAN TRỌNG: tiện ích này chỉ gửi thời điểm đang phát của video sang app "Song Ngữ Sub" chạy trên máy bạn (Windows). Bạn cần tải và chạy app trước:
https://github.com/nguyenhuuminhkhai/song-ngu-sub/releases/latest

Quyền riêng tư: tiện ích không thu thập, không lưu và không gửi dữ liệu của bạn đi đâu ngoài máy của chính bạn (địa chỉ 127.0.0.1).
```

**Danh mục:** Accessibility (hoặc Productivity / Tools)
**Ngôn ngữ:** Tiếng Việt

**Hình ảnh:**
- Icon 128×128: `../extension/icons/icon128.png`
- Ảnh chụp màn hình (1280×800): `screenshot-1280x800.png`
- Ảnh quảng bá nhỏ (440×280): `promo-440x280.png`

## Privacy practices (tab "Privacy")

**Single purpose (mục đích duy nhất):**
Gửi mã video và thời điểm đang phát của video YouTube sang app phụ đề chạy trên máy người dùng, để app hiển thị phụ đề song ngữ nổi trên màn hình.

**Giải thích quyền:**
- *Host permission `http://127.0.0.1:8765/*`*: gửi thời điểm phát video tới app phụ đề chạy trên chính máy người dùng. Không có máy chủ bên ngoài nào.
- *Content script trên youtube.com*: đọc mã video, thời gian phát, trạng thái tạm dừng, tốc độ phát và trạng thái quảng cáo của trình phát video để đồng bộ phụ đề.
- *Permission `scripting` + host permission youtube.com*: khi tiện ích được cài hoặc cập nhật, nạp lại script vào các tab YouTube đang mở để phụ đề tiếp tục chạy mà người dùng không phải tải lại trang.
- *Permission `nativeMessaging`*: tự khởi động app Song Ngữ Sub đã được người dùng cài trên máy khi họ mở video YouTube, để họ không phải tự bật app. Tiện ích chỉ gửi đúng một lệnh "launch", không trao đổi dữ liệu nào khác.

**Remote code:** No, I am not using remote code.

**Data usage:** không đánh dấu loại dữ liệu nào (tiện ích không thu thập dữ liệu người dùng). Tích cả 3 cam kết:
- I do not sell or transfer user data to third parties…
- I do not use or transfer user data for purposes unrelated to my item's single purpose
- I do not use or transfer user data to determine creditworthiness…

**Privacy policy URL:** dán link công khai tới nội dung `PRIVACY.md` (vd. trang GitHub, Google Sites hoặc Google Docs chia sẻ công khai).
