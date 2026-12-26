@echo off
setlocal EnableExtensions
cd /d "%~dp0"

title YouTube 授权刷新 - studio
set "PYTHONUTF8=1"

echo ============================================================
echo   YouTube 授权刷新（studio）
echo   工作目录：%CD%
echo ============================================================
echo.

rem 可选参数 --check：只校验当前 token，不打开浏览器
if /i "%~1"=="--check" (
    python auth_youtube.py --check
    goto :done
)

where python >nul 2>nul
if errorlevel 1 (
    echo [错误] 未找到 python，请先把 Python 加入 PATH 后再双击本脚本。
    goto :done
)

rem 检测本机代理 11304（studio/config.json 的 youtube.proxy）
netstat -ano | findstr /C:":11304" | findstr /C:"LISTENING" >nul
if not errorlevel 1 (
    set "HTTP_PROXY=http://127.0.0.1:11304"
    set "HTTPS_PROXY=http://127.0.0.1:11304"
    set "NO_PROXY=localhost,127.0.0.1"
    echo [代理] 已使用本机代理 http://127.0.0.1:11304
) else (
    echo [代理] 127.0.0.1:11304 未监听，将尝试直连 Google（若失败请先启动代理）
)
echo.

echo [1/2] 检查当前 token 是否仍然有效...
python auth_youtube.py --check 2>nul
if not errorlevel 1 (
    echo.
    echo [OK] 当前授权仍然有效，无需重新登录。
    goto :done
)
echo 检测结果：当前 token 已失效或被撤销，需要重新授权。
echo.

echo [2/2] 开始重新授权...
echo 即将自动打开浏览器。请用「要发布视频的 Google 账号」登录，并点击「继续 / 允许」。
echo 授权完成后会自动回到本窗口并打印已授权的频道，期间请不要关闭本窗口。
echo.
python auth_youtube.py
if errorlevel 1 (
    echo.
    echo [失败] 授权未完成。常见原因：
    echo   - 浏览器里点了取消，或登录了错误的 Google 账号
    echo   - 代理未启动，或无法访问 accounts.google.com / oauth2.googleapis.com
    echo   - OAuth 同意屏幕为 Testing，当前账号不在 Test users 列表里
    echo 处理后重新双击本脚本即可再试。
    goto :done
)

echo.
echo [OK] 授权成功，新的 token 已写入 credentials\token.json
echo 提示：External + Testing 的 refresh token 约 7 天后会再次过期；
echo       想长期免重授权，请到 Google Cloud Console 把 OAuth 应用发布到 Production。
echo.

:done
if "%NOPAUSE%"=="" pause
endlocal
