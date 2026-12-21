import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import assert from "node:assert/strict";
import { conflictChanges, unmatchedFields } from "./browser-audit.mjs";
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
const hostCases = load("host_regressions");
const boundaries = load("browser_boundaries");
{
  const windows = load("browser_windows");
  assert.equal(windows.length, 309);
  const [value, base, python, chromium, firefox, webkit] = windows[0];
  const row = {value, base, python, chromium, firefox, webkit};
  const expected = windows.slice(0, 1);
  assert.deepEqual(conflictChanges(expected, [row]), []);
  assert.equal(conflictChanges(expected, []).length, 1);
  assert.equal(conflictChanges([], [row]).length, 1);
  assert.equal(conflictChanges(expected, [{...row, base: null}]).length, 2);
  assert.equal(conflictChanges(expected, [{...row, firefox: chromium}]).length, 1);
  assert.throws(() => conflictChanges([...expected, ...expected], []), /Duplicate/);
  assert.deepEqual(unmatchedFields(row), ["combination"]);
  assert.deepEqual(unmatchedFields({...row, firefox: python}), []);
  assert.deepEqual(unmatchedFields({...row, python: ["file:///x", "null"]}), ["href"]);
  assert.deepEqual(unmatchedFields({...row, python: [null, null]}), ["href", "origin"]);
}
assert.equal(boundaries.length, 14);
assert.equal(new Set(hostCases.map(([value]) => value)).size, 1126);
assert.equal(urls.length, 987);
assert.equal(domains.length, 2676);
for (const [format, lib] of Object.entries({ esm, cjs, browser })) {
  const { parse, URL: Link, validate, URLParseError } = lib;
  assert.equal(parse("  https://\u{1f30d}@x:1\t2z").error.position, 17);
  assert.equal(parse("x", "  https://x:bad").error.position, 12);
  for (const [url, position] of [
    ["http://x:1:2", 10], ["http://x:a:80", 9], ["http://x:80:80", 11],
    ["https://u:p@[::1]:4:3", 19], ["custom://x:1:2", 12],
  ]) {
    assert.deepEqual(parse(url).error, {
      code: "port-invalid", state: "port", source: "input", position,
    }, url);
  }
  assert.equal(parse("https://").error.position, 8);
  assert.equal(parse("https://x/" + "a".repeat(1048566)).error.position, 4096);
  for (const rtl of ["א", "ا"]) {
    for (const sibling of ["1", "-"]) {
      for (const labels of [[rtl, sibling], [sibling, rtl]]) {
        const result = parse("https://" + labels.join("。") + ".test/");
        assert.deepEqual(result.error, {code: "domain-idna", source: "input", state: "host", position: 8});
      }
    }
  }
  assert.equal(parse("https://1.example/").ok, true);
  assert.equal(parse("https://a1.א/").href, "https://a1.xn--4db/");
  assert.equal(parse("https://1.xn--4db.é/").ok, false);
  assert.equal(parse("https://\u{3e8ac}.א/").href, "https://xn--t92s.xn--4db/");
  for (const [value, base, href, origin] of boundaries) {
    const result = parse(value, base);
    assert.equal(result.ok, href !== null);
    assert.deepEqual([result.href ?? null, result.origin ?? null], [href, origin]);
  }
  for (const [value, code] of hostCases) {
    const r = parse(value);
    if (r.ok || r.error.code !== code || r.error.source !== "input" || r.error.state !== "host")
      failures.push([format, "host regression", value, code, r]);
  }
  for (const [host, expected] of [
    ["xn--.test", "xn--.test"],
    ["xn--tda.é", "xn--tda.xn--9ca"],
    ["xn--_-bga.é", "xn--_-bga.xn--9ca"],
    ["\u00adxn--tda.test", "xn--tda.test"],
    ["क्\u200d.test", "xn--11b6iy14e.test"],
  ]) assert.equal(parse("https://" + host).href, "https://" + expected + "/");
  for (const [char, n] of [["é", 679], ["é", 680], ["😀", 4071]]) {
    const raw = "blob:https://example.org/" + char.repeat(n);
    assert.equal(new Link(raw).origin, "https://example.org");
    assert.equal(new Link(raw).href, new URL(raw).href);
    assert.equal(parse(raw + "x".repeat(4097 - [...raw].length)).error.code, "input-limit");
  }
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
    hostRegressions: hostCases.length,
    domains: domains.length,
    formats: ["ESM", "CommonJS", "browser module"],
    failures,
  }),
);
if (failures.length) process.exitCode = 1;
