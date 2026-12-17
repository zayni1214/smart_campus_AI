/* cspGraph.js - draws the G1 to G6 constraint graph like the supplied CSP diagram. */
import { h, s } from "./dom.js";

const POSITIONS = { G1: [70, 120], G4: [430, 130], G3: [660, 122], G6: [960, 200], G2: [210, 275], G5: [810, 275] };
const LOOK = {
  "all different": ["--rule-diff", "!="],
  "examiner clash": ["--rule-examiner", "!= examiner clash"],
  "supervisor clash": ["--rule-supervisor", "!= supervisor clash"],
  precedence: ["--rule-precedence", "< precedence"],
};

/** Return the text color that is readable on a slot's shade. */
function inkFor(slot) {
  return slot === 4 ? "var(--ink-light)" : "var(--ink-dark)";
}

/** Draw one constraint. The examiner clash is curved, as in the diagram. */
function drawConstraint({ a, b, label }) {
  const [[x1, y1], [x2, y2]] = [POSITIONS[a], POSITIONS[b]];
  const [color, text] = LOOK[label];
  const lift = label === "examiner clash" ? 150 : 0;
  const isArrow = label === "precedence";
  const end = isArrow ? [x2 - 50, y2] : [x2, y2];
  const [middleX, middleY] = [(x1 + end[0]) / 2, (y1 + end[1]) / 2];
  return [s("path", { class: "csp-edge", style: { "--edge": `var(${color})` }, "marker-end": isArrow && "url(#csp-arrow)",
    d: `M${x1} ${y1}Q${middleX} ${middleY - lift} ${end[0]} ${end[1]}` }),
  s("text", { class: "csp-label", x: middleX, y: middleY - lift / 2 - 8 }, text)];
}

/**
 * Create the constraint graph.
 * Returns the element and show({ assignment, domains, current }).
 */
export function createCspGraph(problem) {
  const nodes = Object.fromEntries(problem.groups.map((name) => {
    const [x, y] = POSITIONS[name];
    const title = s("text", { x, y: y - 4 }, name);
    const domain = s("text", { class: "domain", x, y: y + 16 });
    const box = s("rect", { x: x - 48, y: y - 29, width: 96, height: 58, rx: 15 });
    return [name, { element: s("g", { class: "csp-node" }, box, title, domain), title, domain, box }];
  }));

  /** Show assigned slots, remaining domains and the group being worked on. */
  function show({ assignment = {}, domains = {}, current = null } = {}) {
    Object.entries(nodes).forEach(([name, { element, title, domain, box }]) => {
      const slot = assignment[name];
      const ink = slot ? inkFor(slot) : "var(--text)";
      box.style.fill = slot ? `var(--slot-${slot})` : "var(--surface)";
      title.style.fill = ink;
      domain.style.fill = ink;
      domain.textContent = slot ? `Slot ${slot}` : `{${(domains[name] ?? []).join(", ")}}`;
      element.classList.toggle("current", name === current);
    });
  }

  const constraints = problem.constraints.map(drawConstraint);
  const drawing = s("svg", { viewBox: "0 0 1030 325", role: "img", "aria-label": "Constraint graph for groups G1 to G6" },
    s("defs", {}, s("marker", { id: "csp-arrow", viewBox: "0 0 10 10", refX: 8, refY: 5, markerWidth: 6, markerHeight: 6, orient: "auto" },
      s("path", { d: "M0 0L10 5L0 10Z", style: { fill: "var(--rule-precedence)" } }))),
    constraints.map(([path]) => path), Object.values(nodes).map((node) => node.element), constraints.map(([, text]) => text));
  return { element: h("div", { class: "diagram-scroll", style: { "--min-width": "680px" } }, drawing), show };
}
