# Song Ngữ Sub: phụ đề song ngữ nổi trên màn hình

Phụ đề luôn nằm trên cùng màn hình, kể cả khi thu nhỏ hoặc che Chrome.
- Dòng trên: ngôn ngữ gốc của video (video tiếng Anh thì là tiếng Anh, tiếng Nhật thì là tiếng Nhật...)
- Dòng dưới: tiếng Việt (lấy từ phụ đề Việt có sẵn, nếu không có thì dịch tự động)

## Cài đặt (làm 1 lần)

1. Cài thư viện Python:
   ```
   python -m pip install -r requirements.txt
   ```
2. Cài tiện ích Chrome/Edge:
   - Mở `chrome://extensions` (Edge: `edge://extensions`)
   - Bật **Developer mode**
   - Bấm **Load unpacked** rồi chọn thư mục `extension`

## Sử dụng

1. Chạy `run.bat` (hoặc `python overlay.py`). Biểu tượng **Song Ngữ Sub** (ô tím-xanh có 2 vạch) sẽ xuất hiện ở khay hệ thống.
2. Mở video YouTube trên Chrome. Phụ đề tự hiện.

| Thao tác trên khung phụ đề | Tác dụng |
|---|---|
| Kéo chuột trái | Di chuyển |
| Kéo mép trái/phải | Đổi độ rộng |
| Kéo mép trên/dưới | Đổi chiều cao (chữ to nhỏ theo) |
| Lăn chuột | Phóng to/thu nhỏ cả 2 dòng |
| Ctrl + lăn | Chỉ dòng gốc |
| Shift + lăn | Chỉ dòng tiếng Việt |
| Chuột phải | Menu: khoá vị trí, màu chữ, nền, đồng bộ, ẩn dòng... |

**Khoá vị trí**: chuột trái click xuyên qua phụ đề xuống cửa sổ bên dưới, chuột phải vào phụ đề vẫn mở menu (để mở khoá). Cũng có thể mở khoá từ icon ở khay hệ thống.

Cài đặt được lưu vào `config.json`.

## Lưu ý
- Video phải có phụ đề (kể cả phụ đề tự động) thì mới hiện được.
- Nếu phụ đề lệch giờ, chỉnh ở menu **Đồng bộ**.
- Muốn đổi ngôn ngữ dịch, sửa `"target_lang"` trong `config.json` (vd. `"ja"`, `"ko"`).

## Đăng lên Chrome Web Store
- `python tools/make_icons.py`: vẽ lại icon
- `python tools/build_store.py`: tạo file zip + ảnh minh hoạ trong `store/`
- Nội dung cần điền trên trang dashboard: `store/STORE_LISTING.md`, chính sách quyền riêng tư: `store/PRIVACY.md`

## Bản .exe (không cần Python)
- Build: chạy `tools\build_exe.bat`, kết quả là `dist\SongNguSub.exe` (một file, ~38 MB).
- Người dùng chỉ cần tải `SongNguSub.exe`, bấm đúp để chạy, rồi cài tiện ích từ Chrome Web Store.
- Bản .exe lưu cài đặt ở `%APPDATA%\SongNguSub\config.json`.
