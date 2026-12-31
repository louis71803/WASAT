@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"

echo ==================================================
echo   W.A.S.A.T. 一鍵停止器
echo ==================================================
echo.

echo [1/2] 正在停止背景在席偵測代理...
powershell -NoProfile -Command "[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false); $procs = Get-CimInstance Win32_Process -Filter \"Name LIKE 'python%' OR Name LIKE 'py%'\" | Where-Object { $_.CommandLine -like '*presence_agent.py*' }; if ($procs) { $procs | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }; Write-Host ('    已停止 ' + @($procs).Count + ' 個在席偵測行程。') } else { Write-Host '    目前沒有執行中的在席偵測行程。' }"

echo [2/2] 正在關閉 W.A.S.A.T. 服務容器...
docker compose -f infra/docker-compose.yml down
if errorlevel 1 (
    echo.
    echo [提示] Docker 容器關閉時回報異常，請確認 Docker Desktop 狀態。
    echo.
    pause
    exit /b 1
)

echo.
echo W.A.S.A.T. 已完整停止。
timeout /t 2 /nobreak >nul
exit /b 0
