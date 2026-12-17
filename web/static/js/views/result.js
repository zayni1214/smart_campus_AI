/* result.js - the complete, explained result of one request. */
import { findResult } from "../actions.js";
import { api } from "../api.js";
import { createCampusMap } from "../components/campusMap.js";
import { h, readable, s } from "../components/dom.js";
import { icon } from "../components/icons.js";
import { button, card, decisionLook, downloadJson, emptyState, notice, pageHeader, segmented, stageColor, stageLabel, toast }
  from "../components/ui.js";
import { getState } from "../store.js";

/** Draw a ring that shows the network's confidence. */
function confidenceRing(confidence, color) {
  const length = 2 * Math.PI * 40;
  return h("div", { class: "ring", role: "img", "aria-label": `Confidence ${Math.round(confidence * 100)} percent` },
    s("svg", { viewBox: "0 0 96 96" },
      s("circle", { cx: 48, cy: 48, r: 40, fill: "none", stroke: "var(--border)", "stroke-width": 9 }),
      s("circle", { cx: 48, cy: 48, r: 40, fill: "none", stroke: color, "stroke-width": 9, "stroke-linecap": "round",
        "stroke-dasharray": `${confidence * length} ${length}`, transform: "rotate(-90 48 48)" })),
    h("strong", { class: "number" }, confidence.toFixed(2)));
}

/** Show both ANN predictions and how the distance was calculated. */
function priorityCard(output, distance) {
  const color = `var(--${output.final_priority})`;
  return card("Priority estimate (main neural network)",
    h("div", { class: "row" }, confidenceRing(output.confidence, color), h("div", { class: "stack-small" },
      h("div", {}, h("span", { class: "priority-badge", style: { "--chip": color } }, output.final_priority)),
      h("span", {}, "Main neural network (MLP): priority estimate"),
      h("span", { class: "muted" }, `Perceptron baseline: ${readable(output.binary_priority)}`))),
    h("p", { class: "small" }, `Campus distance used for the estimate: ${distance.cost} `
      + `(${readable(distance.source)} to ${readable(distance.destination)}; method: ${distance.algorithm}). `
      + "This is separate from route directions."),
    h("p", { class: "muted small" }, "The neural network estimates priority only. It does not approve or reject requests."));
}

/** Show the rule decision and its proof. */
function eligibilityCard(output) {
  const isQuery = Array.isArray(output.explanation);
  const steps = isQuery ? output.explanation : output.proof_steps;
  const positive = isQuery ? output.entailed : output.allowed;
  const label = isQuery ? ["Supported by the rules", "Not confirmed by the rules"] : ["Allowed", "Not allowed"];
  return card("Rule check", h("p", { class: "big-value" }, label[positive ? 0 : 1]),
    h("p", { class: "break" }, isQuery ? output.sentence : output.explanation),
    output.entailed && h("ol", { class: "proof-list" }, steps.map((text) => h("li", {}, h("code", { class: "break" }, text)))),
    output.group_members?.length > 0 && h("p", { class: "muted small break" }, `Group members: ${output.group_members.join(", ")} (synthetic group)`),
    output.missing.length > 0 && h("p", { class: "muted small break" }, `Not known: ${output.missing.join("; ")}`));
}

/** Show the assigned room and slot. */
function assignmentCard(response, output) {
  const { room, slot } = response.assignment;
  return card("Room and time assignment", h("p", { class: "big-value" }, room ? `${readable(room)}, slot ${slot}` : "No assignment"),
    h("p", { class: "break" }, output.notes),
    output.decision === "accepted" && !room && notice("warning", "This booking was cancelled because a later step failed."),
    output.timetable && h("p", { class: "muted small" }, "One possible timetable: ", Object.entries(output.timetable).sort()
      .map(([group, value]) => `${group}: slot ${value}`).join(", ")));
}

/** Show the route and a small map with an animated path. */
function routeCard(output, graph, color) {
  const map = createCampusMap(graph);
  map.show({ path: output.path, source: output.path[0], destination: output.path.at(-1), color });
  return card("Route directions (Search)", h("p", { class: "big-value" }, output.path.map(readable).join(" → ")),
    h("p", { class: "muted" }, `Method: ${output.algorithm_used}; route cost: ${output.cost}; ${output.steps} steps.`), map.element);
}

/** Show every module in order, including skipped ones and their reasons. */
function timeline(trace) {
  const looks = { executed: "check", failed: "cross", skipped: "skip" };
  return card("Steps taken", h("ol", { class: "timeline" }, trace.map((entry) =>
    h("li", { class: entry.status }, h("span", { class: "timeline-dot", style: { "--chip": stageColor(entry.module) } },
      icon(looks[entry.status], 16)),
    h("div", {}, h("strong", {}, stageLabel(entry.module)), h("span", { class: "visually-hidden" }, ` ${entry.status}`),
      h("p", { class: "muted small break" }, entry.detail)),
    h("span", { class: "muted small number" }, entry.status === "skipped" ? "skipped" : `${entry.duration_ms.toFixed(2)} ms`)))));
}

/** Draw the summary tab. */
function summaryTab(result, graph) {
  const outputs = result.module_outputs;
  const color = outputs.ANN && `var(--${outputs.ANN.final_priority})`;
  return h("div", { class: "grid-wide" }, h("div", { class: "stack" },
    h("div", { class: "grid compact" }, outputs.ANN && priorityCard(outputs.ANN, result.preprocessing.module_inputs.ann.distance_calculation), outputs.Logic_KB && eligibilityCard(outputs.Logic_KB),
      outputs.CSP && assignmentCard(result.response, outputs.CSP)),
    outputs.Search && routeCard(outputs.Search, graph, color)), timeline(result.trace));
}

/** Draw the tab that shows each module's raw JSON. */
function outputsTab(result) {
  const sections = { "Final response": result.response, "Preprocessing": result.preprocessing,
    "Router": result.router, ...result.module_outputs };
  return h("div", { class: "stack" }, Object.entries(sections).map(([name, data], index) =>
    h("details", { class: "card", open: index === 0 }, h("summary", {}, stageLabel(name)), h("pre", {}, JSON.stringify(data, null, 2)))));
}

/** Draw the tab that lists the data passed between stages. */
function traceTab(result) {
  return card("Data passed between steps", result.trace.filter((entry) => entry.handoffs.length).map((entry) =>
    h("div", { class: "stack-small" }, h("h3", {}, stageLabel(entry.module)), entry.handoffs.map((arrow) =>
      h("details", {}, h("summary", {}, `to ${stageLabel(arrow.to)}${arrow.label ? `: ${arrow.label}` : ""}`),
        h("pre", {}, JSON.stringify(arrow.data, null, 2)))))));
}

/** Copy the final response to the clipboard. */
async function copyResponse(response) {
  try {
    await navigator.clipboard.writeText(JSON.stringify(response, null, 2));
    toast("The response JSON was copied.");
  } catch {
    toast("Copying was blocked by the browser. Use Download instead.", "warning");
  }
}

/** Draw one result page. */
export async function render(historyId) {
  const result = await findResult(historyId, getState().lastResult);
  if (!result) {
    return { element: emptyState("No result yet", "Submit a request or run an example first.",
      h("a", { class: "button primary", href: "#/request" }, "New request")) };
  }
  const { response, rejection } = result;
  // Show the same graph that the Search module used, so the costs match the route.
  const graph = await api.graph(result.module_outputs.Search?.graph_type ?? "weighted");
  const look = decisionLook(response.decision);
  const content = h("div");
  const tabs = {
    /** Create the summary tab. */
    summary: () => summaryTab(result, graph),
    /** Create the tab with each module's output. */
    outputs: () => outputsTab(result),
    /** Create the tab with the hand-offs. */
    trace: () => traceTab(result),
  };

  /** Show one tab. */
  const showTab = (name) => content.replaceChildren(tabs[name]());

  showTab("summary");
  return { element: h("div", { class: "stack" },
    pageHeader(`Result ${response.request_id}`, "See the decision, assigned service, and steps taken for this request."),
    h("section", { class: "card banner", style: { "--state": look.color }, "aria-live": "polite" }, icon(look.iconName, 34),
      h("div", { class: "stack-small" }, h("h2", {}, response.decision[0].toUpperCase() + response.decision.slice(1),
        rejection && ` at step ${rejection.stage} (${stageLabel(rejection.module)})`),
      h("p", { class: "break" }, response.message),
      rejection && h("p", { class: "muted break" }, `Reason: ${rejection.reason}`))),
    h("div", { class: "row between no-print" },
      segmented("Result sections", [["summary", "Summary"], ["outputs", "Technical details"], ["trace", "Data hand-offs"]], "summary", showTab),
      h("div", { class: "row" }, button("Copy JSON", () => copyResponse(response), { iconName: "copy" }),
        button("Download JSON", () => downloadJson(`${response.request_id}.json`, result), { iconName: "download" }),
        h("a", { class: "button", href: `#/pipeline/${result.history_id}` }, icon("pipeline", 18), "View processing steps"),
        h("a", { class: "button primary", href: "#/request" }, icon("request", 18), "New request"))),
    content) };
}
