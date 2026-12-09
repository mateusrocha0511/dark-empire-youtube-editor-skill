@echo off
chcp 65001 >nul
echo ============================================================================
echo   PUBLICAR NOVA ATUALIZACAO DA SKILL (PC PRINCIPAL -> OUTROS COMPUTADORES)
echo ============================================================================
echo.
set /p NOTAS="Digite o resumo do que mudou nesta atualizacao: "
if "%NOTAS%"=="" set "NOTAS=Melhorias na skill dark-empire-youtube-editor"
python "%~dp0dark-empire-youtube-editor\scripts\atualizador.py" publicar --notas "%NOTAS%"
echo.
pause
