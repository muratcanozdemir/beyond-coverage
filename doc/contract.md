# Contract: do both sides keep the agreement?

A server answers "not found" with status 400 where the protocol says 404.
Its tests of the service pass, with the line [covered](introduction.md). Every
program that uses the status to tell "it isn't there" from "you asked wrongly"
now does the wrong thing.

**Question:** will a program that was written against the specification work
with this one?

## The test

Talk to the server the way its users do, with a client somebody else wrote.
Here that is boto3, the AWS SDK:

```python
s3v = boto3.client("s3vectors", endpoint_url=url, ...)   # the real SDK, a local server

with pytest.raises(ClientError) as e:
    s3v.get_vector_bucket(vectorBucketName=name)          # after deleting it
assert _code(e) == "NotFoundException"
assert e.value.response["ResponseMetadata"]["HTTPStatusCode"] == 404
```

The server runs in a thread with a fake storage backend, so this costs seconds
and needs no cloud account.

## The experiment

[s3-vectors-at-home](https://github.com/muratcanozdemir/s3-vectors-at-home) is a
self-hosted server that speaks the Amazon S3 Vectors API. Many of its tests call
its service class directly. One file of tests starts the server and talks to it
with boto3, the AWS SDK, which was written by Amazon against Amazon's service
model.

```text
{{#include ../lab/out/contract.txt}}
```

```sh
{{#include ../lab/contract.sh}}
```

## The other side's reading

The direct tests notice two of the eight bugs. Six change only how an answer is
sent: a header, a status, the spelling of a field, the shape of a route. A test
that calls the Python method sees the dictionary before any of that happens, and
where it does see a field name, it spells it the way the author of the code did.

boto3 notices all eight. It has no knowledge of this server. It looks for
`x-amzn-ErrorType` and `nextToken` because Amazon's service model says so, and
that is what makes it a judge of the contract.

The client in the [last chapter](integration.md) was tested the other way round:
its tests and its code came from one reading of the documentation, and only the
server could disagree.

## What it still misses

An SDK checks what it parses. It skips a response field it does not expect, and
a wrong value of the right type passes. And the contract here is Amazon's model
as of the installed boto3: not Amazon's service, which this script never calls.

## Change one thing

Make `get_vector_bucket` return an extra field, `"colour": "blue"`. Which column
notices?
