#!/bin/sh
# Break a Slurm site: do the checker's own tests notice, or only the checker run there?
. "$(dirname "$0")/common.sh"
fetch nf-doctor 07c75af0b449d00a9b04534c5f2d9805b9b99d09 operational

down() {
	docker rm -f bc-head bc-node >/dev/null 2>&1 || true
	docker volume rm bc-shared >/dev/null 2>&1 || true
	docker network rm bc-slurm >/dev/null 2>&1 || true
}
down
trap down EXIT

docker build -q -t beyond-coverage-slurm "$LAB/slurm" >/dev/null
docker network create bc-slurm >/dev/null
for host in head node; do
	docker run -d --name "bc-$host" --hostname "$host" --network bc-slurm --network-alias "$host" \
		--cpus 2 --memory 1g -v bc-shared:/shared beyond-coverage-slurm >/dev/null
done
on_head() { docker exec -e "TMPDIR=$tmp" -w /shared bc-head "$@"; }
tmp=/tmp
i=0
until [ "$(on_head sinfo -h -o %T 2>/dev/null)" = idle ]; do
	i=$((i + 1))
	[ $i -lt 60 ] || { docker logs bc-node >&2; exit 1; }
	sleep 1
done

CGO_ENABLED=0 go build -trimpath -o "$WORK/nf-doctor" ./cmd/nf-doctor
docker cp "$WORK/nf-doctor" bc-head:/usr/local/bin/
# Local disk on the submit host only, and a directory both hosts see.
on_head mkdir -p /local/work /local/tmp /shared/work

echo "nf-doctor's own tests, which pass or fail the same on any site:"
go test -count=1 ./internal/preflight/ | awk '{print "  " $1, $2}'

# site NAME PREFLIGHT-ARGS...: what preflight finds wrong, and its exit status.
site() {
	printf '\n%s\n' "$1"
	shift
	status=0
	on_head nf-doctor preflight -wait 20s "$@" >"$WORK/operational.log" 2>&1 || status=$?
	# Job numbers and temporary names differ from run to run.
	grep -E '^ *(FAIL|SKIP|WARN)|TMPDIR \/local|^[a-z]+:' "$WORK/operational.log" |
		grep -v 'neither apptainer' |
		sed -E 's/job [0-9]+/job N/g; s/(compute nodes\?) [0-9]+$/\1 N/; s/\.nf-doctor-[0-9]+/.nf-doctor-N/g' || true
	echo "  exit status $status"
}

site 'As built' -work /shared/work
site 'The work directory is on the submit host'"'"'s own disk' -work /local/work
tmp=/local/tmp
site 'TMPDIR names a directory the compute node does not have' -work /shared/work
tmp=/tmp
site 'A request for more time than the partition allows' -work /shared/work -time 48:00:00
site 'A request for more CPUs than any node has' -work /shared/work -cpus 64
on_head scontrol update NodeName=node State=DRAIN Reason=maintenance
site 'The compute node is drained' -work /shared/work
