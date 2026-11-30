"use strict";
const $ = id => document.getElementById(id);
const form = $("case");
const history = $("attempts");
const fixed = ["claim", "mode", "contract"];
const runs = [];
const fileHint = "Or paste the witness below. Nothing leaves this computer.";
let originalCsv = null;
const friendly = {verified: "Verified", false_done: "False done", escalate: "Needs review"};

function lock(on) {
  for (const id of fixed) $(id).disabled = on;
  $("load").disabled = on;
}
function error(message) { $("error").textContent = message; }
function reset() {
  form.reset();
  history.replaceChildren();
  runs.length = 0;
  originalCsv = null;
  $("file-note").textContent = fileHint;
  $("download").disabled = true;
  lock(false);
  error("");
  $("status").textContent = "Nothing evaluated yet. Load the sample or enter your own synthetic case.";
}
$("csv").addEventListener("input", () => {
  originalCsv = null;
  $("file").value = "";
  $("file-note").textContent = fileHint;
});
$("file").addEventListener("change", async () => {
  const file = $("file").files[0];
  if (!file) return;
  error("");
  for (const id of ["file", "csv", "observed", "evaluate", "load", "reset"]) $(id).disabled = true;
  try {
    if (!/\.csv$/i.test(file.name) || file.name.length > 160 || file.size > 48000) {
      throw new Error("Choose a CSV file with a short name and at most 48,000 bytes.");
    }
    const bytes = await file.arrayBuffer();
    let decoded;
    try {
      decoded = new TextDecoder("utf-8", {fatal: true, ignoreBOM: true}).decode(bytes);
    } catch {
      throw new Error("CSV must be valid UTF-8. Previous evidence is unchanged.");
    }
    $("observed").value = file.name;
    $("csv").value = decoded;
    originalCsv = decoded;
    $("file-note").textContent = "Read " + file.name + " (" + file.size + " bytes) locally.";
  } catch (e) {
    $("file").value = "";
    error(e.message || "Could not read the CSV. Previous evidence is unchanged.");
  } finally {
    for (const id of ["file", "csv", "observed", "evaluate", "reset"]) $(id).disabled = false;
    lock(runs.length > 0);
  }
});

$("download").addEventListener("click", () => {
  if (!runs.length) return;
  const trace = {
    schema: "agent-run-scorecard/trace-v1", expected: runs[0].expected,
    note: "Synthetic evidence. Declared provenance. Hashes verify identity, not origin.",
    attempts: runs.map(({expected, ...run}) => run),
  };
  const url = URL.createObjectURL(new Blob([JSON.stringify(trace, null, 2) + "\n"],
    {type: "application/json"}));
  const link = document.createElement("a");
  link.href = url;
  link.download = "scorecard-trace.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
function add(tag, value, parent) {
  const el = document.createElement(tag);
  el.textContent = value;
  parent.append(el);
  return el;
}

$("reset").addEventListener("click", reset);
$("load").addEventListener("click", async () => {
  for (const id of ["load", "evaluate", "reset", "file"]) $(id).disabled = true;
  try {
    const response = await fetch("/example.json");
    if (!response.ok) throw new Error("Could not load the sample.");
    const data = await response.json();
    originalCsv = null;
    $("file").value = "";
    $("file-note").textContent = fileHint;
    $("claim").value = data.claim;
    $("expected").value = data.expected.filename;
    $("rows").value = data.expected.row_count;
    $("columns").value = data.expected.columns.join(",");
    $("observed").value = data.witness.filename;
    $("origin").value = data.witness.origin;
    $("csv").value = data.witness.csv_text;
    error("");
  } catch (e) { error(e.message); }
  finally { for (const id of ["load", "evaluate", "reset", "file"]) $(id).disabled = false; }
});

form.addEventListener("submit", async event => {
  event.preventDefault();
  error("");
  const data = {
    mode: $("mode").value, claim: $("claim").value,
    expected: {filename: $("expected").value.trim(), row_count: Number($("rows").value),
      columns: $("columns").value.split(",").map(v => v.trim())},
    witness: {filename: $("observed").value.trim(), origin: $("origin").value, csv_text: originalCsv ?? $("csv").value},
  };
  lock(true);
  $("status").textContent = "Evaluating attempt…";
  for (const id of ["evaluate", "reset", "load", "file", "csv", "observed", "origin"]) $(id).disabled = true;
  try {
    const response = await fetch("/evaluate", {
      method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(data),
    });
    const report = await response.json();
    if (!response.ok) throw new Error(report.error || "Evaluation failed.");
    const card = document.createElement("article");
    card.className = "result " + report.route;
    const title = friendly[report.route];
    const attempt = runs.length + 1;
    runs.push({attempt, expected: data.expected, mode: data.mode, origin: data.witness.origin, ...report});
    $("download").disabled = false;
    add("h3", "Attempt " + attempt + " · " + title, card);
    const list = document.createElement("ol");
    for (const item of report.decisions) {
      const line = document.createElement("li");
      add("strong", item.kind + ": " + item.outcome, line);
      add("span", item.reason, line);
      list.append(line);
    }
    card.append(list);
    if (report.digest) add("code", "SHA-256 " + report.digest, card);
    history.prepend(card);
    $("status").textContent = "Latest: " + title + ". Earlier attempts are unchanged.";
  } catch (e) {
    error(e.message || "Could not evaluate.");
    $("status").textContent = "No new attempt was recorded.";
  } finally {
    for (const id of ["evaluate", "reset", "file", "csv", "observed", "origin"]) $(id).disabled = false;
    lock(runs.length > 0);
  }
});
