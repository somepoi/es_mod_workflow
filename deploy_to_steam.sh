#!/usr/bin/env bash
set -euo pipefail

tools=$(cd "$(dirname "$0")" && pwd)
bundle=${1:?Укажите папку пакета Мастерской}
helper=${2:?Укажите путь к Workshop.dll}
case "${3:-}" in
  --dry-run) mode=validate ;;
  "") mode=publish ;;
  *) echo "Неизвестный параметр" >&2; exit 1 ;;
esac
exec dotnet "$helper" "$mode" "$bundle" "$tools/escu.py"
