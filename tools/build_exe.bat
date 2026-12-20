@echo off
rem Đóng gói app thành dist\SongNguSub.exe (một file, không cần cài Python)
cd /d "%~dp0.."
python -m pip install -q pyinstaller -r requirements.txt
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name SongNguSub ^
  --icon icons\app.ico ^
  --add-data "icons\app.png;icons" ^
  --exclude-module tkinter ^
  overlay.py
