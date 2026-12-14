"use strict";
const $ = (id) => document.getElementById(id);
const data = JSON.parse($("payload").textContent);
const paths = {
  menu: "M3 6h18M3 12h18M3 18h18",
  close: "M6 6l12 12M6 18 18 6",
  book: "M12 6C8 3 4 4 2 5v14q6-2 10 1 4-3 10-1V5q-5-2-10 1v14",
  message: "M5 4h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H9l-6 4V6a2 2 0 0 1 2-2Z M7 9h10M7 13h6",
  download: "M12 3v12m-5-5 5 5 5-5M4 15v4q0 2 2 2h12q2 0 2-2v-4",
  search: "M18 10A8 8 0 1 1 2 10a8 8 0 1 1 16 0ZM16 16l5 5",
  file: "M5 2h9l5 5v15H5ZM14 2v6h5M9 12h6m-6 4h6",
  down: "m6 9 6 6 6-6",
  right: "m9 6 6 6-6 6",
  arrow: "M4 12h16m-6-6 6 6-6 6",
  info: "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM12 11v5m0-9v.3",
  terminal: "M3 4h18v16H3ZM7 9l3 3-3 3m6 0h4",
  block: "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM8.5 8.5l7 7m0-7-7 7",
  pass: "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0Zm-15 0 3.5 3.5 6-7",
  warn: "M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM12 7v6m0 3v.2",
  support: "M12 2 4 5v6q0 7 8 11 8-4 8-11V5ZM8 12l3 3 5-6",
  layer: "m2 7 10-5 10 5-10 5Zm0 5 10 5 10-5m-20 5 10 5 10-5",
  coverage: "M3 3h7v7H3ZM14 3h7v7h-7ZM3 14h7v7H3ZM14 17l3 3 5-6",
  alert: "M11 4 2 19q-.5 2 2 2h16q2.5 0 2-2L13 4q-1-2-2 0ZM12 10v4m0 3v.2",
  table: "M3 4h18v16H3ZM3 10h18M3 15h18M10 10v10",
  flow: "M3 4v16M12 4v16M21 4v16M3 8C8 8 7 15 12 15s4-7 9-7",
  lock: "M5 10h14v11H5ZM8 10V7a4 4 0 0 1 8 0v3m-4 5v2",
  branch: "M6 3v12m3 3a3 3 0 1 1-6 0 3 3 0 1 1 6 0ZM21 6a3 3 0 1 1-6 0 3 3 0 1 1 6 0ZM18 9q0 8-9 9",
  fix: "M14 7l4-4Q13 1 10 5q-2 3-1 6l-6 6q-2 4 3 4l7-7q8 1 8-8l-4 4Z",
};
function icon(name, size = 16) {
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[name]}"/></svg>`;
}
document
  .querySelectorAll("[data-icon]")
  .forEach((el) => el.insertAdjacentHTML("afterbegin", icon(el.dataset.icon)));
const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
const label = (s) =>
  String(s || "")
    .replace(/[_-]/g, " ")
    .replace(/^./, (c) => c.toUpperCase());
const short = (s, n) => (s.length > n ? s.slice(0, n - 1) + "…" : s);
const percent = (x) => Math.round(x * 100) + "%";
const names = { pass: "Passed", block: "Blocked", warn: "Review" };
const textState = { present: "Retained", missing: "Missing", unknown: "Unknown" };
const runNumber = (i) => String(i + 1).padStart(2, "0");
const color = { present: "#604cde", missing: "#e55566", unknown: "#d78a24" };
const keyState = { present: "pass", missing: "block", unknown: "warn" };
let index = 0,
  filter = "all",
  view = "candidate",
  table = false,
  active = 0,
  stage = 0,
  started = performance.now();
const current = () => data.runs[index],
  side = () => current()[view];
const stateAt = (col, i) => col?.states[i] ?? "unknown";
const itemName = (t) => label(t.unit) + " · " + label(t.role);
const issueFor = (r, i) =>
  r.issues.find(
    (issue) =>
      issue.source_unit_id === r.items[i]?.unit && (!issue.item_id || issue.item_id === r.items[i]?.id),
  );
const finalState = (r, i) => stateAt(r.candidate.columns.at(-1), i);
const diffAt = (r, i) => issueFor(r, i) || {};
const review = (r) => r.report.semantic_review?.decision;
function outcome(r) {
  const issue = r.issues[0];
  if (issue?.through_stage) return "Unobserved step";
  if (review(r) === "likely_equivalent") return "Likely paraphrase";
  if (review(r) === "contradiction") return "Contradiction";
  if (issue?.transformation) return label(issue.transformation);
  if (r.report.unknown) return "Incomplete capture";
  if (r.report.claim_regression) return "Answer regression";
  if (r.report.current_issues) return "Existing issues";
  return "All checks passed";
}
function drawRail() {
  $("filters").innerHTML = ["all", "block", "warn", "pass"]
    .map((s) => `<button data-filter="${s}" aria-pressed="${filter === s}">${names[s] || "All"}</button>`)
    .join("");
  const query = $("search").value.toLowerCase().trim();
  $("runs").innerHTML =
    data.runs
      .map((r, i) => {
        const status = r.report.status;
        if (
          (filter !== "all" && filter !== status) ||
          ![r.title, r.query, runNumber(i), outcome(r)].join(" ").toLowerCase().includes(query)
        )
          return "";
        return `<button class="run" data-run="${i}" aria-current="${i === index}"><span class="icon ${status}">${icon(status, 17)}<span class="sr">${names[status]}</span></span><span>${esc(r.title)}<small>${runNumber(i)} · ${esc(outcome(r))}</small></span>${i === index ? icon("right", 14) : ""}</button>`;
      })
      .join("") || '<p class="empty">No matching runs. Try another filter.</p>';
}
function metrics(r) {
  const { requirements: q, answer_support: s, new_losses: n, unknown } = r.report;
  const retained = q.expected && q.assessed === q.expected ? q.retained / q.expected : null;
  const prior = q.expected && q.baseline_assessed === q.expected ? q.baseline_retained / q.expected : null;
  const change = (a, b) =>
    a === null || b === null || a === b
      ? ""
      : `<em class="${b < a ? "bad" : "good"}">${b < a ? "↓" : "↑"} ${Math.round(Math.abs(b - a) * 100)} pp</em>`;
  const meter =
    q.expected > 0 && q.expected <= 12
      ? `<span class="segments" aria-hidden="true">${Array.from({ length: q.expected }, (_, i) => `<b class="${i < q.assessed ? "" : "off"}"></b>`).join("")}</span>`
      : "";
  const metric = (sym, title, val, extra, note, style = "") =>
    `<div class="metric"><div class="meta">${icon(sym)}${title}</div><div class="value"><strong class="${style}">${val}</strong>${extra}</div><small>${esc(note)}</small></div>`;
  $("stats").innerHTML =
    metric(
      "support",
      "Answer support",
      percent(s.after),
      change(s.before, s.after),
      s.before === s.after ? "Unchanged from baseline" : "Baseline " + percent(s.before),
    ) +
    metric(
      "layer",
      "Evidence retained",
      retained === null ? "—" : percent(retained),
      change(prior, retained),
      prior === null ? "Baseline unknown" : "Baseline " + percent(prior),
    ) +
    metric(
      "coverage",
      "Items assessed",
      q.assessed + " / " + q.expected,
      meter,
      unknown ? "Capture incomplete" : "Full coverage",
    ) +
    metric(
      "alert",
      "New issues",
      n,
      "",
      n ? outcome(r) : r.report.claim_regression ? "Answer regression" : "Evidence findings",
      n ? "bad" : "",
    );
}
function paint() {
  const r = current(),
    cols = side().columns;
  $("view")
    .querySelectorAll("button")
    .forEach((b) => b.setAttribute("aria-pressed", b.dataset.view === view));
  $("switchView").innerHTML = icon(table ? "flow" : "table", 15) + (table ? "Flow view" : "Table view");
  $("legend").innerHTML = Object.keys(color)
    .map((s) => `<span><b style="background:${color[s]}"></b>${textState[s]}</span>`)
    .join("");
  const plot = $("plot");
  if (!r.items.length || !cols.length) {
    plot.innerHTML =
      '<p class="empty">No comparable selection history. Capture complete staged traces with a reviewed source inventory to inspect individual items.</p>';
    return;
  }
  if (table) {
    plot.innerHTML = `<table><thead><tr><th>Requirement</th>${cols.map((c) => "<th>" + esc(label(c.name)) + "</th>").join("")}</tr></thead><tbody>${r.items.map((t, i) => `<tr aria-current="${i === active}" data-item="${i}"><td><button>${esc(itemName(t))}</button></td>${cols.map((c, k) => `<td data-item="${i}" data-stage="${k}" class="${c.states[i]}"><button>${textState[c.states[i]]}</button></td>`).join("")}</tr>`).join("")}</tbody></table>`;
    return;
  }
  const mobile = plot.clientWidth < 620;
  const left = mobile ? 25 : Math.min(218, plot.clientWidth * 0.226),
    right = mobile ? 34 : 132;
  const width = Math.max(plot.clientWidth - 1, left + right + (cols.length - 1) * (mobile ? 117 : 148));
  const x = (k) => Math.round(left + ((width - left - right) * k) / Math.max(1, cols.length - 1));
  const row = mobile ? 41 : 40,
    top = mobile ? 78 : 76,
    H = top + row * (r.items.length - 1) + 38;
  const ys = cols.map((c) => {
    const order = new Map(c.order.map((unit, i) => [unit, i]));
    const rows = r.items
      .map((t, i) => i)
      .sort((a, b) => (order.get(r.items[a].unit) ?? Infinity) - (order.get(r.items[b].unit) ?? Infinity));
    const coord = [];
    rows.forEach((i, j) => (coord[i] = top + j * row));
    return coord;
  });
  const text = (a, b, s, style = "") => `<text x="${a}" y="${b}" ${style}>${esc(s)}</text>`;
  let out = `<svg width="${width}" height="${H}" xmlns="http://www.w3.org/2000/svg" font-size="12" fill="#636b81" aria-label="${label(view)} evidence flow">`;
  cols.forEach((c, k) => {
    const n = c.states.filter((s) => s === "present").length;
    const count = c.states.includes("unknown") ? "?" : n;
    const position = mobile && k === 0 ? "start" : mobile && k === cols.length - 1 ? "end" : "middle";
    const off = mobile ? (k === 0 ? -11 : k === cols.length - 1 ? 18 : 0) : 0;
    const cx = x(k) + off;
    out += `<line x1="${x(k)}" y1="50" x2="${x(k)}" y2="${H - 16}" stroke="#d3d8e6" stroke-dasharray="3 5"/>`;
    out += `<g role="button" tabindex="0" data-stage="${k}" aria-label="Inspect ${esc(c.name)}"><title>${esc(label(c.name))}</title>${text(cx, 24, short(label(c.name), mobile ? 12 : 21), `font-weight="620" text-anchor="${position}" font-size="13" fill="${stage === k ? "#5640ce" : "#32374a"}"`)}${text(cx, 42, count + " / " + c.states.length, `text-anchor="${position}" font-size="11"`)}</g>`;
  });
  const bends = (a, b, u, v, h) =>
    `M${a} ${u - h}C${a + (b - a) * 0.47} ${u - h} ${b - (b - a) * 0.47} ${v - h} ${b} ${v - h}V${v + h}C${b - (b - a) * 0.47} ${v + h} ${a + (b - a) * 0.47} ${u + h} ${a} ${u + h}Z`;
  const order = r.items.map((_, i) => i).sort((a, b) => Number(a === active) - Number(b === active));
  for (const i of order) {
    const t = r.items[i],
      y = ys[0][i],
      last = cols.at(-1).states[i],
      isActive = i === active;
    out += `<g role="button" tabindex="0" data-item="${i}" aria-pressed="${isActive}" aria-label="${esc(itemName(t))}, ${textState[last]}"><title>${esc(itemName(t) + " — " + t.text)}</title>`;
    if (!mobile) {
      if (isActive)
        out += `<rect x="13" y="${y - 15}" width="${left - 31}" height="30" rx="7" fill="#edeaff" stroke="#ded7ff"/>`;
      out += text(
        23,
        y + 4,
        short(itemName(t), Math.floor((left - 47) / 6.55)),
        `font-size="12" fill="${isActive ? "#4936b7" : "#454d62"}" font-weight="${isActive ? 620 : 500}"`,
      );
    }
    for (let k = 1; k < cols.length; k++) {
      const prev = cols[k - 1].states[i],
        now = cols[k].states[i],
        a = x(k - 1),
        b = x(k),
        u = ys[k - 1][i],
        v = ys[k][i];
      const ink = color[now],
        gap = prev === "unknown" || now === "unknown" || prev === "missing";
      if (gap) {
        out += `<path d="M${a} ${u}C${(a + b) / 2} ${u} ${(a + b) / 2} ${v} ${b} ${v}" stroke="${prev === "missing" ? ink : color.unknown}" stroke-dasharray="5 6" fill="none" stroke-width="2.5"/>`;
      } else {
        out += `<path class="ribbon" d="${bends(a, b, u, v, 10)}" fill="${ink}" opacity="${isActive ? 0.72 : 0.27}" stroke="${isActive ? ink : "none"}" stroke-width="1"/>`;
      }
    }
    cols.forEach((c, k) => {
      const state = c.states[i],
        px = x(k),
        py = ys[k][i];
      out += `<g data-stage="${k}" data-item="${i}"><rect x="${px - 11}" y="${py - 15}" width="22" height="30" fill="transparent"/><rect x="${px - 4}" y="${py - 13}" width="8" height="26" rx="3" fill="${color[state]}"/>`;
      if (mobile && k === 0) out += text(7, py + 4, String(i + 1), 'font-size="11"');
      if (k === cols.length - 1 && !mobile) {
        out +=
          `<circle cx="${px + 23}" cy="${py}" r="3.5" fill="${state === "present" ? "#13a083" : color[state]}"/>` +
          text(
            px + 34,
            py + 4,
            textState[state],
            `font-weight="530" fill="${state === "present" ? "#435865" : color[state]}"`,
          );
      }
      out += "</g>";
    });
    out += "</g>";
  }
  plot.innerHTML = out + "</svg>";
}

function fragments(c, unit) {
  return c && Object.hasOwn(c.fragments, unit) ? c.fragments[unit] : [];
}
function guidance(r) {
  const first = r.issues[0];
  if (review(r) === "likely_equivalent")
    return "Both directions support a paraphrase. Check the reviewed rule before accepting the wording change.";
  if (review(r) === "contradiction")
    return "The new wording conflicts with the reviewed answer. Restore the original rule and regenerate the candidate.";
  if (first?.through_stage)
    return "Capture the skipped step and rerun the comparison to narrow the loss to a single stage.";
  if (first?.type === "source_unit_dropped")
    return "Keep the required document in the selection. Check ranking and the number of documents retained.";
  if (first?.type === "linked_part_dropped")
    return "Keep the linked question and answer together when shortening the document.";
  if (first?.type === "material_span_dropped")
    return "Retain the complete required clause when shortening the source.";
  if (r.report.unknown)
    return "Check for changed requirements, missing capture or non-verbatim text. Restore comparable snapshots before approving.";
  if (r.report.claim_regression)
    return "Review the answer and its citations. A claim changed even though the evidence may still be present.";
  if (r.report.current_issues)
    return "Inspect the existing issues before using this selection as a baseline.";
  return "All required items are accounted for in the final selection.";
}
function inspect() {
  const r = current(),
    a = r.baseline.columns,
    b = r.candidate.columns,
    t = r.items[active],
    issue = diffAt(r, active);
  if (!t || !b.length) {
    $("inspection").innerHTML =
      `<div class="section-head"><h2>Review required</h2></div><div class="verdict">${esc(guidance(r))}</div>`;
    return;
  }
  const selected = side().columns[stage],
    stageName = selected?.name;
  const before = a.find((c) => c.name === stageName),
    after = b.find((c) => c.name === stageName);
  const state = stateAt(after, active),
    isFinal = stageName === b.at(-1).name;
  const sel = `<div class="select-label"><select id="item" aria-label="Inspect requirement">${r.items.map((it, i) => `<option value="${i}" ${active === i ? "selected" : ""}>${i + 1}. ${esc(itemName(it))}</option>`).join("")}</select>${icon("down", 15)}</div>`;
  function pane(c, base) {
    const status = stateAt(c, active),
      lines = fragments(c, t.unit).flatMap((f) => f.split(/\r?\n/));
    const missing = status === "missing",
      omitted = missing && stateAt(before, active) === "present";
    const mark = base && state !== "present" ? "kept" : !base && status === "unknown" ? "rewrite" : "";
    let content = lines
      .map((s, i) => {
        const match = s.toLowerCase().includes(t.text.toLowerCase());
        return `<div class="line ${match || (mark === "rewrite" && !fragments(before, t.unit).join("\n").includes(s)) ? mark : ""}"><i>${i + 1}</i><span>${esc(s)}</span></div>`;
      })
      .join("");
    if (omitted) content += `<div class="line loss"><i>−</i><s>${esc(t.text)}</s></div>`;
    if (!content)
      content = `<div class="line void">${c?.complete ? "No selected fragment" : "No snapshot at this stage"}</div>`;
    return `<div class="pane"><div class="trace-label">${icon(base ? "layer" : "branch", 15)}${base ? "Baseline" : "Candidate"}<span class="${status}">${textState[status]}</span></div>${content}</div>`;
  }
  let explanation =
    state === "missing"
      ? "The required text is missing from this selection."
      : state === "unknown"
        ? "This item could not be verified at the selected stage."
        : "This item is present at the selected stage.";
  if (isFinal && issue.through_stage)
    explanation =
      "Loss occurred after " +
      issue.after_stage +
      " through " +
      issue.through_stage +
      ". The intervening step was unobserved.";
  else if (isFinal && issue.type === "source_unit_dropped")
    explanation = label(issue.transformation) + " removed the entire source document.";
  else if (isFinal && issue.type === "linked_part_dropped")
    explanation =
      label(issue.transformation) +
      " dropped the linked " +
      t.role +
      " from the " +
      label(t.unit) +
      " source.";
  else if (isFinal && issue.type === "selected_text_not_in_source")
    explanation = "Text differs from the captured source. Verbatim preservation is unverified.";
  if (
    isFinal &&
    issue.type &&
    !r.report.claim_regression &&
    r.report.answer_support.after === r.report.answer_support.before
  )
    explanation += " Answer support stayed at " + percent(r.report.answer_support.after) + ".";
  const sem = r.report.semantic_review;
  const reviewBox =
    isFinal && issue.type === "selected_text_not_in_source" && sem?.forward
      ? `<div class="review">${icon("support")}<strong>${esc(label(sem.decision))}</strong> · Local NLI<button data-review>Review scores ${icon("right", 13)}</button></div>`
      : "";
  $("inspection").innerHTML =
    `<div class="section-head"><h2>Evidence detail</h2>${sel}<div class="select-label" style="max-width:174px"><select id="stage" aria-label="Inspect stage">${side()
      .columns.map(
        (c, i) => `<option value="${i}" ${stage === i ? "selected" : ""}>${esc(label(c.name))}</option>`,
      )
      .join(
        "",
      )}</select>${icon("down", 15)}</div><span class="tag ${state}">${icon(keyState[state], 14)}${textState[state]}</span></div>
 <div class="panes">${pane(before, true)}${pane(after, false)}</div>${reviewBox}
 <div class="verdict">${icon("info")}<div><strong>${esc(label(t.unit))} · ${esc(label(t.role))}</strong>${esc(explanation)}</div></div>`;
  $("item").onchange = (e) => focusItem(Number(e.target.value), stage);
  $("stage").onchange = (e) => focusItem(active, Number(e.target.value));
}
function focusItem(i, k) {
  active = i;
  stage = k;
  paint();
  inspect();
  $("status").textContent = itemName(current().items[active]) + " selected at " + side().columns[stage].name;
}
function selectRun(i) {
  index = i;
  view = "candidate";
  started = performance.now();
  const r = current(),
    s = r.report.status;
  stage = Math.max(0, r.candidate.columns.length - 1);
  active = Math.max(
    0,
    r.items.findIndex((t, j) => issueFor(r, j) || finalState(r, j) !== "present"),
  );
  $("crumb").innerHTML = `Evidence explorer ${icon("right", 13)} Run ${runNumber(index)}`;
  $("title").textContent = r.title;
  $("badge").className = s;
  $("badge").innerHTML = icon(s, 14) + names[s];
  $("fix").innerHTML =
    s === "pass" && data.demo
      ? `Compare failure ${icon("arrow")}`
      : s === "pass"
        ? `${icon("pass")} View checks`
        : `${icon("fix")} Review fix`;
  document.title = r.title + " · ContextTrace";
  $("status").textContent = r.title + " " + names[s];
  drawRail();
  metrics(r);
  paint();
  inspect();
  rail(false);
  window.scrollTo(0, 0);
}
function modal(title, body) {
  $("modalTitle").textContent = title;
  $("modalContent").innerHTML = body;
  if (!$("dialog").open) $("dialog").showModal();
}
function details() {
  const r = current(),
    q = r.report.requirements,
    s = r.report.semantic_review;
  const entry = (k, v) => `<div><strong>${k}</strong><p>${esc(v)}</p></div>`;
  let content =
    entry("Question", r.query) +
    entry("Baseline answer", r.baseline.answer) +
    entry("Candidate answer", r.candidate.answer) +
    entry("CI verdict", names[r.report.status] + " · " + (r.report.failures.join(", ") || outcome(r))) +
    entry(
      "Required items",
      q.retained + " retained among " + q.assessed + " assessed out of " + q.expected + " expected.",
    );
  if (s?.forward)
    content +=
      entry("Local semantic review", label(s.decision)) +
      entry("Baseline → candidate", label(s.forward.label) + " · " + percent(s.forward.score)) +
      entry("Candidate → baseline", label(s.reverse.label) + " · " + percent(s.reverse.score)) +
      `<small>Both directions need ${percent(s.threshold)} entailment for a likely paraphrase. Model scores are estimates. ${s.advisory ? "The opt-in rule makes this an advisory warning. Strict mode would block." : "The strict decision stands."} ${data.demo ? "These scores were recorded locally when the demo was built." : ""}</small>`;
  else if (s?.decision === "protected_terms_changed")
    content += entry("Semantic review", "A protected qualifier or number changed. The strict gate stands.");
  content += `<small>${data.demo ? "Synthetic FAQ demo" : "Private comparison"} · ContextTrace ${esc(data.version)}</small>`;
  modal("Run details", content);
}
function repair() {
  const r = current();
  if (r.report.status === "pass") {
    if (data.demo) {
      filter = "all";
      $("search").value = "";
      selectRun(0);
    } else details();
    return;
  }
  let html = `<p>${esc(guidance(r))}</p>`;
  if (data.demo) {
    const fix = [
      "Keep both lines of the eligibility FAQ during compression.",
      "Restore the ranking limit to two documents.",
      "Capture the reranking output and retain the full answer.",
      "Check the paraphrase against the original policy, or restore the exact wording.",
      "Restore the requirement that the item must be unused.",
    ][index];
    const replay = data.runs.length === 2
      ? "contexttrace compare baseline.json fixed.json --ci"
      : "python examples/langchain_stages/run.py --scenario fixed &gt; fixed.json";
    html += `<strong>${esc(fix)}</strong><pre>${replay}</pre><p>The repaired demo was captured from a fresh pipeline run with both documents and complete answers.</p><button class="primary" id="restore">View repaired run ${icon("arrow")}</button>`;
  } else
    html += `<p>Regenerate the candidate in your application. Compare it against the same baseline.</p><pre>contexttrace compare baseline.json candidate.json --ci</pre>`;
  modal("Review fix", html);
  if ($("restore"))
    $("restore").onclick = () => {
      $("dialog").close();
      filter = "all";
      $("search").value = "";
      selectRun(data.runs.length - 1);
    };
}
function guide() {
  modal(
    "Reading the evidence flow",
    `<p>${data.demo ? "This synthetic FAQ pipeline answers a question about the return window. The eligibility condition can disappear while the answer still earns full support." : "This private dashboard compares the reviewed trace with each regenerated candidate."}</p>
 <ol><li>Each path tracks one required item. Paths cross when ranking changes the order of documents.</li>
 <li>Purple means retained. Red marks a missing item. Amber means an exact comparison is unavailable. A dashed link crosses a gap or an earlier loss.</li>
 <li>Select a stage or a path to inspect the corresponding evidence. Switch to table view for exact states.</li>
 <li>Review the decision in Run details. Download a redacted summary with Export JSON.</li></ol><small>Keyboard shortcuts · / to search · Escape to close dialogs</small>`,
  );
}
function download(object, name) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(object, null, 2) + "\n"], { type: "application/json" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 3000);
}
function feedback() {
  const elapsed = Math.round((performance.now() - started) / 1000);
  modal(
    "Review this decision",
    `<p>Would you make the same merge decision? This review stays on your device. Download it to share with the maintainer.</p>
 <label>Your verdict<select id="judgment"><option value="">Choose a verdict</option><option>Block</option><option>Request review</option><option>Pass</option><option>Unsure</option></select></label>
 <label>Which step needs attention?<select id="location"><option>Unsure</option>${current()
   .candidate.columns.map((c, i) => `<option value="step-${i}">${esc(c.name)}</option>`)
   .join("")}<option>None</option><option>Unobserved interval</option></select></label>
 <label>Notes (optional)<textarea maxlength="1000" id="notes" placeholder="What helped or confused you?"></textarea></label><small>Keep private details out of notes. This file includes the run number, verdicts, stage index, time until opening this form and anything you type.</small>
 <button class="primary" id="saveReview" disabled>${icon("download")} Download review</button>`,
  );
  $("judgment").onchange = () => {
    $("saveReview").disabled = !$("judgment").value;
  };
  $("saveReview").onclick = () => {
    download(
      {
        schema_version: "1.0",
        demo: data.demo,
        run: index + 1,
        status: current().report.status,
        review: $("judgment").value,
        stage: $("location").value,
        seconds_to_open: elapsed,
        notes: $("notes").value,
      },
      `contexttrace-review-${runNumber(index)}.json`,
    );
    $("dialog").close();
  };
}
function rail(open) {
  document.body.classList.toggle("open", open);
  $("scrim").hidden = !open;
  if (open) $("search").focus();
}
$("menu").onclick = () => rail(true);
$("scrim").onclick = $("closeRail").onclick = () => rail(false);
$("search").oninput = drawRail;
$("filters").onclick = (e) => {
  const b = e.target.closest("[data-filter]");
  if (b) {
    filter = b.dataset.filter;
    drawRail();
  }
};
$("runs").onclick = (e) => {
  const b = e.target.closest("[data-run]");
  if (b) selectRun(Number(b.dataset.run));
};
$("view").onclick = (e) => {
  if (!e.target.dataset.view) return;
  view = e.target.dataset.view;
  stage = Math.max(0, side().columns.length - 1);
  paint();
  inspect();
};
$("switchView").onclick = () => {
  table = !table;
  paint();
};
$("plot").onclick = (e) => {
  const p = e.target.closest("[data-item],[data-stage]");
  if (!p) return;
  const i = Number(p.dataset.item ?? active),
    k = Number(p.dataset.stage ?? side().columns.length - 1);
  focusItem(i, k);
};
$("plot").onkeydown = (e) => {
  if (["Enter", " "].includes(e.key) && e.target.matches("g[role=button]")) {
    e.preventDefault();
    const el = e.target,
      attr = el.hasAttribute("data-item") ? "data-item" : "data-stage";
    const sel = `g[role=button][${attr}="${el.getAttribute(attr)}"]`;
    el.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    $("plot").querySelector(sel)?.focus();
  }
};
$("inspection").onclick = (e) => {
  if (e.target.closest("[data-review]")) details();
};
$("closeDialog").onclick = () => $("dialog").close();
$("dialog").onclick = (e) => {
  if (e.target === $("dialog")) $("dialog").close();
};
$("help").onclick = $("flowHelp").onclick = guide;
$("feedback").onclick = $("feedback2").onclick = feedback;
$("details").onclick = details;
$("fix").onclick = repair;
$("export").onclick = () => download(current().report, "contexttrace-run-" + runNumber(index) + ".json");
$("own").onclick = () =>
  modal(
    "Use your traces",
    `<p>Compare a reviewed baseline with one or more freshly captured application traces from the same case.</p><pre>contexttrace dashboard baseline.json candidate.json --out review.html</pre><p>Open the generated HTML locally. Full trace text is embedded. Share the redacted JSON export when you need to keep source data private.</p>`,
  );
document.addEventListener("keydown", (e) => {
  if ($("dialog").open) return;
  if (e.key === "/" && !e.metaKey && !e.ctrlKey && e.target !== $("search")) {
    e.preventDefault();
    if (innerWidth <= 970) rail(true);
    $("search").focus();
  }
  if (e.key === "Escape") {
    $("search").value = "";
    drawRail();
    rail(false);
    $("search").blur();
  }
});
$("project").innerHTML = data.demo
  ? `${icon("layer")} Atlas returns <small>Demo</small>`
  : `${icon("lock")} Private comparison`;
$("count").textContent = data.runs.length;
$("version").textContent = "ContextTrace v" + data.version;
$("privacy").innerHTML =
  icon("lock", 13) + (data.demo ? "Synthetic data · Runs offline" : "Private report · Contains trace text");
selectRun(0);
let w = 0;
new ResizeObserver(([e]) => {
  if (w !== e.contentRect.width) {
    w = e.contentRect.width;
    paint();
  }
}).observe($("plot"));
