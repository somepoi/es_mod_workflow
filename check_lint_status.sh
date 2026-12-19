#!/usr/bin/env bash
set -euo pipefail

if (( $# < 3 || $# > 4 )); then
  echo "Usage: $0 <workflow_file> <branch> <job_name> [commit_sha]" >&2
  exit 1
fi

workflow=$(jq -rn --arg name "$1" '$name | @uri')
branch=$2
job=$3
revision=${4:-}
actions="${GITHUB_API_URL:-https://api.github.com}/repos/${GITHUB_REPOSITORY:?}/actions"

request() {
  curl -fsSL --get --retry 2 --max-time 30 -H "Authorization: Bearer ${GITHUB_TOKEN:?}" "$@"
}

filters=(--data-urlencode "branch=$branch" --data "per_page=1")
if [[ -n "$revision" ]]; then
  filters+=(--data-urlencode "head_sha=$revision")
fi
run=$(request "$actions/workflows/$workflow/runs" "${filters[@]}" | jq -c '.workflow_runs[0]')
if ! run_id=$(jq -er --arg sha "$revision" '
    select(. != null and ($sha == "" or .head_sha == $sha)) | .id | numbers
  ' <<< "$run"); then
  echo "Нет запуска $1 для ветки $branch (коммит ${revision:-последний})" >&2
  exit 1
fi

# В переиспользуемом workflow имя может быть «lint / basic-lint».
page=1
matches=()
while true; do
  jobs=$(request "$actions/runs/$run_id/jobs" --data "per_page=100" --data "page=$page")
  total=$(jq -er '.total_count | numbers' <<< "$jobs")
  results=$(jq -r --arg job "$job" '
    .jobs[] | select((.name | split(" / ") | last) == $job) |
    if .status == "completed" then (.conclusion // "unknown") else "pending" end
  ' <<< "$jobs")
  if [[ -n "$results" ]]; then
    while IFS= read -r result; do matches+=("$result"); done <<< "$results"
  fi
  if (( page * 100 >= total )); then break; fi
  ((page += 1))
done

if (( ${#matches[@]} != 1 )); then
  echo "В запуске $run_id ожидалась одна задача $job, найдено: ${#matches[@]}" >&2
  exit 1
fi
echo "Запуск $run_id, $job: ${matches[0]}"
[[ "${matches[0]}" == success ]]
