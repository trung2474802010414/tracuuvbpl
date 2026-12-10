@echo off
REM ==========================================================================
REM  Tác vụ nạp dữ liệu pháp luật tự động (chạy 1 lần rồi thoát).
REM  Dùng cho Windows Task Scheduler gọi định kỳ (ví dụ mỗi 30 phút).
REM  Log ghi vào backend\logs\auto_ingest.log
REM ==========================================================================

REM Chuyển về thư mục backend (thư mục cha của scripts\) - không hardcode đường dẫn tiếng Việt
cd /d "%~dp0.."

if not exist logs mkdir logs

echo ================================================== >> logs\auto_ingest.log
echo [%date% %time%] Bat dau chu ky nap du lieu tu dong >> logs\auto_ingest.log

REM Đảm bảo container PostgreSQL đang chạy (không lỗi nếu đã chạy sẵn)
pushd ..
docker compose up -d >> backend\logs\auto_ingest.log 2>&1
popd

REM Chờ PostgreSQL sẵn sàng nhận kết nối
timeout /t 10 /nobreak >nul

".venv\Scripts\python.exe" -m scripts.auto_ingest --source vbpl --max-docs 5 >> logs\auto_ingest.log 2>&1

echo [%date% %time%] Ket thuc chu ky (exit code %ERRORLEVEL%) >> logs\auto_ingest.log
