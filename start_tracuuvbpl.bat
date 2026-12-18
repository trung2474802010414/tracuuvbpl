@echo off
cd /d "%~dp0"
chcp 65001 >nul
title TraCuuVBPL - Khoi dong Web va Tu dong Nap Du lieu

echo ============================================================================
echo   KHOI DONG TRACUUVBPL - SMARTLEGAL VN
echo   Website cong khai: https://tracuuvbpl.id.vn
echo   Website noi bo:    http://localhost:8000
echo ============================================================================
echo.

REM 1. Kiem tra va tu dong bat Docker Desktop
docker info >nul 2>&1
if %ERRORLEVEL% EQU 0 goto docker_ready

echo [1/3] Dang mo Docker Desktop, vui long doi 20-30 giay...
if exist "C:\Program Files\Docker\Docker\Docker Desktop.exe" start "" "C:\Program Files\Docker\Docker\Docker Desktop.exe"

:wait_docker
ping -n 5 127.0.0.1 >nul
docker info >nul 2>&1
if %ERRORLEVEL% EQU 0 goto docker_ready
echo       ...Dang doi Docker Engine san sang...
goto wait_docker

:docker_ready
echo [1/3] Dang bat PostgreSQL pgvector...
docker compose up -d postgres >nul 2>&1

:wait_pg
docker exec smart_legal_postgres pg_isready -U legal_admin -d legal_db >nul 2>&1
if %ERRORLEVEL% EQU 0 goto pg_ready
ping -n 3 127.0.0.1 >nul
goto wait_pg

:pg_ready
REM 2. Bat Backend FastAPI tren Port 8000
netstat -ano | findstr ":8000 " | findstr "LISTENING" >nul 2>&1
if %ERRORLEVEL% EQU 0 goto backend_already_up

echo [2/3] Dang khoi dong Backend FastAPI va Bo tu dong nap du lieu...
pushd backend
start "TraCuuVBPL Backend" /min ".venv\Scripts\python.exe" -m uvicorn app.main:app --host 0.0.0.0 --port 8000
popd

set /a WAIT_COUNT=0
:wait_backend
netstat -ano | findstr ":8000 " | findstr "LISTENING" >nul 2>&1
if %ERRORLEVEL% EQU 0 goto backend_ready
set /a WAIT_COUNT+=1
if %WAIT_COUNT% GEQ 20 goto backend_ready
ping -n 3 127.0.0.1 >nul
goto wait_backend

:backend_already_up
echo [2/3] Backend FastAPI tren Port 8000 dang chay san.

:backend_ready
REM 3. Bat Cloudflare Tunnel co dinh cho tracuuvbpl.id.vn
set "CF_BIN="
where cloudflared >nul 2>&1
if %ERRORLEVEL% EQU 0 set "CF_BIN=cloudflared"
if not "%CF_BIN%"=="" goto cf_found
if exist "C:\Program Files (x86)\cloudflared\cloudflared.exe" set "CF_BIN=C:\Program Files (x86)\cloudflared\cloudflared.exe"
if not "%CF_BIN%"=="" goto cf_found
if exist "C:\Program Files\cloudflared\cloudflared.exe" set "CF_BIN=C:\Program Files\cloudflared\cloudflared.exe"
if not "%CF_BIN%"=="" goto cf_found

echo [!] Chua tim thay cloudflared tren may!
pause
exit /b 1

:cf_found
tasklist /FI "IMAGENAME eq cloudflared.exe" 2>nul | find /I "cloudflared.exe" >nul 2>&1
if %ERRORLEVEL% EQU 0 goto tunnel_already_up

echo [3/3] Dang ket noi Cloudflare Tunnel: https://tracuuvbpl.id.vn ...
start "TraCuuVBPL Tunnel" /min "%CF_BIN%" tunnel --protocol http2 run --url http://localhost:8000 tracuuvbpl
ping -n 6 127.0.0.1 >nul
goto all_done

:tunnel_already_up
echo [3/3] Cloudflare Tunnel tracuuvbpl.id.vn dang chay san.

:all_done
echo.
echo ============================================================================
echo   HOAN TAT! He thong dang hoat dong tai: https://tracuuvbpl.id.vn
echo ============================================================================

if /I "%~1"=="--silent" exit /b 0
start "" "https://tracuuvbpl.id.vn"
ping -n 3 127.0.0.1 >nul
