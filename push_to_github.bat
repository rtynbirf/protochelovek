@echo off
chcp 65001 >NUL
rem ПУШ «ПРОТОЧЕЛОВЕКА» НА GITHUB ОДНИМ ЗАПУСКОМ (Windows).
rem Токен вводится в твоё окно и живёт только в переменной сессии.
rem Требуется: git (и curl — есть в Windows 10+).
cd /d "%~dp0"
set "REPO=protochelovek"
set /p "NICK=Ник на GitHub: "
set /p "REPO=Имя репозитория [%REPO%]: "
set /p "TOKEN=Токен (ghp_...): "
curl -s -o NUL -H "Authorization: Bearer %TOKEN%" -H "Accept: application/vnd.github+json" https://api.github.com/user/repos -d "{\"name\":\"%REPO%\",\"description\":\"Проточеловек — корпус, синтез, аудит\",\"private\":false}"
git remote remove origin 2>NUL
git remote add origin https://x-access-token:%TOKEN%@github.com/%NICK%/%REPO%.git
git push -u origin main
git remote set-url origin https://github.com/%NICK%/%REPO%.git
echo.
echo ГОТОВО: https://github.com/%NICK%/%REPO%
pause
