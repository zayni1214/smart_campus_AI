/* store.js - a very small shared state with change listeners. */

const state = { meta: null, graphType: "weighted", lastResult: null };
const listeners = new Set();

/** Return the current shared state. */
export function getState() {
  return state;
}

/** Change part of the state and tell every listener. */
export function setState(changes) {
  Object.assign(state, changes);
  listeners.forEach((listener) => listener(state));
}

/** Call a function after every change; returns a function that stops listening. */
export function subscribe(listener) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
