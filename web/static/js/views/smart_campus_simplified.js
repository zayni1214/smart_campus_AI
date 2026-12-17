/* csp.js - the group viva problem with replay, and the booking timetable. */
import { api } from "../api.js";
import { createCspGraph } from "../components/cspGraph.js";
import { h, readable } from "../components/dom.js";
import { createPlayer } from "../components/player.js";
import { button, card, pageHeader, table, toggleSwitch, withBusy } from "../components/ui.js";

const TECHNIQUES = { mrv: "MRV: smallest domain first", degree: "DH: most constraints breaks ties",
  lcv: "LCV: least restrictive value first", forward_checking: "Forward checking" };

/** Create the timetable of rooms, bookings and confirmed group vivas. */
function timetable(state) {
  const rows = Object.entries(state.rooms).map(([room, { capacity }]) => ({ cells: [`${readable(room)} (capacity ${capacity})`,
    ...state.slots.map((slot) => state.bookings.filter((item) => item.room === room && item.slot === slot)
      .map((item) => item.user).join(", ") || "Free")] }));
  rows.push({ highlight: true, cells: ["Confirmed groups", ...state.slots.map((slot) => Object.entries(state.group_slots)
    .filter(([, value]) => value === slot).map(([group]) => group).join(", ") || "None")] });
  return h("div", { class: "timetable" }, table(["Room", ...state.slots.map((slot) => `Slot ${slot}`)], rows, "Bookings by room and slot"));
}

/** Draw the CSP page. */
export async function render() {
  const state = await api.cspState();
  const options = { mrv: true, degree: true, lcv: true, forward_checking: true };
  const graph = createCspGraph(state.viva_problem);
  const output = h("div", { class: "stack-small" });
  let player = null;
  let open = true;
  graph.show({ domains: Object.fromEntries(state.viva_problem.groups.map((group) => [group, state.slots])) });

  /** Solve the problem and replay every step. */
  async function solve() {
    const result = await withBusy(solveButton, () => api.solveGroups(options));
    if (!result || !open) return;
    player?.stop();
    const { steps, statistics } = result;
    const start = { assignment: {}, domains: steps[0].domains };
    player = createPlayer({ total: steps.length,
      /** Show the graph after one step. */
      onStep: (position) => {
        const step = position ? steps[position - 1] : start;
        graph.show({ ...step, current: step.variable });
      },
      /** Explain one step. */
      describe: (position) => (position ? steps[position - 1].detail : "No group has a slot yet.") });
    output.replaceChildren(h("p", {}, h("strong", {}, `Nodes explored: ${statistics.nodes_explored}. Backtracks: ${statistics.backtracks}. `
      + `Domain prunings: ${statistics.prunings}.`)), player.element);
    player.start();
  }

  const solveButton = button("Solve timetable", solve, { kind: "primary", iconName: "play" });
  return {
    /** Stop the replay when the user leaves the page. */
    cleanup: () => { open = false; player?.stop(); },
    element: h("div", { class: "stack" },
      pageHeader("CSP Scheduler", "Finds conflict-free slots. It runs only after rule checks allow a request."),
      h("div", { class: "grid-wide" },
        card("Group viva problem", h("p", { class: "muted small" }, "Each group shows its slot, or the slots that are still possible."), graph.element, output),
        card("Solver techniques", Object.entries(TECHNIQUES).map(([name, label]) =>
          toggleSwitch(label, options[name], (value) => { options[name] = value; })), solveButton,
        h("p", { class: "muted small" }, "Solving here is a demonstration. It does not change any bookings."))),
      h("div", { class: "grid-wide" }, card("Current bookings",
        h("p", { class: "muted small" }, "Group and individual vivas share Seminar Room and Exam Hall. Each room holds one booking in each slot."), timetable(state)),
      card("Group members (synthetic)", h("p", { class: "muted small" }, "These are made-up names. A student can book only for their own group. An instructor of AI can book for any group."),
        table(["Group", "Members"], Object.entries(state.group_members).map(([group, names]) => ({ cells: [group, names.join(", ")] })), "Group members")))) };
}
