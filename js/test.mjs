import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import assert from "node:assert/strict";
import * as esm from "./lib/index.js";
import * as browser from "../web/developers/urlens.js";
const cjs = createRequire(import.meta.url)("./lib/index.cjs");
const load = (name) =>
  JSON.parse(
    readFileSync(
      new URL("../tests/" + name + ".json", import.meta.url),
      "utf8",
    ),
  ).filter((t) => typeof t === "object");
const urls = load("wpt"),
  domains = load("idna");
const failures = [];
assert.equal(urls.length, 987);
assert.equal(domains.length, 2676);
for (const [format, lib] of Object.entries({ esm, cjs, browser })) {
  const { parse, URL: Link, validate, URLParseError } = lib;
  const expanded = new Link("https://example.org/" + "é".repeat(700));
  assert.equal(expanded.href.length, 4220);
  assert.equal(expanded.resolve("child").href, "https://example.org/child");
  assert.equal(expanded.resolve("?q").resolve("#f").href, expanded.href + "?q#f");
  assert.throws(() => expanded.resolve("x".repeat(4097)), URLParseError);
  assert.equal(parse("child", expanded.href).error.code, "input-limit");
  assert.equal(
    new Link("../guide", "https://abc.org/a/b").href,
    "https://abc.org/guide",
  );
  assert.equal(new Link("https://abc.org").resolve("/x").pathname, "/x");
  assert.equal(validate("bad"), false);
  assert.throws(() => new Link("https://x:99999"), URLParseError);
  assert.equal(parse("x", "bad").error.source, "base");
  assert.equal(parse("x:" + "a".repeat(4095)).error.code, "input-limit");
  assert.equal(parse("x:\ud800").error.code, "non-scalar");
  assert(Object.isFrozen(new Link("x:a")));
  for (const [i, t] of urls.entries()) {
    const p = parse(t.input, t.base);
    if (p.ok === Boolean(t.failure)) {
      failures.push([format, i, "acceptance", t.input]);
      continue;
    }
    if (!p.ok) continue;
    const r = p.record;
    const actual = {
      ...r,
      href: p.href,
      origin: p.origin,
      searchParams: p.searchParams,
      hostname: r.hostname ?? "",
      host: (r.hostname ?? "") + (r.port ? ":" + r.port : ""),
      protocol: r.scheme + ":",
      search: r.query ? "?" + r.query : "",
      hash: r.fragment ? "#" + r.fragment : "",
    };
    for (const key in t)
      if (
        !["base", "input", "failure", "relativeTo", "comment"].includes(key) &&
        t[key] !== actual[key]
      )
        failures.push([format, i, key, t[key], actual[key]]);
  }
  for (const [i, t] of domains.entries()) {
    let output = null;
    try {
      output = lib.domainToASCII(t.input);
    } catch (e) {
      if (!(e instanceof SyntaxError)) throw e;
    }
    if (output !== t.output)
      failures.push([format, i, "IDNA", t.output, output]);
  }
}
console.log(
  JSON.stringify({
    constructors: urls.length,
    domains: domains.length,
    formats: ["ESM", "CommonJS", "browser module"],
    failures,
  }),
);
if (failures.length) process.exitCode = 1;
