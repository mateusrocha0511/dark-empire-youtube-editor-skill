@echo off
chcp 65001 >nul
echo ============================================================================
echo   VERIFICAR E ATUALIZAR SKILL: DARK EMPIRE YOUTUBE 16:9 EDITOR
echo ============================================================================
echo.
set "SKILL_DIR=%USERPROFILE%\.gemini\config\skills\dark-empire-youtube-editor"
if exist "%SKILL_DIR%\scripts\atualizador.py" (
    python "%SKILL_DIR%\scripts\atualizador.py" atualizar
) else (
    python "%~dp0dark-empire-youtube-editor\scripts\atualizador.py" atualizar
)
echo.
pause
