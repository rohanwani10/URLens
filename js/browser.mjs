import { chromium, firefox, webkit } from "playwright";
import { readFileSync, writeFileSync } from "node:fs";
import assert from "node:assert/strict";
import { conflictChanges, unmatchedFields } from "./browser-audit.mjs";

const rows = JSON.parse(readFileSync(0, "utf8"));
const hostCases = JSON.parse(readFileSync(new URL("../tests/host_regressions.json", import.meta.url), "utf8"));
assert.equal(hostCases.length, 1126);
const origin = "http://127.0.0.1:" + process.argv[2];
const observations = rows.map(() => []);
function nodeResult(value, base) {
  try {
    const url = new URL(value, base ?? undefined);
    return [url.href, url.origin];
  } catch (error) {
    if (!(error instanceof TypeError)) throw error;
    return [null, null];
  }
}
for (const engine of [chromium, firefox, webkit]) {
  let browser;
  try {
    browser = await engine.launch();
    const page = await browser.newPage({ serviceWorkers: "block" });
    page.setDefaultTimeout(8000);
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    await page.route("**/*", route => {
      if (new URL(route.request().url()).origin === origin) return route.continue();
      errors.push("Unexpected external request");
      return route.abort();
    });
    await page.goto(origin);
    const samples = await page.evaluate(async rows => {
      const { parse } = await import("/developers/urlens.js");
      const { compareBrowser } = await import("/developers/browser.js");
      const results = [];
      for (const [value, base, python] of rows) {
        const result = parse(value, base);
        const js = [result.href ?? null, result.origin ?? null];
        let native = [null, null];
        try {
          const u = new URL(value, base ?? undefined);
          native = [u.href, u.origin];
        } catch (e) {
          if (!(e instanceof TypeError)) throw e;
        }
        const comparison = compareBrowser(value, base, result);
        let roundTrip = null;
        if (result.ok && URL.canParse(result.href)) {
          const absolute = new URL(result.href);
          roundTrip = [absolute.href, absolute.origin];
        }
        results.push({value, base, python, js, native, comparison, roundTrip});
      }
      return results;
    }, rows);
    assert.equal(samples.length, rows.length);
    const differences = samples.filter(({python, js, native}, index) => {
      observations[index].push(native);
      return [python, js].some(pair => pair.some((v, i) => v !== native[i]));
    });
    console.log(engine.name(), browser.version(), rows.length, "cases,", differences.length, "differences");
    writeFileSync("browser-" + engine.name() + ".json", JSON.stringify(differences, null, 2));
    if (differences.length && process.argv.includes("--strict")) process.exitCode = 1;
    for (const {value, base, python, js, native, comparison, roundTrip} of samples) {
      assert.deepEqual(js, python, JSON.stringify({value, base, js, python}));
      const expected = (python[0] === null) !== (native[0] === null)
        ? ["acceptance"]
        : ["href", "origin"].filter((_, i) => python[i] !== native[i]);
      assert.deepEqual(comparison.differences, expected);
      assert.deepEqual([comparison.native?.href ?? null, comparison.native?.origin ?? null], native);
      assert.deepEqual(comparison.serialized && [comparison.serialized.href, comparison.serialized.origin], roundTrip);
      assert.equal(comparison.compatibleHref,
        roundTrip && roundTrip.every((v, i) => v === python[i]) ? python[0] : null);
    }
    console.log(engine.name(), "raw differences resolved by absolute serialization:",
      differences.filter(row => row.comparison.compatibleHref !== null).length);
    const hosts = await page.evaluate(async cases => {
      const { parse } = await import("/developers/urlens.js");
      const failures = [], differences = [];
      for (const [value, code] of cases) {
        const result = parse(value);
        if (result.ok || result.error.code !== code)
          failures.push({value, code, result});
        try {
          const native = new URL(value);
          differences.push({value, code, href: native.href});
        } catch (error) {
          if (!(error instanceof TypeError)) throw error;
        }
      }
      return { failures, differences };
    }, hostCases);
    writeFileSync("browser-hosts-" + engine.name() + ".json", JSON.stringify(hosts, null, 2));
    console.log(engine.name(), hostCases.length, "host regressions,", hosts.failures.length,
      "SDK failures,", hosts.differences.length, "native acceptances");
    assert.deepEqual(hosts.failures, []);
    if (hosts.differences.length && process.argv.includes("--strict")) process.exitCode = 1;
    const check = async (expected, status) => {
      await page.waitForFunction(([href, state]) =>
        document.querySelector("#href").textContent === href &&
        document.querySelector("#status").textContent === state, [expected, status]);
    };
    await check("https://example.com/guide?q=urlens#intro", "Parsed");
    await page.locator("#url").fill("https://example.org:65536/");
    await page.locator("#form .primary").click();
    await check("port-range", "Rejected");
    await page.locator("#clear").click();
    await page.locator("#url").fill("https://bücher.example/café");
    await page.locator("#form .primary").click();
    await check("https://xn--bcher-kva.example/caf%C3%A9", "Parsed");
    await page.locator('#nav [title="Evidence Viewer"]').click();
    const verify = page.getByRole("button", { name: "Verify JSON" });
    await verify.click();
    await page.getByText("Verified", { exact: true }).waitFor();
    const editor = page.getByLabel("Evidence JSON");
    const proof = JSON.parse(await editor.inputValue());
    proof.result.href = "https://edited.example/";
    await editor.fill(JSON.stringify(proof));
    await verify.click();
    await page.getByText("Mismatch", { exact: true }).waitFor();
    await page.locator('#nav [title="Differential Matrix"]').click();
    const browserResult = page.locator("#browser-result");
    await browserResult.getByText("Matches URLens on the original input").waitFor();
    await page.locator("#url").fill("file://server/C:/x");
    await page.locator("#form .primary").click();
    await check("file://server/C:/x", "Parsed");
    const file = await page.evaluate(() => {
      const u = new URL("file://server/C:/x");
      return [u.href, u.origin];
    });
    await browserResult.getByText("file://server/C:/x", {exact: true}).first().waitFor();
    assert.deepEqual((await browserResult.locator("dd").allTextContents()).slice(0, 4),
      [...file, "file://server/C:/x", "null"]);
    assert.deepEqual(errors, []);
    console.log(engine.name(), "playground passed");
  } catch (error) {
    console.error(engine.name(), error);
    process.exitCode = 1;
  } finally {
    await browser?.close();
  }
}

// Keep platform-specific differences visible. Independently require Node
// agreement and check each field for unanimous browser contradictions.
const failures = [];
const conflicts = [];
for (const [index, [value, base, python]] of rows.entries()) {
  const node = nodeResult(value, base);
  const browsers = observations[index];
  if (browsers.length === 3 && new Set(browsers.map(pair => JSON.stringify(pair))).size > 1) {
    const [chromium, firefox, webkit] = browsers;
    conflicts.push({value, base, python, node, chromium, firefox, webkit});
  }
  for (const field of [0, 1]) {
    if (browsers.length !== 3 || python[field] !== node[field] ||
        (python[field] !== browsers[0][field] &&
         browsers.every(pair => pair[field] === browsers[0][field]))) {
      failures.push({value, base, field, python, node, browsers});
    }
  }
}
writeFileSync("browser-failures.json", JSON.stringify(failures, null, 2));
writeFileSync("browser-conflicts.json", JSON.stringify(conflicts, null, 2));
console.log(conflicts.length, "inputs with conflicting native browser results. See browser-conflicts.json");
if (observations.every(pairs => pairs.length === 3)) {
  const unmatched = rows.flatMap(([value, base, python], index) => {
    const [chromium, firefox, webkit] = observations[index];
    const row = {value, base, python, chromium, firefox, webkit};
    const fields = unmatchedFields(row);
    return fields.length ? [{...row, fields}] : [];
  });
  writeFileSync("browser-unmatched.json", JSON.stringify(unmatched, null, 2));
  console.log(unmatched.length, "inputs with no exact browser match. See browser-unmatched.json");
  if (process.platform === "win32") {
    const expected = JSON.parse(readFileSync(new URL("../tests/browser_windows.json", import.meta.url), "utf8"));
    const changes = conflictChanges(expected, conflicts);
    writeFileSync("browser-changes.json", JSON.stringify(changes, null, 2));
    console.log(changes.length, "changed Windows conflicts. See browser-changes.json");
    if (changes.length) process.exitCode = 1;
  }
}
assert.equal(failures.length, 0, "See browser-failures.json");
console.log("Node and unanimous browser field checks passed");
