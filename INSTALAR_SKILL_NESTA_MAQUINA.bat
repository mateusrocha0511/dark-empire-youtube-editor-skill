@echo off
chcp 65001 >nul
echo ============================================================================
echo   INSTALADOR DA SKILL: DARK EMPIRE YOUTUBE 16:9 EDITOR (100%% PORTATIL)
echo ============================================================================
echo.

set "SRC_DIR=%~dp0dark-empire-youtube-editor"
if not exist "%SRC_DIR%\SKILL.md" (
    set "SRC_DIR=%~dp0"
)

set "DST_DIR=%USERPROFILE%\.gemini\config\skills\dark-empire-youtube-editor"
echo [1/3] Copiando skill e fontes para:
echo       %DST_DIR%
if not exist "%DST_DIR%" mkdir "%DST_DIR%"
xcopy "%SRC_DIR%\*" "%DST_DIR%\" /E /I /Y >nul
echo       OK!

echo.
echo [2/3] Verificando pacotes Python necessarios (Pillow, requests, yt-dlp, faster-whisper)...
python -m pip install --upgrade Pillow requests yt-dlp faster-whisper
echo       OK!

echo.
echo [3/3] Verificando FFmpeg no sistema...
where ffmpeg >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    echo       FFmpeg encontrado com sucesso!
) else (
    echo       [AVISO] FFmpeg nao encontrado no PATH. Instale com: winget install Gyan.FFmpeg
)

echo.
echo ============================================================================
echo   INSTALACAO CONCLUIDA!
echo   Reinicie o Antigravity para que a skill 'dark-empire-youtube-editor'
echo   apareca automaticamente em qualquer pasta.
echo ============================================================================
pause
