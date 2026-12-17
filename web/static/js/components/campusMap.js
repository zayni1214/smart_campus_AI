/* campusMap.js - draws the campus map and highlights explored places and routes. */
import { h, readable, s } from "./dom.js";

const [SCALE, LEFT, TOP, WIDTH, HEIGHT] = [92, 70, 50, 1060, 570];
// Roads that are curved in the supplied diagram so they do not cross a place.
const CURVES = { "Admin_Block|Exam_Hall": [0, 62], "Main_Gate|Hostel": [70, -10], "Parking|Science_Block": [-18, 30] };

// These labels go above their place because another label is close by.
const LABEL_ABOVE = ["Medical_Center", "Student_Services"];

/** Return the same key for both directions of a road. */
const roadKey = (a, b) => [a, b].sort().join("|");

/**
 * Create a campus map from /api/graph data.
 * onSelect(node) is called when the user chooses a place (optional).
 * Returns the element and show({ explored, path, source, destination, color }).
 */
export function createCampusMap(graph, { onSelect } = {}) {
  const roads = {};
  const places = {};
  const highest = Math.max(...Object.values(graph.nodes).map((node) => node.y));

  /** Convert map coordinates to drawing coordinates (the y axis points up on the map). */
  const point = (name) => {
    const { x, y } = graph.nodes[name];
    return [LEFT + x * SCALE, TOP + (highest - y) * SCALE];
  };

  /** Return the shape of a road and the position of its weight label. */
  function roadShape(a, b) {
    const [[x1, y1], [x2, y2]] = [point(a), point(b)];
    const [dx, dy] = CURVES[roadKey(a, b)] ?? [0, 0];
    const [cx, cy] = [(x1 + x2) / 2 + dx, (y1 + y2) / 2 + dy];
    return { d: `M${x1} ${y1}Q${cx} ${cy} ${x2} ${y2}`,
      x: (x1 + x2 + 2 * cx) / 4, y: (y1 + y2 + 2 * cy) / 4 };
  }

  const roadLayer = graph.edges.map(({ a, b, weight }) => {
    const { d, x, y } = roadShape(a, b);
    roads[roadKey(a, b)] = s("path", { class: "road", d, pathLength: 1 },
      s("title", {}, `${readable(a)} to ${readable(b)}: cost ${weight}`));
    return [roads[roadKey(a, b)], s("text", { class: "road-weight", x, y: y + 5 }, String(weight))];
  });

  const placeLayer = Object.keys(graph.nodes).map((name) => {
    const [x, y] = point(name);
    const connected = graph.edges.filter((edge) => edge.a === name || edge.b === name)
      .map((edge) => `${readable(edge.a === name ? edge.b : edge.a)} (${edge.weight})`);
    const details = `${readable(name)} at (${graph.nodes[name].x}, ${graph.nodes[name].y}). Roads: ${connected.join(", ")}`;
    const order = s("text", { class: "order", x, y: y + 4 });
    const interactive = onSelect && { role: "button", tabindex: 0, "aria-label": details,
      onClick: () => onSelect(name),
      onKeydown: (event) => {
        if (event.key !== "Enter" && event.key !== " ") return;
        event.preventDefault();
        onSelect(name);
      } };
    const element = s("g", { class: "place", ...interactive }, s("title", {}, details),
      s("circle", { cx: x, cy: y, r: 17 }), order,
      s("text", { x, y: LABEL_ABOVE.includes(name) ? y - 25 : y + 39 }, readable(name)));
    places[name] = { element, order };
    return element;
  });

  /** Highlight explored places (in order) and a final path. */
  function show({ explored = [], path = [], source, destination, color } = {}) {
    Object.entries(places).forEach(([name, { element, order }]) => {
      const first = explored.indexOf(name);
      element.classList.toggle("explored", first >= 0);
      element.classList.toggle("current", !path.length && explored.at(-1) === name);
      element.classList.toggle("on-path", path.includes(name));
      element.classList.toggle("endpoint", name === source || name === destination);
      order.textContent = first >= 0 ? String(first + 1)
        : { [destination]: "B", [source]: "A" }[name] ?? "";
      element.style.setProperty("--path-color", color ?? "var(--secondary)");
    });
    Object.values(roads).forEach((road) => road.classList.remove("on-path"));
    path.slice(1).forEach((name, index) => {
      const road = roads[roadKey(path[index], name)];
      road.style.setProperty("--path-color", color ?? "var(--secondary)");
      road.style.animationDelay = `${index * 350}ms`;
      road.classList.add("on-path");
    });
  }

  const label = `Campus map with ${Object.keys(graph.nodes).length} places, ${graph.graph_type} roads`;
  const drawing = s("svg", { viewBox: `0 0 ${WIDTH} ${HEIGHT}`, role: onSelect ? "group" : "img", "aria-label": label },
    roadLayer.map(([road]) => road), roadLayer.map(([, text]) => text), placeLayer);
  return { element: h("div", { class: "diagram-scroll", style: { "--min-width": "680px" } }, drawing), show };
}
