# URLens parser for JavaScript and TypeScript

Install the local archive with `npm install ./urlens-parser-1.1.0.tgz`. Parsing is synchronous and offline. The package bundles its Unicode dependencies and ships ESM, CommonJS and TypeScript declarations.

```js
import { URL as ParsedURL, parse, validate } from "urlens-parser";

const page = new ParsedURL("../guide", "https://Example.org:443/docs/start");
console.log(page.href, page.hostname, page.pathname, page.origin);
console.log(page.resolve("faq").href);
const result = parse("https://example.org:99999/");
if (!result.ok) console.log(result.error.code);
console.log(validate("https://example.org"));
```

CommonJS users can use `const { parse } = require("urlens-parser")`. For browsers, serve lib/index.js and its accompanying NOTICES.txt as static files and import from the local module path. No Python, web service, CDN or global URL override is needed.

new URL(value, base?) produces a frozen object or throws URLParseError with code, source, state, zero-based Unicode scalar position and trace. String(page) returns href. Other fields include scheme, username, password, port, query, fragment, opaque and searchParams (a serialized form string). Ports are strings. Missing query and fragment are null. Empty delimiters yield empty strings. parse returns a discriminated result with trace plus either error or record, href, origin and searchParams. validate checks parseability only.

Use modern browsers or Node 22.14+ with TextEncoder and TextDecoder. The limit is 4,096 scalar values per input or base. Supports HTTP(S), WS(S), FTP, file and custom schemes. Setters, legacy encodings and live blob registries are outside scope. Unicode edge cases and failure reason codes can vary across runtimes. Do not log secrets or use parser success as permission to fetch.
