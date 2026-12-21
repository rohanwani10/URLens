# URLens parser for Python

Each raw URL, base or reference is limited to 4096 Unicode scalar values.
Percent encoding can produce a longer href. Use `page.resolve(reference)`
to reuse a parsed base, including when its serialized href exceeds the input
limit. Passing that long href back as a new raw string still fails the limit.

A synchronous, offline URL parser. Requires Python 3.12+ and idna 3.22. No Node, FastAPI or service is required for parsing.

Install the release wheel from the directory containing it.

```sh
python -m pip install ./urlens_parser-1.1.0-py3-none-any.whl
```

```python
from urlens import URL, URLParseError, parse, validate

page = URL("../guide", "https://Example.org:443/docs/start")
print(page.href)  # https://example.org/guide
print(page.hostname, page.pathname, page.origin)
print(page.resolve("faq").href)
assert validate("https://example.org")
result = parse("https://example.org:99999/")
if not result["ok"]:
    print(result["error"]["code"])  # port-range
```

URL(value, base=None) builds an immutable object or raises URLParseError with code, source, state and trace. str(page) returns href. Fields include scheme, username, password, hostname, port, pathname, query, fragment, opaque, origin and search_params. Ports are strings. Absent query and fragment are None. Empty delimiters yield empty strings. search_params is a serialized form string. parse returns a tagged dictionary with trace plus either error or record, href, origin and searchParams. Call validate for a boolean.

Each input or base can contain up to 4,096 Unicode scalar values. Resolution uses the serialized base and the same input limit. Constructor parsing covers HTTP(S), WS(S), FTP, file and custom schemes. Setters, a live blob registry and legacy encodings are outside scope. Unicode edge cases can vary by runtime. Never log credentials. Parse success does not imply a safe destination.

This distribution provides the urlens import. Upgrade an earlier 1.0.0 urlens-sdk installation in a clean environment because that release bundled its own parser. The separate optional urlens-sdk 1.1.0 extension adds guarded requests.
