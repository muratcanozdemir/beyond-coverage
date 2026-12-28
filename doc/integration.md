# Integration: does it work with the real thing?

A client creates a webhook and gives it a secret. The client sends the secret
under the wrong name. The server ignores what it does not know, answers with
success, and creates a webhook that signs nothing. The unit tests pass, the
call is [covered](introduction.md), and so did the integration test.

**Question:** do the assumptions in the tests hold for the system on the other
side?

## The test

A unit test replaces the other system with a stand-in, built from your idea of
it. An integration test uses the real one. But calling it is not enough:

```go
ok(c.Webhooks.List(ctx, &sq.WebhooksListOptions{Project: proj})).must(t)   // it answered
```

Read back what you wrote, and check it:

```go
listed := ok(c.Webhooks.List(ctx, &sq.WebhooksListOptions{Project: proj})).must(t).Webhooks
if len(listed) != 1 || listed[0].Key != key || !listed[0].HasSecret {
	t.Errorf("webhooks of %s: want one, %s, with a secret; got %d: %+v", proj, key, len(listed), listed)
}
```

The second version is proposed for the client in
[sonarqube-go-client#15](https://github.com/muratcanozdemir/sonarqube-go-client/pull/15).
It fails when either the secret's name or the project's is wrong. The
experiment below runs the client as it was before.

## The experiment

[sonarqube-go-client](https://github.com/muratcanozdemir/sonarqube-go-client) is
a Go client for SonarQube's web API. Most of it is generated from the API's
documentation, and so are its unit tests. It also has integration tests that run
against a real server.

The script starts SonarQube in a container, plants bugs in the client, and runs
both suites. Three of the bugs are of a special kind: the same wrong parameter
name in the code **and** in its generated test, which is what a mistake in the
documentation would produce.

```python
{{#include ../lab/misread.py}}
```

```text
{{#include ../lab/out/integration.txt}}
```

```sh
{{#include ../lab/integration.sh}}
```

## Each sees what the other cannot

The unit tests catch a dropped error message and a 503 that is not retried. The
integration tests do not: a healthy server, used correctly, sends neither.

A wrong name for a required parameter goes the other way. The unit test agrees
with the code, because both came from the same source. The server rejects the
call.

## Where neither looks

A wrong name for an *optional* parameter passes both. The server ignores a
parameter it does not know and answers successfully. The integration tests check
that calls succeed, so a webhook created without its secret is a success: the
webhook exists, and it will sign nothing.

To catch that, a test has to read back what it wrote, or check an effect of it.

## What it cost

The unit tests run in seconds with no dependencies. The script needs Docker, a
2.5 GB image, a few minutes and an analysis run to have data to query. The
project's own suite also fails any run that does not reach every endpoint, which
a filtered run like this one has to switch off.

## What it still misses

The real server is one version, with one configuration, today. And it says what
it does with a request, not what it promised: that agreement is the next
chapter.

## Change one thing

Put the read-back from [the test](#the-test) into `TestWebhooks` in the
experiment's clone and run it again. Which rows change, and which optional
parameters are still unchecked?
