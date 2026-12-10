@echo off
chcp 65001 >nul
title TraCuuVBPL - Khoi dong Toan bo He thong & Web (tracuuvbpl.id.vn)

echo ============================================================================
echo   KHOI DONG TRACUUVBPL (SmartLegal VN) - 1 CLICK CHAY WEB + TU NAP DATA
echo   Website cong khai: https://tracuuvbpl.id.vn
echo ============================================================================
echo.

cd /d "%~dp0"

REM 1. Kiem tra & tu dong bat Docker Desktop
docker info >nul 2>&1
if %ERRORLEVEL% EQU 0 goto docker_ready

echo [1/3] Dang mo Docker Desktop, vui long doi khoang 20-30 giay...
if exist "C:\Program Files\Docker\Docker\Docker Desktop.exe" (
    start "" "C:\Program Files\Docker\Docker\Docker Desktop.exe"
)

:wait_docker
timeout /t 4 /nobreak >nul
docker info >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo       ...Dang doi Docker Engine khoi dong xong...
    goto wait_docker
)

:docker_ready
echo [1/3] Dang bat PostgreSQL (pgvector)...
docker compose up -d >nul

REM 2. Bat Backend FastAPI (Port 8000 - Phuc vu luon Giao dien Web + Tu dong nap du lieu)
netstat -ano | findstr ":8000 " | findstr "LISTENING" >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo [2/3] Backend FastAPI (Port 8000) dang chay san.
) else (
    echo [2/3] Dang khoi dong Backend FastAPI (Port 8000 - Tu dong nap du lieu)...
    pushd backend
    start "TraCuuVBPL Backend (Port 8000)" /min cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000"
    popd
    timeout /t 4 /nobreak >nul
)

REM 3. Bat Cloudflare Tunnel co dinh cho tracuuvbpl.id.vn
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
    echo [!] Chua tim thay cloudflared. Hay cai dat bang: winget install --id Cloudflare.cloudflared
    pause
    exit /b 1
)

tasklist /FI "IMAGENAME eq cloudflared.exe" 2>nul | find /I "cloudflared.exe" >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo [3/3] Cloudflare Tunnel (tracuuvbpl.id.vn) dang chay san.
) else (
    echo [3/3] Dang mo Cloudflare Tunnel co dinh: https://tracuuvbpl.id.vn ...
    start "TraCuuVBPL Tunnel (tracuuvbpl.id.vn)" /min cmd /k ""%CF_BIN%" tunnel run --url http://localhost:8000 tracuuvbpl"
    timeout /t 4 /nobreak >nul
)

echo.
echo ============================================================================
echo   HOAN TAT!
echo   - Web cong khai: https://tracuuvbpl.id.vn
echo   - Web noi bo:    http://localhost:8000
echo   (2 cua so Backend va Tunnel da thu nho xuong thanh Taskbar)
echo ============================================================================

if /I NOT "%~1"=="--silent" (
    start "" "https://tracuuvbpl.id.vn"
    timeout /t 4 /nobreak >nul
)
