"use strict";

const $ = id => document.getElementById(id);
// Three recorded, synthetic Atlas runs from the free dashboard.
const samples = [
  {label:"Restored answer", status:"pass", retained:4, losses:0, unknown:false},
  {label:"Capture gap", status:"block", retained:3, losses:1, unknown:true},
  {label:"Context truncation", status:"block", retained:3, losses:1, unknown:false}
].map(row => ({...row, expected:4, assessed:4, support:1}));

let selected;
const statusNames = {pass:"Passed", block:"Blocked", warn:"Warning"};
function el(tag, text, className = "") {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = text;
  return node;
}

function metrics(r) {
  const summary = el("dl", "");
  const rows = [
    ["Requirements kept", r.retained + " of " + r.expected],
    ["Requirements assessed", r.assessed + " of " + r.expected],
    ["New losses", r.losses],
    ["Answer support", r.support == null ? "Unavailable" : (100 * r.support).toFixed(1).replace(/\.0$/, "") + "%"],
    ["Evidence integrity", r.unknown ? "Unknown" : "Assessed"]
  ];
  for (const [label, value] of rows) {
    const row = el("div", "", "metric");
    row.append(el("dt", label), el("dd", value));
    summary.append(row);
  }
  return summary;
}

function badge(r) {
  return el("span", statusNames[r.status], "status " + r.status);
}

function report(id, r) {
  const heading = el("div", "", "row");
  heading.append(el("h3", r.label), badge(r));
  $(id).replaceChildren(heading, metrics(r));
}

function select(r, button) {
  selected = r;
  for (const item of $("list").children) item.setAttribute("aria-pressed", String(button === item));
  report("detail", r);
}

for (const row of samples) {
  const button = el("button", "", "entry");
  const name = el("span", row.label);
  name.append(el("small", row.retained + " of " + row.expected + " fields kept"));
  button.append(name, badge(row));
  button.onclick = () => select(row, button);
  $("list").append(button);
}
select(samples[0], $("list").firstElementChild);
$("history").hidden = false;

$("preview").onclick = () => {
  report("report", selected);
  $("history").hidden = $("welcome").hidden = true;
  $("viewer").hidden = false;
  $("return").focus();
};

$("return").onclick = () => {
  $("viewer").hidden = true;
  $("history").hidden = $("welcome").hidden = false;
  $("preview").focus();
};
