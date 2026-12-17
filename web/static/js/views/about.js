/* about.js - modules, responsibilities, team split and marking rubric. */
import { h } from "../components/dom.js";
import { card, pageHeader, stageChip, table } from "../components/ui.js";

const MODULES = [
  ["Preprocessing", "Checks and cleans the form, then builds one standard request."],
  ["Router", "Uses the request type to choose the modules and their order."],
  ["ANN", "Predicts priority with a Perceptron baseline and a 7-4-3-4 MLP."],
  ["Logic_KB", "Uses propositional and first-order rules to decide what is allowed, and explains why."],
  ["CSP", "Finds a slot and room without conflicts, after rule checks pass. It serves waiting requests by MLP priority."],
  ["Search", "Finds routes with BFS, A* or UCS. Six more algorithms are for comparison."],
  ["Final_Response", "Combines the results of the modules that ran into one answer."],
];
const RESPONSIBILITIES = [["User intent", "User input"], ["Control flow", "Request Router"],
  ["Priority estimation", "ANN"], ["Permission and rules", "Rule engine"], ["Allocation", "CSP"],
  ["Navigation", "Search"], ["Communication", "Final Response"]];
const TEAM = [["Student 1", "Search and Navigation"], ["Student 2", "Rule engine and CSP"],
  ["Student 3", "ANN (Perceptron and MLP)"], ["Everyone", "Preprocessing, Router, Final Response, CLI and web UI"]];
const RUBRIC = [["Input and Preprocessing", "10"], ["ANN Priority Prediction", "20"], ["Logic and Rule Checking", "20"],
  ["CSP Scheduler / Control Allocation", "15"], ["Search Navigation", "15"], ["Final Response and Integration", "10"],
  ["Documentation and Code Quality", "10"], ["Total", "100"]];

/** Create a card that contains a simple two-column table. */
function tableCard(title, headings, rows) {
  return card(title, table(headings, rows.map((cells) => ({ cells, highlight: cells[0] === "Total" })), title));
}

/** Draw the About page. */
export async function render() {
  return { element: h("div", { class: "stack" },
    pageHeader("About", "Classical AI and neural networks working as one campus service desk."),
    h("div", { class: "grid" }, MODULES.map(([name, text]) => h("section", { class: "card" }, stageChip(name), h("p", {}, text)))),
    h("div", { class: "split" }, tableCard("Who decides what", ["Responsibility", "Module"], RESPONSIBILITIES),
      tableCard("Team", ["Member", "Work"], TEAM), tableCard("Marking rubric", ["Component", "Marks"], RUBRIC))) };
}
