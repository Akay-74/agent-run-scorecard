"use strict";
const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

function harness() {
  const ids = new Map();
  const posts = [];
  const downloads = [];
  const reports = ["false_done", "verified", "false_done"];
  function element() {
    return {value: "", files: [], children: [], listeners: {}, disabled: false,
      addEventListener(event, run) { this.listeners[event] = run; },
      reset() {}, click() {},
      append(child) { this.children.push(child); },
      prepend(child) { this.children.unshift(child); },
      replaceChildren() { this.children = []; }};
  }
  const $ = id => {
    if (!ids.has(id)) ids.set(id, element());
    return ids.get(id);
  };
  vm.runInNewContext(fs.readFileSync("app.js", "utf8"), {
    document: {getElementById: $, createElement: element}, TextDecoder, Blob,
    URL: {createObjectURL: blob => { downloads.push(blob); return "blob:test"; }},
    setTimeout() {},
    async fetch(path, options) {
      if (path === "/example.json") return {ok: true, json: async () => require("../example.json")};
      posts.push(JSON.parse(options.body));
      const route = reports.shift();
      return {ok: true, json: async () => ({route, decisions: [], digest: route})};
    },
  });
  const fire = async (id, event) => $(id).listeners[event]({preventDefault() {}});
  async function upload(bytes) {
    const buffer = Uint8Array.from(bytes);
    $("file").files = [{name: "kits.csv", size: buffer.byteLength, arrayBuffer: async () => buffer.buffer}];
    await fire("file", "change");
  }
  return {$, posts, downloads, fire, upload};
}

test("file recovery preserves original bytes and exports chronological decisions without CSV contents", async () => {
  const {$, posts, downloads, fire, upload} = harness();
  await fire("load", "click");
  await fire("case", "submit");
  const csv = "\ufeffkit,count\r\nhammer,2\r\ndrill,1\r\nchisel,1\r\n";
  await upload(new TextEncoder().encode(csv));
  await fire("case", "submit");
  assert.equal(posts[1].witness.csv_text, csv);
  assert.equal(posts[1].witness.filename, "kits.csv");
  assert.equal($("claim").disabled, true);
  await fire("download", "click");
  const json = await downloads[0].text();
  assert.deepEqual(JSON.parse(json).attempts.map(a => a.route), ["false_done", "verified"]);
  assert.ok(!json.includes("chisel"));
  assert.ok(!json.includes("csv_text"));
});

test("invalid upload keeps prior input; manual CSV edits replace file data", async () => {
  const {$, posts, fire, upload} = harness();
  await fire("load", "click");
  const old = $("csv").value;
  await upload([255, 254]);
  assert.equal($("csv").value, old);
  assert.match($("error").textContent, /valid UTF-8/);
  await upload(new TextEncoder().encode("kit,count\r\nbrush,2\r\n"));
  $("csv").value = "kit,count\nbrush,3\n";
  await fire("csv", "input");
  await fire("case", "submit");
  assert.equal(posts[0].witness.csv_text, $("csv").value);
  await fire("reset", "click");
  assert.equal($("download").disabled, true);
  assert.equal($("attempts").children.length, 0);
});
