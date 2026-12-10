@echo off
chcp 65001 >nul
title TraCuuVBPL - Xuat du lieu PostgreSQL (legal_db.dump) de dua len VPS

cd /d "%~dp0"

echo ============================================================================
echo   DANG XUAT VA NEN TOAN BO DU LIEU POSTGRESQL RA FILE legal_db.dump
echo   (Qua trinh nen ~6.3 GB xuong con ~1.5 GB co the mat 2 - 5 phut...)
echo ============================================================================
echo.

docker exec smart_legal_postgres pg_dump -U legal_admin -d legal_db -T workspace_notes -T users -Fc -Z 6 -f /tmp/legal_db.dump
if %ERRORLEVEL% NEQ 0 (
    echo [!] Loi khi chay pg_dump. Hay dam bao Docker va smart_legal_postgres dang bat!
    pause
    exit /b 1
)

docker cp smart_legal_postgres:/tmp/legal_db.dump .\legal_db.dump
docker exec smart_legal_postgres rm -f /tmp/legal_db.dump

echo.
echo ============================================================================
echo   HOAN TAT! Da tao xong file: %CD%\legal_db.dump
echo   Hay copy file nay va file C:\Users\Windows\.cloudflared\6e885f73-d05d-4616-a357-e23ea54b1b17.json len VPS.
echo ============================================================================
pause
