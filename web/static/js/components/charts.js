/* charts.js - hand-drawn SVG charts with tooltips: bars, lines and a heatmap. */
import { h, s } from "./dom.js";
import { table } from "./ui.js";

/** Remove the current tooltip. */
function hideTooltip() {
  document.querySelector(".chart-tooltip")?.remove();
}

/** Show a tooltip near a point on the screen and keep it inside the window. */
function showTooltip(x, y, ...content) {
  hideTooltip();
  const tip = h("div", { class: "chart-tooltip" }, content);
  document.body.append(tip);
  const box = tip.getBoundingClientRect();
  tip.style.left = `${Math.max(8, Math.min(x + 14, innerWidth - box.width - 8))}px`;
  tip.style.top = `${Math.max(8, y - box.height - 12)}px`;
}

/** Give an SVG shape a tooltip that works with both a pointer and the keyboard. */
function addTooltip(shape, value, text) {
  /** Show the tooltip above the shape. */
  const show = () => {
    const box = shape.getBoundingClientRect();
    showTooltip(box.left + box.width / 2, box.top, h("strong", {}, String(value)), ` ${text}`);
  };
  shape.addEventListener("pointerenter", show);
  shape.addEventListener("focus", show);
  shape.addEventListener("pointerleave", hideTooltip);
  shape.addEventListener("blur", hideTooltip);
  return shape;
}

/** Put a chart under its title. A chart with a minimum width can scroll on a phone. */
function chartFigure(title, minWidth, chart, ...extras) {
  return h("figure", { class: "chart stack-small" }, h("h3", {}, title), extras,
    h("div", { class: "diagram-scroll", style: { "--min-width": minWidth } }, chart));
}

/** Create a horizontal SVG bar chart for one measure. Rows are { label, value, detail }. */
export function barChart(title, rows) {
  const [width, rowHeight, left, barHeight, corner] = [380, 36, 126, 18, 4];
  const largest = Math.max(...rows.map((row) => row.value), 1);
  const height = rows.length * rowHeight;
  const bars = rows.map(({ label, value, detail }, index) => {
    const middle = index * rowHeight + rowHeight / 2;
    const [top, end] = [middle - barHeight / 2, left + Math.max(corner, (value / largest) * (width - left - 34))];
    const shape = s("g", { class: "chart-row", role: "listitem", tabindex: 0, "aria-label": `${label}: ${value}. ${detail}` },
      s("rect", { class: "chart-hit", x: 0, y: index * rowHeight + 1, width, height: rowHeight - 2, rx: 8 }),
      s("text", { class: "chart-text", x: 4, y: middle + 5 }, label),
      s("path", { class: "chart-bar", d: `M${left} ${top}H${end - corner}q${corner} 0 ${corner} ${corner}`
        + `V${top + barHeight - corner}q0 ${corner} ${-corner} ${corner}H${left}Z` }),
      s("text", { class: "chart-text strong", x: end + 8, y: middle + 5 }, String(value)));
    return addTooltip(shape, value, `${label}. ${detail}`);
  });
  return chartFigure(title, "0px", s("svg", { viewBox: `0 0 ${width} ${height}`, role: "list", "aria-label": title,
    style: { "max-width": `${width * 1.2}px` } },
    bars, s("line", { x1: left, x2: left, y1: 0, y2: height, stroke: "var(--control-border)" })));
}

/**
 * Create a line chart with a crosshair and one tooltip for all lines.
 * Series are { name, color, values }, and every series shares the same x positions.
 */
export function lineChart(title, series, xName) {
  const [width, height, left, right, top, bottom] = [900, 290, 46, 14, 14, 42];
  const count = series[0].values.length;
  const highest = Math.ceil(Math.max(...series.flatMap((item) => item.values)) * 2) / 2;
  /** Convert a position in the data to an x coordinate. */
  const x = (index) => left + (index / (count - 1)) * (width - left - right);
  /** Convert a value to a y coordinate. */
  const y = (value) => top + (1 - value / highest) * (height - top - bottom);
  const ticks = Array.from({ length: highest * 2 + 1 }, (_, index) => index / 2);
  const crosshair = s("line", { y1: top, y2: height - bottom, stroke: "var(--muted)", visibility: "hidden" });
  const dots = series.map((item) => s("circle", { r: 4, fill: item.color, stroke: "var(--surface)",
    "stroke-width": 2, visibility: "hidden" }));
  let selected = count - 1;

  const chart = s("svg", { viewBox: `0 0 ${width} ${height}`, role: "img", tabindex: 0,
    "aria-label": `${title}. Use the left and right arrow keys to read values.` },
  ticks.map((value) => [
    s("line", { x1: left, x2: width - right, y1: y(value), y2: y(value), stroke: "var(--grid)" }),
    s("text", { x: left - 8, y: y(value) + 4, "text-anchor": "end", "font-size": 12 }, value.toFixed(1))]),
  [0, 0.25, 0.5, 0.75, 1].map((part) => {
    const index = Math.round(part * (count - 1));
    return s("text", { x: x(index), y: height - bottom + 18, "font-size": 12,
      "text-anchor": part === 1 ? "end" : "middle" }, String(index + 1));
  }),
  s("text", { x: (left + width - right) / 2, y: height - 4, "text-anchor": "middle", "font-size": 12 }, xName),
  series.map((item) => s("path", { fill: "none", stroke: item.color, "stroke-width": 2, "stroke-linejoin": "round",
    d: item.values.map((value, index) => `${index ? "L" : "M"}${x(index).toFixed(1)} ${y(value).toFixed(1)}`).join("") })),
  crosshair, dots);

  /** Move the crosshair to one x position and show all values there. */
  function select(index) {
    selected = Math.max(0, Math.min(count - 1, index));
    const box = chart.getBoundingClientRect();
    crosshair.setAttribute("x1", x(selected));
    crosshair.setAttribute("x2", x(selected));
    crosshair.setAttribute("visibility", "visible");
    series.forEach((item, number) => {
      dots[number].setAttribute("cx", x(selected));
      dots[number].setAttribute("cy", y(item.values[selected]));
      dots[number].setAttribute("visibility", "visible");
    });
    showTooltip(box.left + (x(selected) / width) * box.width, box.top + 40,
      h("div", {}, `${xName} ${selected + 1}`),
      series.map((item) => h("div", { class: "legend" }, h("span", { style: { "--key": item.color } },
        h("i"), h("strong", {}, item.values[selected].toFixed(4)), item.name))));
  }

  /** Hide the crosshair, the dots and the tooltip. */
  function clear() {
    [crosshair, ...dots].forEach((item) => item.setAttribute("visibility", "hidden"));
    hideTooltip();
  }

  chart.addEventListener("pointermove", (event) => {
    const box = chart.getBoundingClientRect();
    const position = ((event.clientX - box.left) / box.width) * width;
    select(Math.round(((position - left) / (width - left - right)) * (count - 1)));
  });
  chart.addEventListener("pointerleave", clear);
  chart.addEventListener("focus", () => select(selected));
  chart.addEventListener("blur", clear);
  chart.addEventListener("keydown", (event) => {
    const move = { ArrowLeft: -10, ArrowRight: 10 }[event.key];
    if (!move) return;
    event.preventDefault();
    select(selected + move);
  });
  return chartFigure(title, "560px", chart, h("div", { class: "legend" },
    series.map((item) => h("span", { style: { "--key": item.color } }, h("i"), item.name))));
}

/** Create an SVG confusion-matrix heatmap, with the same values in a table. */
export function heatmap(title, labels, matrix) {
  const [cellWidth, cellHeight, left, top, gap] = [64, 42, 84, 30, 2];
  const [width, height] = [left + labels.length * cellWidth, top + labels.length * cellHeight];
  const largest = Math.max(...matrix.flat(), 1);
  const cells = matrix.flatMap((row, rowIndex) => row.map((value, column) => {
    const [x, y] = [left + column * cellWidth, top + rowIndex * cellHeight];
    const text = `actual ${labels[rowIndex]}, predicted ${labels[column]}`;
    const shape = s("g", { class: "chart-cell", role: "listitem", tabindex: 0, "aria-label": `${value}: ${text}` },
      s("rect", { x: x + gap / 2, y: y + gap / 2, width: cellWidth - gap, height: cellHeight - gap, rx: 6,
        style: { fill: `color-mix(in srgb, var(--series-1) ${Math.round((value / largest) * 55)}%, var(--surface))` } }),
      s("text", { class: "chart-text strong middle", x: x + cellWidth / 2, y: y + cellHeight / 2 + 5 }, String(value)));
    return addTooltip(shape, value, text);
  }));
  const chart = s("svg", { viewBox: `0 0 ${width} ${height}`, role: "list", "aria-label": title, style: { "max-width": `${width * 1.3}px` } },
    labels.map((label, index) => [
      s("text", { class: "chart-text middle", x: left + (index + 0.5) * cellWidth, y: top - 12 }, label),
      s("text", { class: "chart-text", x: 4, y: top + (index + 0.5) * cellHeight + 5 }, label)]), cells);
  const rows = matrix.map((row, index) => ({ cells: [labels[index], ...row.map(String)] }));
  return h("div", { class: "stack-small" },
    chartFigure(title, "0px", chart,
      h("p", { class: "muted small" }, "Rows are the actual class and columns are the predicted class.")),
    h("details", {}, h("summary", {}, "Show as a table"), table(["Actual", ...labels], rows, `${title} as a table`)));
}
