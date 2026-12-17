/* pipeline.js - the interactive architecture diagram with the real path of a request. */
import { findResult } from "../actions.js";
import { h } from "../components/dom.js";
import { pipelineDiagram } from "../components/pipelineDiagram.js";
import { card, chip, decisionLook, pageHeader, segmented, stageChip, stageLabel } from "../components/ui.js";
import { getState } from "../store.js";

const STAGE_TEXT = {
  User_Request: "The user fills in the request form.",
  Preprocessing: "Checks the answers, creates a standard request, and prepares the information each step needs.",
  Router: "Chooses which steps to run for this request. It does not make the decision itself.",
  Navigation_Only: "Finds a route using the campus map.",
  Eligibility_Check: "Answers a question using campus rules.",
  Booking_or_Scheduling: "Checks permission, assigns a room and time, and can find a route if requested.",
  Urgent_Service_Request: "Estimates priority, checks permission, assigns a time, and can find a route if requested.",
  Full_Service_Request: "Estimates priority, checks permission, assigns a room and time, and finds a route.",
  ANN: "The artificial neural network (ANN) estimates priority. It does not approve or reject requests.",
  Logic_KB: "The rule engine uses propositional logic (PL) and first-order logic (FOL) to check permission and explain its answer.",
  Eligible_Allowed: "If allowed, continue to scheduling. If not, explain why and stop before assigning a room or time.",
  CSP: "The constraint solver (CSP) assigns a room and time without conflicts. In the waiting list, higher priority estimates are handled first.",
  Route_Guidance: "Booking and urgent requests include route finding only if requested. Full-service requests always include it.",
  Search: "Finds a route with BFS, A*, or UCS. Other methods remain available for comparison.",
  Rejected_Explain: "Shows where the request stopped and why.",
  Final_Response: "Combines the steps that ran into one answer.",
};

/** Show one hand-off and the data that was passed. */
function handOff(direction, stage, arrow) {
  return h("details", {}, h("summary", {}, `${direction} ${stageLabel(stage)}${arrow.label ? `: ${arrow.label}` : ""}`),
    h("pre", {}, JSON.stringify(arrow.data, null, 2)));
}

/** Show what one stage does and, for a request, what really happened there. */
function stageDetails(name, trace) {
  const content = [h("div", { class: "row" }, stageChip(name)), h("p", {}, STAGE_TEXT[name])];
  if (!trace) return content;
  const entry = trace.find((item) => item.module === name);
  if (!entry) return [...content, h("p", { class: "muted" }, "This request did not go through this stage.")];
  const time = entry.status === "skipped" ? "" : ` (${entry.duration_ms.toFixed(2)} ms)`;
  const received = trace.flatMap((item) => item.handoffs.filter((arrow) => arrow.to === name)
    .map((arrow) => handOff("Received from", item.module, arrow)));
  const sent = entry.handoffs.map((arrow) => handOff("Sent to", arrow.to, arrow));
  return [...content, h("p", { class: "break" }, h("strong", {}, `${entry.status}${time}: `), entry.detail), ...received, ...sent];
}

/** Draw the request-processing diagram. */
export async function render(historyId) {
  const result = await findResult(historyId, getState().lastResult);
  const holder = h("div");
  const details = h("div", { class: "stack-small", id: "stage-details", "aria-live": "polite" });

  /** Show the plain diagram or the request's path. */
  function show(mode) {
    const trace = mode === "path" ? result.trace : null;
    details.replaceChildren(h("p", { class: "muted" }, "Select a box to see what it does. You can also use Tab, then Enter or Space."));
    holder.replaceChildren(pipelineDiagram(trace, (name) => details.replaceChildren(...stageDetails(name, trace))));
  }

  show(result ? "path" : "all");
  return { element: h("div", { class: "stack" },
    pageHeader("How a Request Is Processed", "Explore each step. For a processed request, highlighted arrows show the information passed between steps."),
    card(result ? `Steps for request ${result.response.request_id}` : "Request processing diagram",
      result ? h("div", { class: "row" },
        segmented("Diagram view", [["path", "This request"], ["all", "All possible steps"]], "path", show),
        chip(result.response.decision, decisionLook(result.response.decision).color))
        : h("p", { class: "muted" }, "Process a request to highlight the steps it took."), holder),
    card("Step details", details)) };
}
