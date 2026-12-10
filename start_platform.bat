@echo off
chcp 65001 >nul
title SmartLegal VN - Khoi dong Toan bo He thong

echo ============================================================================
echo   KHOI DONG SMART LEGAL SEARCH ^& RESEARCH PLATFORM
echo   (Du lieu cu va dau trang Checkpoint duoc giu nguyen 100%%)
echo ============================================================================

REM Chuyen ve thu muc smart-legal-platform chua file .bat nay
cd /d "%~dp0"

REM 1. Kiem tra Docker Engine, neu chua bat thi tu dong mo Docker Desktop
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
echo [1/3] Dang bat PostgreSQL (pgvector) va Adminer...
docker compose up -d

echo [2/3] Dang khoi dong Backend FastAPI (Port 8000 - Tu dong nap tiep 1 phut/lan)...
pushd backend
start "SmartLegal Backend (Port 8000)" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"
popd

echo [3/3] Dang khoi dong Frontend React + Vite (Port 5173)...
pushd frontend
start "SmartLegal Frontend (Port 5173)" cmd /k "npm run dev"
popd

timeout /t 3 /nobreak >nul
start "" "http://localhost:5173"

echo ============================================================================
echo   HOAN TAT! Da mo 2 cua so Backend va Frontend + Trinh duyet http://localhost:5173
echo ============================================================================
pause
