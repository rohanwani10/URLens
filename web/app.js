const $ = (id) => document.getElementById(id);
const publicLinks = JSON.parse($("public-links").textContent);
const examples = [
  [
    "Normalization",
    "HTTPS://Example.com:443/docs/../guide?q=urlens#intro",
    "",
    "https://example.com/guide?q=urlens#intro",
  ],
  ["Loopback", "http://0x7f.1:80/admin", "", "http://127.0.0.1/admin"],
  [
    "International",
    "https://bücher.example/café",
    "",
    "https://xn--bcher-kva.example/caf%C3%A9",
  ],
  [
    "Relative",
    "../images/icon.svg",
    "https://docs.example.org/v1/css/",
    "/v1/images/icon.svg",
  ],
  ["Invalid port", "https://example.org:65536/", "", "https://example.org/"],
];
const views = [
  "Parser Inspector",
  "Differential Matrix",
  "State Machine",
  "Policy Studio",
  "Equivalence Lab",
  "Evidence Viewer",
  "Precision Dashboard",
];
const icons = [
  "M4 5h16M4 12h10M4 19h16M18 10l3 2-3 2",
  "M3 4h18v16H3zM3 10h18M12 4v16",
  "M4 3h6v6H4zM14 15h6v6h-6zM7 9v9h7",
  "M12 2l9 4v6q0 6-9 10-9-4-9-10V6zM8 12l3 3 5-6",
  "M4 8h16M4 16h16",
  "M5 2h9l5 5v15H5zM14 2v6h5M9 12h6M9 16h5",
  "M4 19V9M12 19V4M20 19v-6",
];
let proof,
  section = 0,
  generation = 0,
  analysisId = 0;
function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function button(label, fn, cls) {
  const b = el("button", label, cls);
  b.type = "button";
  b.onclick = fn;
  return b;
}
function card(title, ...nodes) {
  const box = el("article");
  box.append(el("h3", title), ...nodes);
  return box;
}
function fields(values) {
  const list = el("dl");
  for (const [key, v] of Object.entries(values)) {
    list.append(
      el("dt", key),
      el("dd", v === null ? "null" : v === "" ? '""' : String(v)),
    );
  }
  return list;
}
async function api(route, data) {
  const res = await fetch(
    "/api/" + route,
    data
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data),
        }
      : {},
  );
  if (!res.ok)
    throw Error(
      "Request rejected. Check URL length and the list of ASCII hostnames.",
    );
  return res.json();
}
const labels = [
  "Inspector",
  "Runtimes",
  "Trace",
  "Policy",
  "Compare",
  "Evidence",
  "Tests",
];
const paths = [
  "M4 7h16m-4-4 4 4-4 4M20 17H4m4-4-4 4 4 4",
  "M4 5h10a6 6 0 0 1 0 12H5m4-4-4 4 4 4",
  "M2 12h20M12 2a10 10 0 1 0 0 20 10 10 0 1 0 0-20m0 0q-9 10 0 20 9-10 0-20",
  "M4 4v12q0 3 3 3h13m-5-5 5 5-5 5M4 8h10m-4-4 4 4-4 4",
  "M12 3 2 20h20L12 3zm0 6v5m0 3v.1",
  "M8 8 4 12l4 4m8-8 4 4-4 4M14 4l-4 16",
  "M3 5l5 14 4-10 4 10 5-14M2 5h4m12 0h4",
  "M12 22S4 14 4 9a8 8 0 1 1 16 0c0 5-8 13-8 13zm0-16a3 3 0 1 0 .01 6A3 3 0 0 0 12 6",
  "M2 8q0-3 4-3h12q4 0 4 3v8q0 3-4 3H6q-4 0-4-3zM10 9l5 3-5 3z",
  "M3 19 7 5l3 10 6-10-3 14m4 0h5",
];
function symbol(d) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const p = document.createElementNS(svg.namespaceURI, "path");
  p.setAttribute("d", d);
  svg.append(p);
  return svg;
}
function setOptions(open) {
  $("options").hidden = !open;
  $("toggle").setAttribute("aria-expanded", String(open));
}
function expandExamples(show) {
  $("library").classList.toggle("expanded", show);
  $("expandExamples").textContent = show ? "Show less" : "Show all";
  $("expandExamples").setAttribute("aria-expanded", String(show));
}
$("expandExamples").onclick = () =>
  expandExamples(!$("library").classList.contains("expanded"));
function preset(item) {
  expandExamples(false);
  const [name, url, base, other] = item;
  for (const b of document.querySelectorAll(".presets button"))
    b.setAttribute("aria-pressed", String(b.dataset.name === name));
  const active = document.querySelector(".presets [aria-pressed=true]");
  if (active && $("library").scrollWidth > $("library").clientWidth) {
    $("library").scrollLeft +=
      active.getBoundingClientRect().left -
      $("library").getBoundingClientRect().left;
  }
  $("url").value = url;
  $("base").value = base;
  $("other").value = other;
  $("allow").value = "";
  if (section === 6) section = 0;
  setOptions(!!base || section === 4);
  run();
}
function output(r) {
  $("status").textContent = r.ok ? "Parsed" : "Rejected";
  $("status").className = r.ok ? "good" : "bad";
  $("outputLabel").textContent = r.ok ? "Normalized URL" : "Parse error";
  const href = $("href"),
    legend = $("legend");
  href.replaceChildren();
  legend.replaceChildren();
  if (!r.ok) {
    href.textContent = r.error.code;
    legend.textContent = r.error.source + " / " + r.error.state;
    return;
  }
  const rec = r.record;
  const parts = [];
  const add = (name, value) => {
    if (value) parts.push([name, value]);
  };
  add("scheme", rec.scheme + ":" + (rec.hostname !== null ? "//" : ""));
  if (rec.hostname !== null) {
    if (rec.username || rec.password)
      add(
        "credentials",
        rec.username + (rec.password ? ":" + rec.password : "") + "@",
      );
    add("hostname", rec.hostname);
    if (rec.port) add("port", ":" + rec.port);
  }
  add(
    "pathname",
    (!rec.opaque && rec.hostname === null && rec.pathname.startsWith("//")
      ? "/."
      : "") + rec.pathname,
  );
  if (rec.query !== null) add("query", "?" + rec.query);
  if (rec.fragment !== null) add("fragment", "#" + rec.fragment);
  for (const [name, value] of parts) {
    const piece = el("span", value, name);
    href.append(piece);
    const label = button(
      name,
      () => {
        if (section !== 0) select(0);
        const target = $("out").querySelector('[data-field="' + name + '"]');
        if (target) {
          target.scrollIntoView({ block: "nearest" });
          target.focus({ preventScroll: true });
        }
      },
      "key " + name,
    );
    label.prepend(el("i"));
    label.onmouseenter = () => piece.classList.add("lit");
    label.onmouseleave = () => piece.classList.remove("lit");
    legend.append(label);
  }
}
function inspector(r) {
  if (!r.ok) return card("Parse error", fields(r.error));
  const rec = r.record;
  const components = card("URL components");
  const all = {
    scheme: rec.scheme,
    hostname: rec.hostname,
    port: rec.port,
    pathname: rec.pathname,
    query: rec.query,
    fragment: rec.fragment,
    origin: r.origin,
  };
  if (rec.username || rec.password)
    all.credentials = rec.username + (rec.password ? ":" + rec.password : "");
  const list = fields(all);
  for (const key of list.querySelectorAll("dt")) {
    const name = key.textContent;
    key.dataset.field = name;
    key.className = name;
    key.tabIndex = -1;
    key.prepend(el("i"));
    if (all[name] === null || (all[name] === "" && name === "port")) {
      key.nextElementSibling.textContent = "—";
      key.nextElementSibling.className = "empty";
    }
  }
  const more = el("details");
  more.append(
    el("summary", "More fields"),
    fields({
      username: rec.username,
      password: rec.password,
      opaque: rec.opaque,
      searchParams: r.searchParams,
    }),
  );
  components.append(list, more);
  return components;
}
function summaryCard(c) {
  const wrap = card("Quick checks");
  const verdict = proof.policy.decision;
  function row(i, name, value, cls) {
    const b = button("", () => select(i), "check");
    b.append(
      symbol(icons[i]),
      el("span", name),
      el("strong", value, cls),
      symbol("M9 5l7 7-7 7"),
    );
    wrap.append(b);
  }
  row(
    3,
    "Static policy",
    verdict === "allow" ? "Allow" : "Block",
    verdict === "allow" ? "good" : "bad",
  );
  row(
    4,
    "Equivalence",
    !c
      ? "Add URL"
      : c.equal === null
        ? "Invalid"
        : c.equal
          ? "Match"
          : "Different",
    !c || c.equal === null ? "neutral" : c.equal ? "good" : "warn",
  );
  if (proof.policy.reasons.length)
    wrap.append(el("code", proof.policy.reasons.join(" · "), "reason"));
  return wrap;
}

async function run() {
  const id = ++analysisId;
  $("notice").textContent = "Analyzing…";
  try {
    const p = await api("analyze", {
      url: $("url").value,
      base: $("base").value || null,
      other: $("other").value || null,
      allow: $("allow")
        .value.split(",")
        .map((s) => s.trim())
        .filter(Boolean),
    });
    if (id !== analysisId) return;
    proof = p;
    $("notice").textContent = "";
    render();
  } catch (e) {
    if (id === analysisId) $("notice").textContent = e.message;
  }
}
function policy() {
  const { decision, reasons } = proof.policy;
  return card(
    "Destination policy",
    el("strong", decision.toUpperCase(), decision === "block" ? "bad" : "good"),
    el("p", reasons.join(" · ") || "All static checks passed."),
    button("Edit policy →", () => select(3)),
  );
}
function simulation(caseId) {
  const area = el("textarea");
  area.setAttribute("aria-label", "Simulated DNS and redirect observations");
  const outcome = el("div");
  outcome.setAttribute("aria-live", "polite");
  let version = 0;
  area.oninput = () => {
    ++version;
    outcome.textContent = "Edited. Run again to check this version.";
  };
  async function check() {
    const id = ++version;
    outcome.textContent = "Evaluating observations...";
    try {
      const res = await fetch("/api/simulate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: area.value,
      });
      const data = await res.json();
      if (id !== version) return;
      if (!res.ok) {
        outcome.textContent =
          "Invalid scenario. Check the JSON, hostnames and redirect limit (0–5).";
        return;
      }
      outcome.replaceChildren(
        el(
          "strong",
          "SIMULATED " + data.decision.toUpperCase(),
          data.decision === "block" ? "bad" : "good",
        ),
        el("p", data.reason || "All supplied observations passed."),
      );
      for (const { index, ...hop } of data.hops)
        outcome.append(el("h3", "Hop " + (index + 1)), fields(hop));
    } catch {
      if (id === version) outcome.textContent = "Simulation unavailable.";
    }
  }
  const picker = el("select");
  picker.setAttribute("aria-label", "Security regression scenario");
  picker.append(new Option("Choose a security scenario", ""));
  let cases = [];
  function useCase(id) {
    const item = cases.find((item) => item.id === id);
    if (!item) return;
    picker.value = id;
    area.value = JSON.stringify(item.scenario, null, 2);
    check();
  }
  picker.onchange = () => useCase(picker.value);
  async function loadScenario(redirect) {
    picker.value = "";
    const id = ++version;
    try {
      const scenario = await fetch("/assets/rebinding.json").then((r) =>
        r.json(),
      );
      if (id !== version) return;
      if (redirect) {
        scenario.observations[0].location = "https://10.0.0.5/private";
        scenario.observations.pop();
      }
      area.value = JSON.stringify(scenario, null, 2);
      check();
    } catch {
      if (id === version) outcome.textContent = "Example unavailable.";
    }
  }
  const box = card(
    "SSRF simulation",
    el("p", "Separate scenario with simulated DNS and HTTP."),
    button("DNS rebinding", () => loadScenario(false)),
    button("Private redirect", () => loadScenario(true)),
    picker,
    area,
    button("Run simulation", check),
    outcome,
  );
  box.className = "simulation";
  if (!caseId) loadScenario(false);
  const initial = version;
  fetch("/assets/security.json")
    .then((r) => r.json())
    .then((rows) => {
      cases = rows;
      for (const row of rows)
        picker.append(new Option(row.group + " · " + row.label, row.id));
      if (caseId && initial === version) useCase(caseId);
    })
    .catch(() => {
      picker.disabled = true;
      picker.options[0].textContent = "Scenario file unavailable";
    });
  return box;
}
function securityDashboard(report) {
  const rows = el("div", null, "securityRows");
  for (const item of report.cases) {
    const row = el("div");
    row.append(
      el("span", item.group),
      button(item.label, () => {
        selectedCase = item.id;
        select(3);
        document
          .querySelector(".simulation")
          ?.scrollIntoView({ block: "start" });
      }),
      el("strong", item.status, item.status === "passed" ? "good" : "bad"),
    );
    rows.append(row);
  }
  const panel = card(
    "SSRF security coverage",
    el(
      "p",
      report.passed +
        " / " +
        report.cases.length +
        " offline regressions passed. Select a case to replay it in Policy Studio.",
    ),
    rows,
    el("p", "Offline only. Live DNS, TLS, egress and patching are unverified."),
  );
  panel.className = "securityPanel";
  return panel;
}
let selectedCase;
function trace(full) {
  const list = el("div", null, "steps");
  const states = proof.result.trace;
  states.slice(0, full ? states.length : 4).forEach((s, i) => {
    const item = el("code");
    item.append(
      el("span", String(i + 1).padStart(2, "0")),
      el("i"),
      el("b", s),
    );
    list.append(item);
  });
  const box = card("Execution trace", list);
  if (!full)
    box.append(
      button("View all " + states.length + " steps →", () => select(2)),
    );
  else {
    const slider = el("input");
    slider.type = "range";
    slider.min = 1;
    slider.max = states.length;
    slider.value = 1;
    slider.setAttribute("aria-label", "Trace step");
    const label = el("p");
    slider.oninput = () => {
      const i = Number(slider.value) - 1;
      list.querySelector(".active")?.classList.remove("active");
      list.children[i].classList.add("active");
      list.children[i].scrollIntoView({ block: "nearest" });
      label.textContent =
        "Step " + (i + 1) + " of " + states.length + "  /  " + states[i];
    };
    box.append(label, slider);
    slider.oninput();
  }
  return box;
}
function select(i) {
  section = i;
  setOptions(i === 4 || !!$("base").value || (i === 3 && !!$("allow").value));
  render();
}
async function render() {
  const id = ++generation;
  const out = $("out");
  out.replaceChildren();
  Array.from($("nav").children).forEach((b, i) => {
    b.classList.toggle("selected", i === section);
    b.setAttribute("aria-pressed", String(i === section));
  });
  $("mobileView").value = String(section);
  out.dataset.view = section;
  if (!proof) return;
  const { result: r, comparison: c } = proof;
  output(r);
  try {
    if (section === 0) {
      const side = el("div", null, "stack");
      side.append(summaryCard(c), trace(false));
      out.append(inspector(r, c), side);
    } else if (section === 1) {
      out.textContent = "Comparing runtimes…";
        const { url, base } = proof.request;
        const [rows, { compareBrowser }] = await Promise.all([
          api("matrix", proof.request),
          import("/developers/browser.js"),
        ]);
      if (id !== generation) return;
      out.replaceChildren();
        const { native, differences, serialized, compatibleHref } =
          compareBrowser(url, base, r);
        const browser = card(
          "This browser",
          el("p", differences.length
            ? "Differs on " + differences.join(", ")
            : "Matches URLens on the original input"),
          fields({
            "Browser URL": native?.href ?? "Rejected",
            "Browser origin": native?.origin ?? "Unavailable",
            "URLens URL": r.href ?? "Rejected",
            "URLens origin": r.origin ?? "Unavailable",
          }),
        );
        browser.id = "browser-result";
        if (r.ok) {
          browser.append(el("p", compatibleHref
            ? "The absolute URL preserves both the URL and origin strings in this browser."
            : "This browser cannot reproduce both strings from the absolute URL."));
          if (!compatibleHref)
            browser.append(fields({
              "Reparsed URL": serialized?.href ?? "Rejected",
              "Reparsed origin": serialized?.origin ?? "Unavailable",
            }));
        }
        out.append(browser);
      for (const [name, row] of Object.entries(rows))
        out.append(
          card(
            name + "  /  " + row.version,
            el(
              "p",
              row.version === "unavailable"
                ? "Runtime unavailable"
                : row.delta.length
                  ? row.differences.map(d => d.field + " (" + d.severity + ") " + d.guidance).join(" ")
                  : row.uncompared?.length ? "Matches compared fields. Unavailable: " + row.uncompared.join(", ") : "Matches SpecCore",
            ),
            fields(row.result),
          ),
        );
    } else if (section === 2)
      out.append(trace(true), card("Result", fields(r.record || r.error)));
    else if (section === 3)
      out.append(
        policy(),
        card(
          "Static rules",
          el(
            "p",
            "HTTPS ? Default port ? No credentials, IP literals or local names",
          ),
          fields({
            allowlist: proof.request.allow.join(", ") || "Unrestricted",
          }),
        ),
        simulation(selectedCase),
      );
    else if (section === 4)
      out.append(
        card(
          !c
            ? "Enter a comparison above"
            : c.equal === null
              ? "Invalid pair"
              : c.equal
                ? "Equivalent"
                : "Different",
          fields({
            first: r.href ?? r.error?.code,
            second: c?.second.href ?? c?.second.error?.code ?? "No comparison",
          }),
          el("code", c?.differences.join(", ")),
        ),
        card(
          "Comparison result",
          fields(c?.second.record || c?.second.error || {}),
        ),
      );
    else if (section === 5) {
      const area = el("textarea");
      area.value = JSON.stringify(proof, null, 2);
      area.setAttribute("aria-label", "Evidence JSON");
      const message = el(
        "p",
        "Contains raw inputs. Remove secrets before sharing.",
      );
      area.oninput = () => {
        message.textContent = "Edited. Verify this version before sharing.";
      };
      out.append(
        card(
          "Replay evidence",
          area,
          button("Verify JSON", async () => {
            const submitted = area.value;
            message.textContent = "Checking...";
            try {
              const response = await fetch("/api/replay", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: submitted,
              });
              const result = await response.json();
              if (area.value === submitted)
                message.textContent = !response.ok
                  ? "Invalid evidence"
                  : result.verified
                    ? "Verified"
                    : "Mismatch";
            } catch {
              if (area.value === submitted)
                message.textContent = "Replay unavailable";
            }
          }),
          button("Download", () => {
            const a = el("a");
            a.href = URL.createObjectURL(
              new Blob([area.value], { type: "application/json" }),
            );
            a.download = "urlens.json";
            a.click();
            setTimeout(() => URL.revokeObjectURL(a.href), 1000);
          }),
          message,
        ),
        card("SHA-256 · original analysis", el("code", proof.sha256)),
      );
    } else {
      const data = await api("report");
      if (id !== generation) return;
      if (!data.wpt || !data.branches) {
        out.textContent = data.status || "Verification " + data.suite;
        return;
      }
      const { passed, unsupported, failures } = data.wpt;
      if (data.security) out.append(securityDashboard(data.security));
      out.append(
        card(
          "Web Platform Tests",
          fields({
            passed,
            unsupported,
            "IDNA passed": data.idna?.passed ?? "Unmeasured",
            "IDNA failures": data.idna?.failures.length ?? "Unmeasured",
            "JS URL cases per build":
              data.javascript?.constructors ?? "Unmeasured",
            "JS IDNA cases per build": data.javascript?.domains ?? "Unmeasured",
            "JS failures": data.javascript?.failures.length ?? "Unmeasured",
            failed: failures.length,
            revision: data.revision,
          }),
          el("code", failures.length ? JSON.stringify(failures) : ""),
          el(
            "code",
            data.idna?.failures.length
              ? JSON.stringify(data.idna.failures)
              : "",
          ),
        ),
        card(
          "Last verification",
          fields({
            suite: data.suite,
            "Pytest cases": data.pytest?.tests ?? "Unmeasured",
            "Fuzz cases": data.fuzz?.passed ?? "Unmeasured",
            "Guided comparisons": data.guided?.passed ?? "Unmeasured",
            ...Object.fromEntries(
              Object.entries(data.mutation?.families || {}).map(([key, v]) => [
                key,
                v.killed + " / " + v.total,
              ]),
            ),
            UTC: data.utc,
            ...Object.fromEntries(
              Object.entries(data.branches).map(([k, v]) => [
                k + " branches",
                v.join(" / "),
              ]),
            ),
            mutants: data.mutation
              ? data.mutation.killed + " / " + data.mutation.total
              : "Unmeasured",
          }),
        ),
      );
    }
  } catch (e) {
    if (id === generation) out.textContent = e.message;
  }
}
views.forEach((v, i) => {
  const b = button(labels[i], () => select(i));
  b.title = v;
  b.prepend(symbol(icons[i]));
  $("nav").append(b);
  $("mobileView").append(new Option(v, i));
});
$("mobileView").onchange = () => select(Number($("mobileView").value));
$("toggle").onclick = () => setOptions($("options").hidden);
$("clear").onclick = () => {
  for (const id of ["url", "base", "other", "allow"]) $(id).value = "";
  $("form").oninput();
  $("url").focus();
};
let exampleIndex = 0;
for (const [id, items] of [
  ["examples", examples],
  ["public", publicLinks],
]) {
  for (const item of items) {
    const b = button(item[0], () => preset(item));
    b.dataset.name = item[0];
    b.title = item[4] || item[1];
    b.prepend(symbol(paths[exampleIndex++]));
    b.append(symbol("M7 4l12 8-12 8z"));
    $(id).append(b);
  }
}
$("count").textContent = String(exampleIndex);
$("form").onsubmit = (e) => {
  e.preventDefault();
  run();
};
$("form").oninput = () => {
  ++analysisId;
  document
    .querySelectorAll(".presets button")
    .forEach((b) => b.setAttribute("aria-pressed", "false"));
  $("notice").textContent = "Inputs changed. Analyze to update results.";
};
$("copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText($("href").textContent);
    $("copy").lastElementChild.textContent = "Copied";
    setTimeout(() => ($("copy").lastElementChild.textContent = "Copy"), 1200);
  } catch {
    $("notice").textContent = "Select the output to copy manually.";
  }
};
preset(examples[0]);
