@echo off
chcp 65001 >nul
title SmartLegal VN (tracuuvbpl) - Mo Web ra Internet qua Cloudflare Tunnel

echo ============================================================================
echo   MO WEB SMARTLEGAL VN RA INTERNET QUA CLOUDFLARE TUNNEL (MIEN PHI)
echo ============================================================================
echo.

set "CF_BIN="
where cloudflared >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    set "CF_BIN=cloudflared"
) else if exist "C:\Program Files (x86)\cloudflared\cloudflared.exe" (
    set "CF_BIN=C:\Program Files (x86)\cloudflared\cloudflared.exe"
) else if exist "C:\Program Files\cloudflared\cloudflared.exe" (
    set "CF_BIN=C:\Program Files\cloudflared\cloudflared.exe"
)

if "%CF_BIN%"=="" (
    echo [!] Chua tim thay cloudflared tren may.
    echo     Dang cai dat tu dong bang winget...
    winget install --id Cloudflare.cloudflared --accept-package-agreements --accept-source-agreements
    echo.
    echo [i] Sau khi cai xong, hay dong cua so nay va chay lai start_tunnel.bat!
    pause
    exit /b 1
)

echo [i] Dam bao ban da chay start_platform.bat (Backend Port 8000 dang bat).
echo [i] Dang khoi tao duong dan HTTPS cong khai tro ve http://localhost:8000 ...
echo [i] Doi vai giay de hien link dang: https://xxxx-xxxx.trycloudflare.com
echo     (Giu cua so nay mo trong suot thoi gian chia se web)
echo.

"%CF_BIN%" tunnel --url http://localhost:8000
pause
