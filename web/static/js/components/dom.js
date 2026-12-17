/* dom.js - creates HTML and SVG elements. Text is always added as text, never as HTML. */

const SVG_NAMESPACE = "http://www.w3.org/2000/svg";

/** Set one attribute, event handler or property on an element. */
function setProperty(element, name, value) {
  if (value === undefined || value === null || value === false) return;
  if (name.startsWith("on")) element.addEventListener(name.slice(2).toLowerCase(), value);
  else if (name === "style") Object.entries(value).forEach(([key, item]) => element.style.setProperty(key, item));
  else if (name === "value") element.value = value;
  else element.setAttribute(name, value === true ? "" : value);
}

/** Add properties and children (elements, text or lists) to an element. */
function fill(element, properties, children) {
  element.append(...children.flat(Infinity)
    .filter((child) => child !== null && child !== undefined && child !== false));
  Object.entries(properties ?? {}).forEach(([name, value]) => setProperty(element, name, value));
  return element;
}

/** Create an HTML element, for example h("p", { class: "muted" }, "Hello"). */
export function h(tag, properties, ...children) {
  return fill(document.createElement(tag), properties, children);
}

/** Create an SVG element. */
export function s(tag, properties, ...children) {
  return fill(document.createElementNS(SVG_NAMESPACE, tag), properties, children);
}

/** Return a function that waits for a short pause before running. */
export function debounce(action, delay = 180) {
  let timer;
  return (...values) => {
    clearTimeout(timer);
    timer = setTimeout(() => action(...values), delay);
  };
}

/** Return a readable name, for example "AI_Lab" becomes "AI Lab". */
export function readable(name) {
  return String(name ?? "").replaceAll("_", " ");
}

/** Return true if the user prefers less animation. */
export function reducedMotion() {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}
