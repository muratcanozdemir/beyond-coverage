#!/bin/sh
# Plant bugs in a Go API client: do its unit tests notice, or only a real server?
. "$(dirname "$0")/common.sh"
fetch sonarqube-go-client 7bb61980faad815a03d4c002160f449ec37e453d integration

name=beyond-coverage-sonarqube
port=${SONAR_PORT:-9177}
docker rm -f "$name" >/dev/null 2>&1 || true
trap 'docker rm -f "$name" >/dev/null 2>&1' EXIT
docker run -d --name "$name" -p "127.0.0.1:$port:9000" -e SONAR_ES_BOOTSTRAP_CHECKS_DISABLE=true \
	-e SONAR_WEB_SYSTEMPASSCODE=it-passcode sonarqube:26.11.0.134175-community >/dev/null
SONARQUBE_URL="http://127.0.0.1:$port" SONARQUBE_PASSCODE=it-passcode \
	bash scripts/it-seed.sh "$WORK/it.env" >"$WORK/seed.log" 2>&1 || { cat "$WORK/seed.log" >&2; exit 1; }

# run TEST-ARGS...: "fails" or "passes".
run() {
	if go test -count=1 -timeout 10m "$@" >"$WORK/integration.log" 2>&1; then
		echo passes
	elif grep -q -- '--- FAIL' "$WORK/integration.log"; then
		echo fails
	else
		cat "$WORK/integration.log" >&2
		exit 1
	fi
}

report() {
	unit=$(run ./sonarqube/)
	real=$(
		set -a
		. "$WORK/it.env"
		export IT_SKIP_COVERAGE=1 # the suite fails a run that does not reach all 368 endpoints
		run -tags integration -run 'TestWebhooks|TestUserGroups|TestAuthentication' ./integration/
	)
	printf '%-52s %-8s %s\n' "$1" "$unit" "$real"
	git checkout -q sonarqube
}

# try NAME FILE OLD NEW: a bug in the code.
try() {
	python3 "$LAB/plant.py" "sonarqube/$2" "$3" "$4"
	report "$1"
}

# misread NAME FILE OPTIONS CASE OLD NEW: the same mistake in code and test.
misread() {
	title=$1
	shift
	python3 "$LAB/misread.py" "$@"
	report "$title"
}

printf '%-52s %-8s %s\n' 'planted bug' unit real
try 'no bug' client.go 'func NewClient(' 'func NewClient('
try 'the token is sent with the wrong scheme' client.go '"Bearer "+c.token' '"Token "+c.token'
try "the server's error messages are dropped" errors.go \
	'e.Messages = append(e.Messages, m.Msg)' '_ = m'
try 'a 503 is not retried' retry.go \
	'http.StatusBadGateway, http.StatusServiceUnavailable,' 'http.StatusBadGateway,'
misread 'docs wrong: required name of a group to delete' \
	api_user_groups_gen.go UserGroupsDeleteOptions UserGroups.Delete name groupName
misread 'docs wrong: optional secret of a new webhook' \
	api_webhooks_gen.go WebhooksCreateOptions Webhooks.Create secret secretKey
misread 'docs wrong: optional project of a webhook list' \
	api_webhooks_gen.go WebhooksListOptions Webhooks.List project projectKey
