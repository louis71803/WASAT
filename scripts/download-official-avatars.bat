@echo off
chcp 65001 >nul
setlocal

set "SCRIPT_DIR=%~dp0"
set "WASAT_ROOT=%SCRIPT_DIR%.."
set "DL_SCRIPT=%WASAT_ROOT%\tools\download_official_avatars.py"

echo ========================================================
echo   W.A.S.A.T. 官方雙胞胎 2.5D 模型一鍵下載器 (assets-twins-v1)
echo ========================================================
echo.

where conda >nul 2>&1
if %ERRORLEVEL%==0 (
    conda run -n wasat python "%DL_SCRIPT%" %*
    if %ERRORLEVEL%==0 goto :done
)

where python >nul 2>&1
if %ERRORLEVEL%==0 (
    python "%DL_SCRIPT%" %*
    if %ERRORLEVEL%==0 goto :done
)

if exist "%USERPROFILE%\miniconda3\envs\wasat\python.exe" (
    "%USERPROFILE%\miniconda3\envs\wasat\python.exe" "%DL_SCRIPT%" %*
    if %ERRORLEVEL%==0 goto :done
)

echo [錯誤] 找不到可用的 Python 環境，請先安裝 Python 3 或啟動 conda wasat 環境後重試。
pause
exit /b 1

:done
echo.
echo [完成] 官方模型已備妥於 frontend\public\assets\avatar\official\
pause
exit /b 0
