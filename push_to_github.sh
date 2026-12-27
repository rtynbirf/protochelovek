#!/usr/bin/env bash
# ПУШ «ПРОТОЧЕЛОВЕКА» НА GITHUB ОДНИМ ЗАПУСКОМ.
# Токен вводится в твой терминал и живёт только в переменной сессии:
# скрипт его не сохраняет и никуда не отправляет, кроме GitHub.
# Требуется: git и curl. Запуск: bash push_to_github.sh
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

read -rp "Ник на GitHub: " NICK
read -rp "Имя репозитория [protochelovek]: " REPO
REPO="${REPO:-protochelovek}"
read -rsp "Токен (ghp_...): " TOKEN
echo

code=$(curl -s -o /dev/null -w "%{http_code}" -X POST \
  -H "Authorization: Bearer $TOKEN" -H "Accept: application/vnd.github+json" \
  https://api.github.com/user/repos \
  -d "{\"name\":\"$REPO\",\"description\":\"Проточеловек — корпус, синтез, аудит\",\"private\":false}")
case "$code" in
  201) echo "Репозиторий создан." ;;
  422) echo "Репозиторий уже существует — пушу в него." ;;
  401) echo "GitHub отклонил токен (401). Проверь значение и право repo." ; exit 1 ;;
  *)   echo "Ответ GitHub: HTTP $code — продолжаю пуш (репо могло уже существовать)." ;;
esac

git remote remove origin 2>/dev/null || true
git remote add origin "https://x-access-token:$TOKEN@github.com/$NICK/$REPO.git"
git push -u origin main
git remote set-url origin "https://github.com/$NICK/$REPO.git"

echo
echo "ГОТОВО: https://github.com/$NICK/$REPO"
