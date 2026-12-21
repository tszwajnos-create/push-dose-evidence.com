// Run the actual website boot logic against a minimal browser document in Node.
// This is not a full visual/browser test, but catches missing element IDs and
// startup exceptions that a syntax checker alone misses.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const html = fs.readFileSync("index.html", "utf8");
const ids = [...html.matchAll(/\bid="([^"]+)"/g)].map(m => m[1]);
const elements = Object.fromEntries(ids.map(id => [id, {
  textContent: "",
  innerHTML: "",
  value: "",
  disabled: false,
  hidden: false,
  wasRemoved: false,
  addEventListener() {},
  querySelectorAll() { return []; },
  remove() { this.wasRemoved = true; },
  scrollIntoView() {},
}]));
const doc = {
  getElementById(id) { return elements[id] || null; },
  body: { classList: { add() {}, toggle() {}, contains() { return false; } } },
};
const loadJson = name => JSON.parse(fs.readFileSync(name, "utf8"));
const sandbox = {
  document: doc,
  navigator: { clipboard: { writeText: async () => {} } },
  window: {
    location: { href: "https://push-dose-evidence.com/" },
    history: { replaceState() {} },
    alert() {},
  },
  URL,
  Intl,
  console,
  fetch: async (url) => {
    const key = url.replace(/^\.\//, "").split("?")[0];
    return { ok: true, json: async () => loadJson(key) };
  },
};
vm.runInNewContext(fs.readFileSync("app.js", "utf8"), sandbox, { filename: "app.js", timeout: 10000 });
const delay = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  await delay(40);
  const data = loadJson("reports.json");
  const report = data.reports[0];
  assert.ok(elements["hero-date"].textContent.startsWith("Issue: ") && !elements["hero-date"].textContent.includes("Loading"), "Issue date did not load");
  assert.equal(elements["stat-selected"].textContent, String(report.articles.length), "Article count mismatch");
  if (report.articles.length) {
    assert.ok(elements["article-list"].innerHTML.includes("article-card"), "Article cards missing");
    const figures = loadJson("feature_figures.json");
    if (report.articles.some(a => figures[String(a.pmid)]?.figure)) {
      assert.ok(elements["article-list"].innerHTML.includes("feature-graphic"), "Source-linked figures missing");
      assert.ok(elements["article-list"].innerHTML.includes("Abstract data"), "Evidence provenance missing");
    }
  } else {
    assert.ok(elements["article-list"].innerHTML.includes("empty-state"), "Empty issue state missing");
    assert.ok(!elements["article-list"].innerHTML.includes("article-card"), "Empty issue contains article cards");
  }
  assert.ok(elements["static-preview"].wasRemoved, "Static fallback should be removed only after successful JS load");
  console.log("Browser boot smoke test passed: " + report.articles.length + " studies rendered.");
})().catch(e => { console.error(e); process.exitCode = 1; });
