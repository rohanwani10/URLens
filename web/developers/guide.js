import { parse } from "./urlens.js";
const $ = (id) => document.getElementById(id);
const moduleSample =
  'import { URL as Link } from "urlens-parser";\n\nconst page = new Link("../guide", "https://Example.org:443/docs/start");\nconsole.log(page.href);';
const snippets = {
  Python: [
    "Python 3.12+. Run from the extracted distribution directory. The only parser dependency is idna.",
    "python -m pip install ./urlens_parser-1.1.0-py3-none-any.whl",
    'from urlens import URL\n\npage = URL("../guide", "https://Example.org:443/docs/start")\nprint(page.href)',
    "FastAPI endpoint returning a normalized URL or a structured error.",
    'from fastapi import FastAPI, HTTPException\nfrom urlens import parse\n\napp = FastAPI()\n\n@app.get("/normalize")\ndef normalize(value: str):\n    result = parse(value)\n    if not result["ok"]:\n        raise HTTPException(422, result["error"])\n    return {"href": result["href"]}',
  ],
  JavaScript: [
    "Use Node 22.14+ or a modern bundler. Install the archive from dist.",
    "npm install ./urlens-parser-1.1.0.tgz",
    moduleSample,
    "Validate an Express request parameter without making an outbound request.",
    'import { parse } from "urlens-parser";\n\nexport function normalize(req, res) {\n  const result = parse(req.body.value);\n  if (!result.ok) return res.status(422).json(result.error);\n  return res.json({ href: result.href });\n}',
  ],
  TypeScript: [
    "Types are included for ESM and CommonJS. Use NodeNext or bundler resolution.",
    "npm install ./urlens-parser-1.1.0.tgz",
    moduleSample.replace("page =", "page: Link ="),
    "Narrow the result type before reading a record or error.",
    'import { parse } from "urlens-parser";\n\nexport function describe(input: string): string {\n  const result = parse(input);\n  return result.ok ? result.href : result.error.code;\n}',
  ],
  Browser: [
    "Copy these files from the submission into your static directory. Serve over HTTP and use a module script.",
    "web/developers/urlens.js\nweb/developers/browser.js\nweb/developers/NOTICES.txt",
    moduleSample.replace("urlens-parser", "./urlens.js"),
    "Display the absolute URL only when this browser preserves its URL and origin strings. This checks compatibility only.",
    'import { parse } from "./urlens.js";\nimport { compareBrowser } from "./browser.js";\n\nconst input = "http:/";\nconst base = "http://a/a";\nconst result = parse(input, base);\nconst check = compareBrowser(input, base, result);\ndocument.querySelector("output").textContent =\n  check.compatibleHref ?? "No matching browser URL";',
  ],
};
function show(name) {
  ["requirements", "install", "sample", "recipeName", "recipe"].forEach(
    (id, i) => ($(id).textContent = snippets[name][i]),
  );
  for (const tab of $("tabs").children)
    tab.setAttribute("aria-pressed", String(tab.textContent === name));
}
for (const name of Object.keys(snippets)) {
  const button = document.createElement("button");
  button.textContent = name;
  button.onclick = () => show(name);
  $("tabs").append(button);
}
show("Python");
function render() {
  const result = parse($("input").value, $("base").value || null);
  $("status").textContent = result.ok ? result.href : result.error.code;
  $("result").textContent = JSON.stringify(result, null, 2);
}
$("input").oninput = $("base").oninput = render;
$("invalid").onclick = () => {
  $("input").value = "https://example.org:99999";
  render();
};
$("reset").onclick = () => {
  for (const id of ["input", "base"]) $(id).value = $(id).defaultValue;
  render();
};
for (const b of document.querySelectorAll("[data-copy]"))
  b.onclick = async () => {
    try {
      await navigator.clipboard.writeText($(b.dataset.copy).textContent);
      b.textContent = "Copied";
    } catch {
      b.textContent = "Select code manually";
    }
    setTimeout(() => (b.textContent = "Copy"), 1800);
  };
render();
