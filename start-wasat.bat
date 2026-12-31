@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"

echo ==================================================
echo   W.A.S.A.T. 一鍵啟動器
echo ==================================================
echo.

docker info >nul 2>&1
if errorlevel 1 (
    echo [提示] 尚未偵測到運作中的 Docker Desktop。
    echo 請先開啟 Docker Desktop，等左下角變綠燈後再雙擊本檔案。
    echo.
    pause
    exit /b 1
)

echo [1/3] 正在啟動 W.A.S.A.T. 服務容器...
docker compose -f infra/docker-compose.yml up -d
if errorlevel 1 (
    echo.
    echo [錯誤] Docker 容器啟動失敗，請檢查上方訊息。
    echo.
    pause
    exit /b 1
)

echo [2/3] 檢查背景在席偵測代理...
call :start_presence

echo [3/3] 等待服務就緒（最多 15 秒）...
powershell -NoProfile -Command "$ready = $false; for ($i = 0; $i -lt 15; $i++) { try { $r = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:3000/api/v1/health' -TimeoutSec 2; if ($r.StatusCode -eq 200) { $ready = $true; break } } catch {} Start-Sleep -Seconds 1 }; if ($ready) { exit 0 } else { exit 1 }" >nul 2>&1

start "" "http://localhost:3000"
echo.
echo W.A.S.A.T. 已啟動完成，正在為您開啟網頁介面...
timeout /t 2 /nobreak >nul
exit /b 0

:start_presence
powershell -NoProfile -Command "$p = Get-CimInstance Win32_Process -Filter \"Name LIKE 'python%' OR Name LIKE 'py%'\" | Where-Object { $_.CommandLine -like '*presence_agent.py*' }; if ($p) { exit 0 } else { exit 1 }" >nul 2>&1
if not errorlevel 1 (
    echo     在席偵測代理已在背景執行中，略過重複啟動。
    exit /b 0
)

set "PYW_EXE="
for /f "delims=" %%I in ('where pythonw 2^>nul') do if not defined PYW_EXE set "PYW_EXE=%%I"
if not defined PYW_EXE (
    for /f "delims=" %%I in ('where pyw 2^>nul') do if not defined PYW_EXE set "PYW_EXE=%%I"
)
if not defined PYW_EXE (
    for /f "delims=" %%B in ('conda info --base 2^>nul') do (
        if not defined PYW_EXE if exist "%%B\envs\wasat\pythonw.exe" set "PYW_EXE=%%B\envs\wasat\pythonw.exe"
    )
)
if not defined PYW_EXE if exist "%USERPROFILE%\miniconda3\envs\wasat\pythonw.exe" set "PYW_EXE=%USERPROFILE%\miniconda3\envs\wasat\pythonw.exe"
if not defined PYW_EXE if exist "%USERPROFILE%\anaconda3\envs\wasat\pythonw.exe" set "PYW_EXE=%USERPROFILE%\anaconda3\envs\wasat\pythonw.exe"

if defined PYW_EXE (
    start "" "%PYW_EXE%" "%~dp0tools\presence_agent.py"
    echo     已於背景靜默啟動在席偵測代理（無黑窗）。
    echo     Python 路徑：%PYW_EXE%
) else (
    echo     未偵測到 Python，將以網頁版運作（不影響基本使用）。
)
exit /b 0
