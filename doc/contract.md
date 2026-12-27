# Contract: do both sides keep the agreement?

**Question:** will a program that was written against the specification work
with this one?

A contract test checks what crosses the boundary between two programs: names,
types, status codes, headers. Its value is in using the other side's idea of
them, not your own.

## The experiment

[s3-vectors-at-home](https://github.com/muratcanozdemir/s3-vectors-at-home) is a
self-hosted server that speaks the Amazon S3 Vectors API. Many of its tests call
its service class directly. One file of tests starts the server and talks to it
with boto3, the AWS SDK, which was written by Amazon against Amazon's service
model.

```sh
{{#include ../lab/contract.sh}}
```

```text
{{#include ../lab/out/contract.txt}}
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
