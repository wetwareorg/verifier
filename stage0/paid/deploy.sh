#!/usr/bin/env bash
set -euo pipefail

: "${CLOUDFLARE_API_TOKEN:?CLOUDFLARE_API_TOKEN is required}"

api="https://api.cloudflare.com/client/v4"
account_id="f1cf1e721345291c47b6c92dbd2a3762"
worker_name="verifier-checks-paid"
route_pattern="getwetware.xyz/checks/paid*"
script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

request() {
  curl --fail-with-body --silent --show-error \
    --header "Authorization: Bearer ${CLOUDFLARE_API_TOKEN}" \
    "$@"
}

check_success() {
  python3 -c '
import json
import sys

response = json.load(sys.stdin)
if response.get("success") is not True:
    raise SystemExit("Cloudflare API returned success=false")
' <<<"$1"
}

zones="$(request "${api}/zones?name=getwetware.xyz")"
check_success "$zones"
zone_id="$(python3 -c '
import json
import sys

matches = json.load(sys.stdin).get("result", [])
if len(matches) != 1 or not matches[0].get("id"):
    raise SystemExit("Expected exactly one getwetware.xyz zone")
print(matches[0]["id"])
' <<<"$zones")"

upload="$(request \
  --request PUT \
  --form 'metadata={"main_module":"worker.js","compatibility_date":"2026-12-01"};type=application/json' \
  --form "worker.js=@${script_dir}/worker.js;type=application/javascript+module" \
  "${api}/accounts/${account_id}/workers/scripts/${worker_name}")"
check_success "$upload"

routes="$(request "${api}/zones/${zone_id}/workers/routes")"
check_success "$routes"
route_info="$(python3 -c '
import json
import sys

pattern = sys.argv[1]
route = next(
    (item for item in json.load(sys.stdin).get("result", [])
     if item.get("pattern") == pattern),
    None,
)
if route is not None:
    route_id = route.get("id", "")
    script = route.get("script", "")
    print(f"{route_id}\t{script}")
' "$route_pattern" <<<"$routes")"

if [[ -z "$route_info" ]]; then
  route_response="$(request \
    --request POST \
    --header "Content-Type: application/json" \
    --data "{\"pattern\":\"${route_pattern}\",\"script\":\"${worker_name}\"}" \
    "${api}/zones/${zone_id}/workers/routes")"
  check_success "$route_response"
else
  route_id="${route_info%%$'\t'*}"
  route_script="${route_info#*$'\t'}"
  if [[ "$route_script" != "$worker_name" ]]; then
    if [[ -z "$route_id" ]]; then
      printf '%s\n' "Matching route has no id" >&2
      exit 1
    fi
    route_response="$(request \
      --request PUT \
      --header "Content-Type: application/json" \
      --data "{\"pattern\":\"${route_pattern}\",\"script\":\"${worker_name}\"}" \
      "${api}/zones/${zone_id}/workers/routes/${route_id}")"
    check_success "$route_response"
  fi
fi
