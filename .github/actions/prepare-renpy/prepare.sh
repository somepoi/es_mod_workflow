#!/usr/bin/env bash
set -euo pipefail

sdk="$RUNNER_TEMP/renpy-sdk.tar.bz2"
archive="$RUNNER_TEMP/everlasting-summer.zip"

if [[ ! -s "$sdk" ]]; then
  curl -fsSL --retry 2 -o "$sdk" "https://www.renpy.org/dl/$SDK_VERSION/renpy-$SDK_VERSION-sdk.tar.bz2"
fi
if [[ ! -s "$archive" ]]; then
  python3 -m pip install --quiet gdown
  for attempt in 1 2 3; do
    if gdown "$GDRIVE_ID" -O "$archive"; then
      break
    fi
    if [[ "$attempt" == 3 ]]; then
      echo "::error::Не удалось скачать архив Бесконечного лета" >&2
      exit 1
    fi
    sleep 10
  done
fi
if [[ "$WARMUP_ONLY" == true ]]; then
  exit 0
fi

case "$PROJECT_NAME" in
  ""|.|..|null|*/*|*\\*|*$'\n'*|*$'\r'*) echo "::error::Некорректный project_name" >&2; exit 1 ;;
esac
work=$(mktemp -d "$RUNNER_TEMP/renpy.XXXXXXXX")
tar -xjf "$sdk" -C "$work"
python3 -m zipfile -e "$archive" "$work"
launcher="$work/renpy-$SDK_VERSION-sdk/renpy.sh"
game="$work/Everlasting Summer"
mod="$game/game/$PROJECT_NAME"

if [[ ! -x "$launcher" || ! -d "$game/game" || -e "$mod" ]]; then
  echo "::error::Проверьте структуру SDK, чистой игры и отсутствие папки мода в ней" >&2
  exit 1
fi
if [[ "$SDK_VERSION" == 8.* && -f "$game/game/script_version.txt" ]] && grep -Eq '^\(7,' "$game/game/script_version.txt"; then
  echo "::warning::Игра рассчитана на Ren'Py 7. Сценарии .rpyc из SDK 8 могут не загрузиться без исходников. Проверьте sdk_version."
fi
rsync -a --exclude='/.git' --exclude='/game_files' --exclude='/output/' \
  --exclude='/autoinit_cache.json' "$GITHUB_WORKSPACE/mod/" "$mod/"
# Ставим autoinit рядом с модом, за пределами пакета Steam.
python3 "$(dirname "$0")/../../../autoinit.py" "$mod"
printf 'launcher=%s\ngame=%s\n' "$launcher" "$game" >> "$GITHUB_OUTPUT"
