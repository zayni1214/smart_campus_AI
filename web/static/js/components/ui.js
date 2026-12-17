/* ui.js - small shared interface parts and display names. */
import { h, readable } from "./dom.js";
import { icon } from "./icons.js";

/** Display label and color of every pipeline stage. */
export const STAGES = {
  User_Request: ["Request received", "--m-input"],
  Preprocessing: ["Check request", "--m-input"],
  Router: ["Choose steps", "--m-router"],
  ANN: ["Priority estimate", "--m-ann"],
  Logic_KB: ["Check rules", "--m-logic"],
  Eligible_Allowed: ["Allowed?", "--m-decision"],
  CSP: ["Assign room/time", "--m-csp"],
  Route_Guidance: ["Route needed?", "--m-decision"],
  Search: ["Find route", "--m-search"],
  Rejected_Explain: ["Why it stopped", "--m-reject"],
  Final_Response: ["Result", "--m-final"],
};

const DECISION_LOOK = {
  accepted: ["check", "--success"], completed: ["check", "--success"],
  answered: ["check", "--success"], rejected: ["cross", "--danger"],
};

/** Return a stage's label. Request types use the Router's color. */
export function stageLabel(name) {
  return STAGES[name]?.[0] ?? readable(name);
}

/** Return a stage's CSS color. */
export function stageColor(name) {
  return `var(${STAGES[name]?.[1] ?? "--m-router"})`;
}

/** Return the icon name and CSS color for a decision word. */
export function decisionLook(decision) {
  const [iconName, color] = DECISION_LOOK[decision] ?? ["about", "--muted"];
  return { iconName, color: `var(${color})` };
}

/** Create a page header with a title and a short introduction. */
export function pageHeader(title, text) {
  return h("header", { class: "stack-small" }, h("h1", {}, title), h("p", { class: "muted" }, text));
}

/** Create a card with an optional heading. */
export function card(title, ...children) {
  return h("section", { class: "card" }, title && h("h2", {}, title), children);
}

/** Create a button with an optional icon. */
export function button(label, onClick, { kind = "", iconName, ...properties } = {}) {
  return h("button", { type: "button", class: `button ${kind}`, onClick, ...properties },
    iconName && icon(iconName, 18), h("span", {}, label));
}

/** Create a small label with a colored dot. */
export function chip(label, color) {
  return h("span", { class: "chip", style: { "--chip": color } }, label);
}

/** Create a chip for a pipeline stage. */
export function stageChip(name, suffix = "") {
  return chip(stageLabel(name) + suffix, stageColor(name));
}

/** Create a message box. Kinds: primary, success, warning and danger. */
export function notice(kind, ...content) {
  const iconName = { success: "check", warning: "warning", danger: "warning" }[kind] ?? "about";
  return h("div", { class: "notice", style: { "--notice": `var(--${kind})` } },
    icon(iconName, 20), h("div", { class: "break" }, content));
}

/** Create a placeholder that is shown while a page loads. */
export function skeleton() {
  return h("div", { class: "stack", role: "status" }, h("span", { class: "visually-hidden" }, "Loading"),
    h("div", { class: "skeleton short" }), h("div", { class: "skeleton" }), h("div", { class: "skeleton" }));
}

/** Create a friendly message for a page or list that has no content yet. */
export function emptyState(title, text, action) {
  return h("section", { class: "card empty" }, icon("about", 40), h("h2", {}, title),
    h("p", { class: "muted" }, text), action);
}

/** Create a friendly error card with a retry button. */
export function errorCard(problem, retry) {
  return h("section", { class: "card empty", role: "alert" }, icon("warning", 40),
    h("h2", {}, problem.stage ? `${problem.stage} problem` : "Something went wrong"),
    h("p", { class: "break" }, problem.message),
    retry && button("Try again", retry, { kind: "primary", iconName: "reset" }));
}

/** Show a short message in the corner. */
export function toast(message, kind = "success") {
  const item = h("div", { class: "toast", style: { "--toast": `var(--${kind})` } }, message);
  document.getElementById("toasts").append(item);
  setTimeout(() => item.remove(), 4200);
}

/** Run an action with a button disabled, and show any error as a toast. */
export async function withBusy(element, action) {
  const spinner = h("span", { class: "spinner", "aria-hidden": "true" });
  element.disabled = true;
  element.append(spinner);
  try {
    return await action();
  } catch (problem) {
    toast(problem.message, "danger");
    return null;
  } finally {
    element.disabled = false;
    spinner.remove();
  }
}

/** Create a labelled drop-down list from names. */
export function selectField(label, options, value, onChange) {
  const select = h("select", { class: "input", onChange: (event) => onChange(event.target.value) },
    options.map((option) => {
      const [key, text] = Array.isArray(option) ? option : [option, readable(option)];
      return h("option", { value: key }, text);
    }));
  select.value = value;
  return h("label", { class: "field" }, h("span", { class: "field-label" }, label), select);
}

/** Create a 1 to 10 style slider that always shows its value. */
export function slider(label, [low, high], value, onChange, properties = {}) {
  const output = h("output", { class: "number" }, String(value));
  const input = h("input", { type: "range", min: low, max: high, step: 1, value, "aria-label": label,
    ...properties, onInput: (event) => {
      output.textContent = event.target.value;
      onChange(Number(event.target.value));
    } });
  return h("div", { class: "slider" }, input, output);
}

/** Create an on/off switch. */
export function toggleSwitch(label, checked, onChange) {
  const input = h("input", { type: "checkbox", role: "switch", onChange: (event) => onChange(event.target.checked) });
  input.checked = checked;
  return h("label", { class: "switch" }, input, h("span", {}, label));
}

/** Create a row of buttons of which exactly one is selected. */
export function segmented(label, options, value, onChange) {
  const buttons = options.map(([key, text]) => h("button", { type: "button",
    "aria-pressed": String(key === value), onClick: () => choose(key) }, text));

  /** Mark one option as selected and report it. */
  function choose(key) {
    buttons.forEach((item, index) => item.setAttribute("aria-pressed", String(options[index][0] === key)));
    onChange(key);
  }

  return h("div", { class: "segmented", role: "group", "aria-label": label }, buttons);
}

/** Create a table. Each row is { cells, highlight }, and the first cell is its heading. */
export function table(headings, rows, caption) {
  return h("div", { class: "table-wrap", tabindex: 0, role: "region", "aria-label": caption },
    h("table", {}, h("caption", { class: "visually-hidden" }, caption),
      h("thead", {}, h("tr", {}, headings.map((text) => h("th", { scope: "col" }, text)))),
      h("tbody", {}, rows.map(({ cells, highlight }) => h("tr", { class: highlight && "highlight" },
        cells.map((cell, index) => (index === 0 ? h("th", { scope: "row" }, cell) : h("td", {}, cell))))))));
}

/** Show the pipeline as boxes; `selected` lists the modules that will run. */
export function pipelineStrip(selected, { vertical = false, showState = false } = {}) {
  const names = ["Preprocessing", "Router", "ANN", "Logic_KB", "CSP", "Search", "Final_Response"];
  const always = new Set(["Preprocessing", "Router", "Final_Response"]);
  return h("div", { class: `pipeline-strip ${vertical ? "vertical" : ""}` }, names.map((name) => {
    const on = always.has(name) || selected.includes(name);
    return h("div", { class: `stage-box ${on ? "" : "off"}`, style: { "--chip": stageColor(name) } },
      stageLabel(name), showState && h("span", { class: "small" }, on ? "Runs" : "Skipped"));
  }));
}

/** Let the user download data as a JSON file. */
export function downloadJson(filename, data) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
  h("a", { href: url, download: filename }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
