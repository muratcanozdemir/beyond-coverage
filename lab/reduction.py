"""Plant each fault, run the suite before and after the patch, print who notices.

Usage, from the root of a clean clone: reduction.py PATCH
The hand-written faults were fixed in this list before the patch was written.
"""

import pathlib
import random
import subprocess
import sys

FAULTS = [
    # file, old, new, what broke
    ("client.go", 'strings.TrimSuffix(baseURL, "/")', 'baseURL', "trailing slash kept on base URL"),
    ("client.go", 'u.Scheme != "http" && u.Scheme != "https"', 'u.Scheme == ""', "any scheme accepted"),
    ("client.go", '&http.Client{Timeout: 30 * time.Second}', '&http.Client{}', "no default timeout"),
    ("client.go", 'newLimiter(10, 10),', 'nil,', "no default rate limit"),
    ("client.go", 'retry:      DefaultRetryPolicy,', 'retry:      RetryPolicy{},', "no default retries"),
    ("client.go", 'res.StatusCode > 299', 'res.StatusCode > 399', "3xx treated as success"),
    ("client.go", 'out == nil || len(res.Body) == 0', 'out == nil', "empty body decoded"),
    ("client.go", 'req.Clone(ctx)', 'req', "request reused across attempts"),
    ("client.go", 'try.Body, _ = req.GetBody() // bodies are in-memory readers', '', "body not rewound on retry"),
    ("client.go", '_ = resp.Body.Close()', '', "response body leaked"),
    ("client.go", 'return res, nil\n\t\t\t}\n\t\t\treturn nil, err', 'return nil, serr\n\t\t\t}\n\t\t\treturn nil, err', "cancelled backoff loses last response"),
    ("client.go", 'url.PathEscape(v)', 'v', "path parameter not escaped"),
    ("client.go", 'strings.TrimSuffix(c.baseURL.EscapedPath(), "/") + path', 'path', "base path prefix dropped"),
    ("client.go", 'u.RawPath = raw', '', "escaped slash decoded on wire"),
    ("client.go", 'req.Header.Add(k, v)', 'req.Header.Set(k, v)', "multi-value header collapsed"),
    ("client.go", 'if req.Header.Get("Accept") == "" {', 'if true {', "caller Accept header overwritten"),
    ("client.go", 'case c.username != "":', 'case c.password != "":', "password-less basic auth dropped"),
    ("client.go", 'case c.token != "":', 'case c.token != "" && c.username == "":', "basic auth beats token"),
    ("client.go", 'case r.Form != nil:', 'case len(r.Form) > 0:', "empty form sends no content type"),
    ("errors.go", 'r.Request.URL.Redacted()', 'r.Request.URL.String()', "password leaks into error"),
    ("errors.go", 'msg = http.StatusText(e.StatusCode)', 'msg = string(e.Body)', "raw body in error message"),
    ("errors.go", 'strings.Join(e.Messages, "; ")', 'e.first()', "only first message"),
    ("errors.go", 'errors.As(err, &e)', 'func() (ok bool) { e, ok = err.(*ErrorResponse); return }()', "wrapped errors not recognised"),
    ("retry.go", 'case http.StatusBadGateway, http.StatusServiceUnavailable, http.StatusGatewayTimeout:', 'case http.StatusInternalServerError, http.StatusBadGateway, http.StatusServiceUnavailable, http.StatusGatewayTimeout:', "500 retried"),
    ("retry.go", 'case http.MethodGet, http.MethodHead, http.MethodPut,', 'case http.MethodPost, http.MethodGet, http.MethodHead, http.MethodPut,', "POST replayed"),
    ("retry.go", 'http.MethodDelete, http.MethodOptions:', 'http.MethodDelete, http.MethodOptions, http.MethodPatch:', "PATCH replayed"),
    ("retry.go", 'http.MethodPut, http.MethodDelete,', 'http.MethodDelete,', "PUT never retried"),
    ("retry.go", 'return time.Duration(rand.Int64N(int64(ceil) + 1)) //nolint:gosec // jitter, not a security value', 'return ceil', "jitter removed"),
    ("retry.go", 'ceil := p.MinBackoff << min(attempt, 20)', 'ceil := p.MinBackoff', "backoff never grows"),
    ("retry.go", 'return min(d, p.MaxBackoff)', 'return d', "Retry-After uncapped"),
    ("retry.go", 'return max(time.Until(t), 0), true', 'return time.Until(t), true', "past date gives negative wait"),
    ("retry.go", 'l.tokens = min(l.burst, l.tokens+', 'l.tokens = max(l.burst, l.tokens+', "bucket not capped at burst"),
    ("retry.go", 'l.last = now\n', 'if l.last.IsZero() {\n\t\tl.last = now\n\t}\n', "bucket refills from first call for ever"),
    ("retry.go", 'l.tokens++ // give the reservation back', '', "cancelled wait keeps token"),
    ("encode.go", 'ep.kind == apiV1 && ep.method != http.MethodGet', 'ep.method != http.MethodGet', "v2 params sent as form"),
    ("encode.go", 'return v.String(), v.String() != ""', 'return v.String(), true', "empty strings sent"),
    ("encode.go", 'return strconv.FormatBool(v.Bool()), true', 'return strconv.FormatBool(v.Bool()), v.Bool()', "false booleans dropped"),
    ("encode.go", 'return strconv.FormatInt(v.Int(), 10), true', 'return strconv.FormatInt(v.Int(), 10), v.Int() != 0', "zero integers dropped"),
    ("encode.go", "strconv.FormatFloat(v.Float(), 'f', -1, 64)", "strconv.FormatFloat(v.Float(), 'g', 4, 64)", "float precision lost"),
    ("types.go", 'case s == "null":\n\t\t*id = ""', 'case s == "null":', "null keeps old ID"),
    ("types.go", '*id = ID(n.String())', 'f, _ := n.Float64()\n\t\t*id = ID(strconv.FormatFloat(f, \'g\', -1, 64))', "large numeric ID mangled"),
    ("wait.go", 'interval = min(interval*2, p.Max)', 'interval = interval * 2', "poll interval uncapped"),
    ("wait.go", 'interval = min(interval*2, p.Max)', '', "poll never backs off"),
    ("wait.go", 'return err == nil && st.Status == want, nil', 'return err == nil && st.Status == want, err', "status wait aborts on transient error"),
    ("wait.go", 'case "SUCCESS", "FAILED", "CANCELED":', 'case "SUCCESS", "FAILED":', "cancelled task waits for ever"),
    ("wait.go", 'strings.TrimSpace(string(b)) == "true"', 'string(b) == "true"', "trailing newline breaks queue wait"),
    ("endpoints.go", 'out := make([]EndpointInfo, len(endpointRegistry))\n\tcopy(out, endpointRegistry)', 'out := endpointRegistry', "registry exposed to mutation"),
    ("endpoints.go", 'append([]string(nil), versionColumns...)', 'versionColumns', "release list exposed to mutation"),
    ("endpoints.go", '!strings.EqualFold(edition, "community")', 'edition != "community"', "edition case sensitive"),
]

PACKAGE = pathlib.Path("sonarqube")


def swallowed(count):
    """A sample of generated methods that return no error when the call fails."""
    old, new = "return nil, resp, err\n", "return nil, resp, nil\n"
    sites = []
    for path in sorted(PACKAGE.glob("api_*_gen.go")):
        source, at = path.read_text(), 0
        while (at := source.find(old, at)) >= 0:
            sites.append((path.name, at))
            at += len(old)
    for name, at in sorted(random.Random(0).sample(sites, count)):
        yield name, at, old, new, f"{name} line {(PACKAGE / name).read_text()[:at].count(chr(10)) + 1}"


def verdict(fault):
    name, at, old, new, _ = fault
    path = PACKAGE / name
    source = path.read_text()
    assert source[at : at + len(old)] == old, fault
    path.write_text(source[:at] + new + source[at + len(old) :])
    try:
        build = subprocess.run(["go", "test", "-c", "-vet=off", "-o", "/dev/null", "./sonarqube"], capture_output=True)
        if build.returncode:
            return "invalid"
        run = subprocess.run(["go", "test", "-count=1", "-vet=off", "-timeout", "60s", "./sonarqube"], capture_output=True)
        return "passed" if run.returncode == 0 else "caught"
    finally:
        path.write_text(source)


def main():
    written = [(f, (PACKAGE / f).read_text().index(old), old, new, what) for f, old, new, what in FAULTS]
    groups = [("Faults written by hand", written), ("Errors swallowed in generated methods", list(swallowed(20)))]
    before = [[verdict(fault) for fault in faults] for _, faults in groups]
    subprocess.run(["git", "apply", sys.argv[1]], check=True)
    for (title, faults), old_results in zip(groups, before):
        rows = [(o, verdict(f), f[4]) for f, o in zip(faults, old_results)]
        valid = [row for row in rows if "invalid" not in row[:2]]
        skipped = len(rows) - len(valid)
        print(f"{title}: {len(valid)} compile" + (f", {skipped} do not and are left out" if skipped else ""))
        print(f"  the old suite notices {sum(o == 'caught' for o, _, _ in valid)}")
        print(f"  the new suite notices {sum(n == 'caught' for _, n, _ in valid)}")
        print(f"  noticed before and not after: {sum(o == 'caught' and n != 'caught' for o, n, _ in valid)}")
        passed = [what for _, n, what in valid if n == "passed"]
        if passed:
            print("  passed the new suite:")
            for what in passed:
                print(f"    {what}")
        print()


main()
