/* player.js - step-by-step replay controls used by the map, Search Lab and CSP pages. */
import { h, reducedMotion } from "./dom.js";
import { icon } from "./icons.js";

/**
 * Create replay controls.
 * total: the number of steps. onStep(position) draws the state after that many steps.
 * describe(position) returns the text for that state.
 * Returns the element, start() and stop().
 */
export function createPlayer({ total, onStep, describe, delay = 650 }) {
  let position = 0;
  let timer = null;
  const text = h("p", { class: "step-text small", "aria-live": "polite" });
  const range = h("input", { type: "range", min: 0, max: total, value: 0, "aria-label": "Step",
    onInput: (event) => { stop(); show(Number(event.target.value)); } });
  const playButton = control("play", "Play", () => (timer ? stop() : start()));

  /** Create one icon button. */
  function control(iconName, label, onClick) {
    return h("button", { type: "button", class: "button icon-only", "aria-label": label, onClick },
      icon(iconName, 18));
  }

  /** Draw one position. */
  function show(next) {
    position = Math.max(0, Math.min(total, next));
    range.value = position;
    text.textContent = `Step ${position} of ${total}. ${describe(position)}`;
    onStep(position);
  }

  /** Update the play button. */
  function setPlaying(playing) {
    playButton.replaceChildren(icon(playing ? "pause" : "play", 18));
    playButton.setAttribute("aria-label", playing ? "Pause" : "Play");
  }

  /** Stop the replay. */
  function stop() {
    clearInterval(timer);
    timer = null;
    setPlaying(false);
  }

  /** Play from the current step, or from the beginning if it has finished. */
  function start() {
    stop();
    if (position >= total) show(0);
    setPlaying(true);
    timer = setInterval(() => {
      show(position + 1);
      if (position >= total) stop();
    }, delay);
  }

  /** Play automatically, or show the final state if the user prefers less motion. */
  function autoStart() {
    if (reducedMotion()) show(total);
    else start();
  }

  const element = h("div", { class: "player no-print" },
    h("div", { class: "row" },
      control("previous", "Previous step", () => { stop(); show(position - 1); }), playButton,
      control("next", "Next step", () => { stop(); show(position + 1); })),
    range, text);
  show(0);
  return { element, start: autoStart, stop };
}
