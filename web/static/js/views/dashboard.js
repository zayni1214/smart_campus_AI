/* dashboard.js - overview, live counters and one-click demo scenarios. */
import { runScenario } from "../actions.js";
import { api } from "../api.js";
import { h } from "../components/dom.js";
import { icon } from "../components/icons.js";
import { card, pipelineStrip } from "../components/ui.js";
import { getState } from "../store.js";

const SCENARIO_COPY = {
  full_service: ["Full service request", "Accepted: priority estimated, rules checked, a room and time assigned, and a route found."],
  eligibility: ["Check a rule", "Answered: the campus rules support DrKhan's question."],
  navigation: ["Find a route", "Completed: a route was found between the selected locations."],
  logic_rejection: ["Missing prerequisite", "Rejected: the rules could not confirm the required prerequisite."],
  csp_rejection: ["No room or time available", "Rejected: every available slot was taken in this example."],
  input_rejection: ["Unknown location", "Rejected: the starting location is not on the campus map."],
  booking: ["Book the AI lab", "Accepted: the rules allow this request and a room and time were assigned."],
  urgent: ["Urgent lab request", "Accepted: priority estimated and a room and time assigned."],
  group_viva: ["Schedule a group viva", "Accepted: G4 was assigned a room and time."],
  group_rejection: ["Book for another group", "Rejected: Ali is not a member of G6."],
  second_viva_room: ["Use another viva room", "Accepted: Seminar Room was full, so Exam Hall was assigned and a route found."],
};

/** Create one counter tile. */
function counter(label, value) {
  return h("section", { class: "card" }, h("p", { class: "muted" }, label), h("p", { class: "stat-value" }, String(value)));
}

/** Draw the dashboard. */
export async function render() {
  const { counters } = await api.history();
  const { scenarios, pipelines } = getState().meta;
  const buttons = scenarios.map((scenario) => {
    const [title, summary] = SCENARIO_COPY[scenario.id] ?? [scenario.title, scenario.summary];
    const element = h("button", { type: "button", class: "scenario", onClick: () => runScenario(scenario.id, element) },
      h("strong", {}, title), h("span", { class: "muted small" }, summary));
    return element;
  });
  return { element: h("div", { class: "stack" },
    h("section", { class: "card hero" },
      h("h1", {}, "One smart service desk for the whole campus"),
      h("p", {}, "Submit a request and see which checks it passes, what service is assigned, and why."),
      h("div", { class: "row" }, h("a", { class: "button", href: "#/request" }, icon("request", 18), "New request"),
        h("a", { class: "button", href: "#/learning/pipeline" }, icon("pipeline", 18), "See how a request is handled"))),
    h("div", { class: "grid compact", "aria-live": "polite" },
      counter("Requests processed", counters.processed), counter("Accepted", counters.accepted),
      counter("Questions answered or routes found", counters.answered_or_completed), counter("Rejected", counters.rejected)),
    card("How a request is handled", h("p", { class: "muted" }, "The system runs only the steps needed for each request."),
      pipelineStrip(pipelines.Full_Service_Request)),
    h("h2", {}, "Try an example request"),
    h("p", { class: "muted" }, "Each example uses a fresh sample schedule. It does not change current bookings."),
    h("div", { class: "grid" }, buttons)) };
}
