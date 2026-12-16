const fs = require("node:fs"),
  assert = require("node:assert/strict"),
  vm = require("node:vm"),
  cp = require("node:child_process");
const data = JSON.parse(
  cp.execFileSync(
    process.env.PYTHON || "python",
    [
      "-c",
      `import app,tempfile,json
from pathlib import Path
with tempfile.TemporaryDirectory() as folder:
    app.DATA=Path(folder)
    app.DEMO=True
    print(json.dumps(app.state(('test','admin','Test User'))))`,
    ],
    { encoding: "utf8", maxBuffer: 5000000 },
  ),
);
let els = {};
const ctx = vm.createContext({
  console,
  document: {
    querySelector: (q) =>
      (els[q] ??= { close() {}, showModal() {}, append() {}, style: {} }),
    body: { append() {} },
    addEventListener() {},
  },
  lucide: { createIcons() {} },
  innerWidth: 1200,
  scrollTo() {},
  fetch: async () => ({ ok: true, json: async () => data }),
});
const run = (s) => vm.runInContext(s, ctx);
run(fs.readFileSync("static/app.js", "utf8").replace(/^\uFEFF/, ""));
setImmediate(() => {
  for (let i = 0; i < 12; i++) {
    run("go(" + i + ")");
    assert(els.article.innerHTML.includes(run("names[page]")));
    assert(!els.article.innerHTML.includes("NaN"));
  }
  run('go(1,{mode:"Inferred"})');
  assert(!els.article.innerHTML.includes("Confirmed ·"));
  run("openCompany(1)");
  assert(els.dialog.innerHTML.includes("Opportunity score"));
  run("review(Q[0].id)");
  assert(els.dialog.innerHTML.includes("Approve saved draft"));
  run('go(2); X[0].name="<img src=x onerror=alert(1)>";render()');
  assert(!els.article.innerHTML.includes("<img"));
  run("X=[];D=[];M=[];R=[];P=[];Q=[];V=[];go(0)");
  assert(!els.article.innerHTML.includes("NaN"));
  console.log("12 pages and 5 frontend checks passed");
});
