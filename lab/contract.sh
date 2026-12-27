#!/bin/sh
# Plant bugs in an S3 Vectors server: do its own tests notice, or only the AWS SDK?
. "$(dirname "$0")/common.sh"
fetch s3-vectors-at-home 0a42ad815ee59529dda906784cedaa7abd048456 contract
uv sync --locked -q --no-install-project --extra dev
export PYTHONPATH="$PWD"

# Tests of the server that call its service class directly, and tests that
# speak to it over HTTP with boto3, the AWS SDK.
direct=$(grep -l S3VectorsService tests/test_*.py | grep -v test_s3vectors_api)

# run TEST-ARGS...: "fails" or "passes".
run() {
	status=0
	uv run --no-sync pytest -q -x -p no:cacheprovider "$@" >"$WORK/contract.log" 2>&1 || status=$?
	case $status in
	0) echo passes ;;
	1) echo fails ;;
	*) cat "$WORK/contract.log" >&2 && exit 1 ;;
	esac
}

# try NAME FILE OLD NEW
try() {
	python3 "$LAB/plant.py" "$2" "$3" "$4"
	# shellcheck disable=SC2086  # a list of files
	printf '%-52s %-8s %s\n' "$1" "$(run $direct)" "$(run tests/test_s3vectors_api.py)"
	git checkout -q api vectorstore
}

s=vectorstore/s3vectors.py
a=api/s3vectors.py
printf '%-52s %-8s %s\n' 'planted bug' direct boto3
try 'no bug' $a 'def configure(' 'def configure('
try 'the error code travels in the wrong header' $a '"x-amzn-ErrorType": code' '"x-error-code": code'
try 'not found is called something else' $s 'S3VectorsError("NotFoundException"' 'S3VectorsError("NotFound"'
try 'not found is answered with status 400' $s \
	'S3VectorsError("NotFoundException", message, 404)' 'S3VectorsError("NotFoundException", message, 400)'
try 'a bucket reports its creation time under another name' $s \
	'"creationTime": entry["created"],
                "encryptionConfiguration"' '"createdAt": entry["created"],
                "encryptionConfiguration"'
try 'the page token is capitalised' $s \
	'out["nextToken"] = _encode_token({"after": page[-1]})
        return out

    def delete_vector_bucket' 'out["NextToken"] = _encode_token({"after": page[-1]})
        return out

    def delete_vector_bucket'
try 'a distance is sent as a score' $s 'v["distance"] = h["distance"]' 'v["score"] = h["distance"]'
try 'a slash in a resource name breaks tagging' $a '{resource_arn:path}' '{resource_arn}'
