/* pipelineDiagram.js - an SVG version of the master architecture diagram. */
import { h, readable, s } from "./dom.js";
import { stageColor, stageLabel } from "./ui.js";

const [WIDTH, HEIGHT] = [1700, 780];

// name: [center x, center y, width, height, shape, lines of text]
const NODES = {
  User_Request: [84, 300, 140, 64, "box", ["(request form)"]],
  Preprocessing: [262, 300, 176, 160, "box", ["check answers", "clean values", "identify request type", "create standard request", "prepare information"]],
  Router: [470, 300, 200, 124, "diamond", ["which steps?"]],
  Navigation_Only: [1180, 50, 180, 46, "note", []],
  Eligibility_Check: [710, 130, 200, 50, "note", []],
  Booking_or_Scheduling: [710, 235, 200, 50, "note", []],
  Urgent_Service_Request: [710, 400, 200, 50, "note", []],
  Full_Service_Request: [710, 510, 200, 50, "note", []],
  ANN: [930, 455, 178, 92, "box", ["Perceptron baseline", "main model: MLP"]],
  Logic_KB: [1000, 270, 170, 116, "box", ["Rule engine", "permission check", "show reasoning"]],
  Eligible_Allowed: [1150, 380, 160, 96, "diamond", []],
  CSP: [1345, 380, 150, 116, "box", ["room and time", "MRV / DH / LCV", "forward checking"]],
  Route_Guidance: [1545, 450, 200, 104, "diamond", []],
  Search: [1535, 170, 220, 196, "box", ["Used by the app:", "BFS, A*, UCS fallback", "Comparisons:", "DFS / DLS / IDS", "Bidirectional", "Greedy / RBFS"]],
  Rejected_Explain: [1150, 685, 176, 72, "box", ["explain why it stopped"]],
  Final_Response: [1545, 660, 200, 130, "box", ["priority, permission", "room/time, route", "explanation"]],
};

// [from, to, label, path, label x, label y, color of a dashed summary arrow]
const EDGES = [
  ["User_Request", "Preprocessing", "", "M154 300H171"],
  ["Preprocessing", "Router", "", "M350 300H367"],
  ["Router", "Navigation_Only", "route request", "M470 238V50H1087", 760, 42],
  ["Router", "Eligibility_Check", "rules question", "M515 266V130H607", 548, 121],
  ["Router", "Booking_or_Scheduling", "booking request", "M545 284V235H607", 560, 226],
  ["Router", "Urgent_Service_Request", "urgent request", "M545 316V400H607", 564, 391],
  ["Router", "Full_Service_Request", "full-service request", "M515 334V510H607", 546, 501],
  ["Navigation_Only", "Search", "starting point + destination", "M1270 50H1535V69", 1400, 42],
  ["Eligibility_Check", "Logic_KB", "question + facts", "M810 130H1000V209", 900, 121],
  ["Booking_or_Scheduling", "Logic_KB", "check permission", "M810 235H912", 862, 203],
  ["Urgent_Service_Request", "ANN", "request details", "M810 400H824V435H838", 872, 391],
  ["Full_Service_Request", "ANN", "request details", "M810 510H824V475H838", 872, 528],
  ["ANN", "Logic_KB", "priority estimate", "M960 409V331", 960, 374],
  ["Logic_KB", "Eligible_Allowed", "permission result", "M1085 290H1150V329", 1146, 281],
  ["Eligible_Allowed", "CSP", "Yes", "M1230 380H1267", 1249, 371],
  ["Eligible_Allowed", "Rejected_Explain", "No", "M1150 428V646", 1166, 520],
  ["CSP", "Search", "assigned location", "M1345 322V170H1422", 1345, 250],
  ["CSP", "Route_Guidance", "room and time ready", "M1420 410H1430V450H1443", 1400, 470],
  ["Route_Guidance", "Search", "yes: assigned location", "M1545 398V271", 1545, 336],
  ["Route_Guidance", "Final_Response", "no: assignment only", "M1545 502V592", 1545, 548],
  ["Search", "Final_Response", "route found", "M1645 170H1674V660H1648", 1638, 310],
  ["Logic_KB", "Final_Response", "answer to rules question", "M1055 328V745H1545V728", 1330, 739],
  ["Rejected_Explain", "Final_Response", "decision and reason", "M1238 690H1442", 1372, 683],
  ["ANN", "Final_Response", "priority estimate", "M930 501V608H1442", 930, 572, "--m-ann"],
  ["Logic_KB", "Final_Response", "permission and explanation", "M1035 328V628H1442", 1035, 546, "--m-logic"],
  ["CSP", "Final_Response", "room and time", "M1310 438V648H1442", 1310, 560, "--m-csp"],
];

// The handout text also allows failures here (stages A, C and D). They are not
// in the master diagram, so they are drawn only when a request really fails.
const FAILURE_EDGES = [
  ["Preprocessing", "Rejected_Explain", "failure detected (A)", "M262 380V690H1059", 640, 682],
  ["Router", "Rejected_Explain", "failure detected", "M470 362V675H1059", 640, 667],
  ["CSP", "Rejected_Explain", "failure detected (C)", "M1285 438V705H1241", 1285, 500],
  ["Search", "Rejected_Explain", "failure detected (D)", "M1431 268V532H1200V646", 1330, 524],
];

const SHAPES = {
  /** Draw a rounded box. */
  box: (x, y, w, h_) => s("rect", { class: "shape", x: x - w / 2, y: y - h_ / 2, width: w, height: h_, rx: 12 }),
  /** Draw a decision diamond. */
  diamond: (x, y, w, h_) => s("path", { class: "shape", d: `M${x - w / 2} ${y}L${x} ${y - h_ / 2}L${x + w / 2} ${y}L${x} ${y + h_ / 2}Z` }),
  /** Draw a note with a folded corner. */
  note: (x, y, w, h_) => s("path", { class: "shape", d: `M${x - w / 2} ${y - h_ / 2}H${x + w / 2 - 12}l12 12V${y + h_ / 2}H${x - w / 2}Z` }),
};

/** Draw one box, diamond or note as a button that shows its details. */
function drawNode(name, active, onSelect) {
  const [x, y, width, height, shape, lines] = NODES[name];
  const title = name in stageTitles ? stageTitles[name] : [stageLabel(name)];
  const texts = [...title.map((text) => ["title", text]), ...lines.map((text) => ["", text])];
  const start = y - ((texts.length - 1) * 20) / 2 + 5;
  return s("g", { class: `pipeline-node ${active ? "active" : ""}`, style: { "--chip": stageColor(name) },
    "data-stage": name, role: "button", tabindex: 0, "aria-pressed": "false", "aria-label": `${stageLabel(name)}: show details`,
    onClick: () => onSelect(name),
    onKeydown: (event) => {
      if (event.key !== "Enter" && event.key !== " ") return;
      event.preventDefault();
      onSelect(name);
    } },
    SHAPES[shape](x, y, width, height),
    texts.map(([kind, text], index) => s("text", { class: kind, x, y: start + index * 20 }, text)));
}

// Long titles are split so that they fit inside their diamonds.
const stageTitles = {
  Eligible_Allowed: ["Eligible /", "Allowed?"],
  Route_Guidance: ["Route guidance", "needed?"],
};

const edgeName = (name) => name === "Logic_KB" ? "Rule engine" : readable(name);

/** Draw one labelled arrow. */
function drawEdge([from, to, label, d, x, y, color], active, failure = false) {
  const style = { "--edge": failure ? "var(--danger)" : color ? `var(${color})` : "var(--muted)" };
  return s("g", { class: `pipeline-edge ${active ? "active" : ""} ${color ? "dashed" : ""}`, style },
    s("title", {}, `${edgeName(from)} to ${edgeName(to)}${label ? `: ${label}` : ""}`),
    s("path", { d, "marker-end": `url(#${active ? "arrow-active" : "arrow"})` }),
    label && s("text", { x, y }, label));
}

/** Create an arrowhead. */
function arrowhead(id, color) {
  return s("marker", { id, viewBox: "0 0 10 10", refX: 8, refY: 5, markerWidth: 11, markerHeight: 11,
    markerUnits: "userSpaceOnUse", orient: "auto" }, s("path", { d: "M0 0L10 5L0 10Z", style: { fill: color, stroke: "none" } }));
}

/** Draw a background group; its label is placed where no arrow passes. */
function group(x, y, width, height, label, labelY = y + 24) {
  return [s("rect", { class: "group-box", x, y, width, height, rx: 18 }),
    s("text", { x: x + 16, y: labelY, "font-size": 16, "font-weight": 700 }, label)];
}

/**
 * Create the diagram. Pass a result's trace to highlight the path that was
 * really taken; every highlighted arrow is a hand-off recorded by the engine.
 * onSelect(name) is called when the user clicks a box or presses Enter or Space.
 */
export function pipelineDiagram(trace, onSelect) {
  const visited = new Set((trace ?? []).filter((entry) => entry.status !== "skipped").map((entry) => entry.module));
  const arrows = (trace ?? []).flatMap((entry) => entry.handoffs.map((arrow) => [entry.module, arrow.to, arrow.label]));

  /** Return true if the engine recorded this arrow. Only Logic/KB has two arrows to one box. */
  const isActive = ([from, to, label]) => arrows.some((arrow) => arrow[0] === from && arrow[1] === to
    && (from !== "Logic_KB" || arrow[2] === label));

  /** Mark the chosen box and report it. */
  function select(name) {
    drawing.querySelectorAll(".pipeline-node").forEach((node) => {
      node.classList.toggle("selected", node.dataset.stage === name);
      node.setAttribute("aria-pressed", String(node.dataset.stage === name));
    });
    onSelect(name);
  }

  const drawing = s("svg", { viewBox: `0 0 ${WIDTH} ${HEIGHT}`, class: trace ? "has-run" : "", role: "group",
    "aria-label": trace ? `Pipeline path: ${[...visited].map(stageLabel).join(", ")}` : "Master architecture diagram" },
  s("defs", {}, arrowhead("arrow", "var(--muted)"), arrowhead("arrow-active", "var(--primary)")),
  group(6, 180, 354, 214, "Request setup"), group(830, 82, 830, 440, "AI methods"),
  group(1012, 584, 648, 186, "Final answer", 764),
  EDGES.map((edge) => drawEdge(edge, isActive(edge))),
  FAILURE_EDGES.filter(isActive).map((edge) => drawEdge(edge, true, true)),
  Object.keys(NODES).map((name) => drawNode(name, visited.has(name), select)));
  return h("div", { class: "diagram-scroll", tabindex: 0, role: "region", "aria-label": "Pipeline diagram, scrollable",
    style: { "--min-width": "1060px" } }, drawing);
}
