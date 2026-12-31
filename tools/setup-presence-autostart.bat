@echo off
setlocal EnableExtensions
chcp 65001 >nul

set "SHORTCUT_PATH=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\WASAT-Presence.lnk"
set "AGENT_SCRIPT=%~dp0presence_agent.py"
for %%D in ("%~dp0..") do set "WASAT_ROOT=%%~fD"

echo ==================================================
echo   W.A.S.A.T. 在席偵測 — 開機自動啟動設定
echo ==================================================
echo.
if exist "%SHORTCUT_PATH%" (
    echo 目前狀態：已設定開機自動啟動
) else (
    echo 目前狀態：尚未設定開機自動啟動
)
echo.
echo   [1] 設定（或更新）開機自動啟動
echo   [2] 移除開機自動啟動
echo   [0] 離開
echo.
set /p "CHOICE=請輸入選項編號 (1/2/0) 並按 Enter: "

if "%CHOICE%"=="1" goto :install_autostart
if "%CHOICE%"=="2" goto :remove_autostart
exit /b 0

:install_autostart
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

if not defined PYW_EXE (
    echo.
    echo [錯誤] 本機未偵測到 pythonw.exe，請先安裝 Python 3.11+ 或啟用 wasat 環境。
    echo.
    pause
    exit /b 1
)

powershell -NoProfile -Command "[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false); $ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut($env:SHORTCUT_PATH); $s.TargetPath = $env:PYW_EXE; $s.Arguments = '\"' + $env:AGENT_SCRIPT + '\"'; $s.WorkingDirectory = $env:WASAT_ROOT; $s.Description = 'W.A.S.A.T. Host Presence Agent'; $s.Save()" >nul 2>&1
if errorlevel 1 (
    chcp 65001 >nul
    echo.
    echo [錯誤] 建立開機啟動捷徑失敗。
    echo.
    pause
    exit /b 1
)

powershell -NoProfile -Command "$p = Get-CimInstance Win32_Process -Filter \"Name LIKE 'python%' OR Name LIKE 'py%'\" | Where-Object { $_.CommandLine -like '*presence_agent.py*' }; if ($p) { exit 0 } else { exit 1 }" >nul 2>&1
set "PRESENCE_RUNNING=%errorlevel%"
if not "%PRESENCE_RUNNING%"=="0" (
    start "" "%PYW_EXE%" "%AGENT_SCRIPT%"
)

chcp 65001 >nul
echo.
echo [完成] 已建立開機自動啟動捷徑：
echo   %SHORTCUT_PATH%
echo   Python 路徑：%PYW_EXE%
if "%PRESENCE_RUNNING%"=="0" (
    echo [狀態] 在席偵測代理已在背景執行中。
) else (
    echo [啟動] 已立即於背景靜默啟動在席偵測代理（無須重開機）。
)
echo.
pause
exit /b 0

:remove_autostart
if exist "%SHORTCUT_PATH%" (
    del /f /q "%SHORTCUT_PATH%"
    echo.
    echo [完成] 已移除開機自動啟動捷徑。
) else (
    echo.
    echo [提示] 目前沒有已建立的開機啟動捷徑。
)
echo.
pause
exit /b 0
