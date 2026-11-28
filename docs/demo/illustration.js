"use strict";

const $ = (selector) => document.querySelector(selector);
const escapeText = (value) => String(value).replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]);
const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
let current = Math.max(0, EXPLAINER.chapters.findIndex((chapter) => chapter.id === location.hash.slice(1)));
let progress = reducedMotion.matches ? 1 : 0;
let playing = !reducedMotion.matches;
let speed = 1;
let activeStep = -1;
let previousFrame = 0;
let paths = [];

function marker(type) {
  return `<marker id="arrow-${type}" viewBox="0 0 8 8" markerWidth="7" markerHeight="7" refX="7" refY="4" orient="auto"><path d="M0 0L8 4L0 8Z" fill="var(--${type})"/></marker>`;
}

function nodeMarkup(node) {
  return `<g class="node ${escapeText(node.type)}" data-node="${escapeText(node.id)}" data-step="${node.step}" data-detail="${escapeText(node.detail || node.subtitle || node.title)}" tabindex="0" role="button" aria-label="Inspect ${escapeText(node.title)}"><rect x="${node.x}" y="${node.y}" width="${node.w}" height="${node.h}" rx="8"/><text class="node-title" x="${node.x + 18}" y="${node.y + 40}">${escapeText(node.title)}</text><text class="node-subtitle" x="${node.x + 18}" y="${node.y + 68}">${escapeText(node.subtitle || "")}</text></g>`;
}

function edgeMarkup(edge, nodes) {
  const from = nodes.get(edge.from);
  const to = nodes.get(edge.to);
  const x1 = from.x + from.w;
  const y1 = from.y + from.h / 2;
  const x2 = to.x;
  const y2 = to.y + to.h / 2;
  const bend = x1 + (x2 - x1) / 2;
  const d = `M${x1} ${y1}C${bend} ${y1} ${bend} ${y2} ${x2} ${y2}`;
  return `<g class="edge ${escapeText(edge.type)}" data-step="${edge.step}"><path data-flow="${(edge.flow || [edge.step]).join(" ")}" d="${d}" marker-end="url(#arrow-${escapeText(edge.type)})"/>${edge.label ? `<text class="edge-label" x="${bend}" y="${(y1 + y2) / 2 - 10}" text-anchor="middle">${escapeText(edge.label)}</text>` : ""}</g>`;
}

function draw(chapter) {
  const nodes = new Map(chapter.nodes.map((node) => [node.id, node]));
  const types = Object.keys(EXPLAINER.types);
  return `<svg viewBox="0 0 1000 560" role="img" aria-label="${escapeText(chapter.title)}"><defs>${types.map(marker).join("")}</defs>${chapter.edges.map((edge) => edgeMarkup(edge, nodes)).join("")}${chapter.nodes.map(nodeMarkup).join("")}</svg>`;
}

function render() {
  const chapter = EXPLAINER.chapters[current];
  document.title = `${String(current + 1).padStart(2, "0")} · ${chapter.title} — ${EXPLAINER.title}`;
  document.documentElement.style.setProperty("--chapter-count", EXPLAINER.chapters.length);
  $("#scope").textContent = EXPLAINER.scope;
  $("#dialog-scope").textContent = EXPLAINER.scope;
  $("#legend").innerHTML = Object.entries(EXPLAINER.types).map(([type, label]) => `<span class="${escapeText(type)}">${escapeText(label)}</span>`).join("");
  $("#chapters").innerHTML = EXPLAINER.chapters.map((item, index) => `<button data-chapter="${index}" aria-current="${index === current ? "step" : "false"}"><small>${String(index + 1).padStart(2, "0")}</small>${escapeText(item.short)}</button>`).join("");
  $("#chapter-number").textContent = `CHAPTER ${String(current + 1).padStart(2, "0")} / ${String(EXPLAINER.chapters.length).padStart(2, "0")}`;
  $("#chapter-title").textContent = chapter.title;
  $("#chapter-description").textContent = chapter.description;
  $("#chapter-sources").innerHTML = chapter.sources.map((key) => `<a href="${escapeText(EXPLAINER.sources[key].url)}" target="_blank" rel="noreferrer">${escapeText(EXPLAINER.sources[key].title)} ↗</a>`).join("");
  $("#stage").innerHTML = draw(chapter);
  $("#takeaway").textContent = chapter.takeaway;
  $("#notes").innerHTML = chapter.notes;
  $("#previous").disabled = current === 0;
  $("#next").disabled = current === EXPLAINER.chapters.length - 1;
  $("#position").textContent = `${String(current + 1).padStart(2, "0")} / ${String(EXPLAINER.chapters.length).padStart(2, "0")} · ${chapter.short.toUpperCase()}`;
  paths = [...document.querySelectorAll("[data-flow]")].map((path) => {
    const particle = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    particle.setAttribute("r", "5");
    particle.setAttribute("class", "packet");
    path.parentNode.appendChild(particle);
    return { path, particle, length: path.getTotalLength(), beats: path.dataset.flow.split(" ").map(Number) };
  });
  progress = reducedMotion.matches ? 1 : 0;
  playing = !reducedMotion.matches;
  activeStep = -1;
  update();
}

function update() {
  const chapter = EXPLAINER.chapters[current];
  const step = Math.min(chapter.steps.length - 1, Math.floor(progress * chapter.steps.length));
  activeStep = step;
  $("#timeline").value = String(Math.round(progress * 1000));
  $("#play").textContent = playing ? "Ⅱ" : "▶";
  $("#play").setAttribute("aria-label", playing ? "Pause animation" : "Play animation");
  $("#step-number").textContent = `${String(step + 1).padStart(2, "0")} / ${String(chapter.steps.length).padStart(2, "0")}`;
  $("#step-text").textContent = chapter.steps[step];
  document.querySelectorAll("[data-step]").forEach((element) => element.classList.toggle("seen", Number(element.dataset.step) <= step));
}

function select(index) {
  current = Math.max(0, Math.min(EXPLAINER.chapters.length - 1, index));
  history.replaceState(null, "", `#${EXPLAINER.chapters[current].id}`);
  render();
  $("#chapter-title").focus({ preventScroll: true });
}

function frame(time) {
  if (previousFrame && playing) {
    const chapter = EXPLAINER.chapters[current];
    progress = Math.min(1, progress + ((time - previousFrame) / (chapter.steps.length * 1900)) * speed);
    if (progress === 1) playing = false;
    update();
  }
  const fraction = (progress * EXPLAINER.chapters[current].steps.length) % 1;
  paths.forEach(({ path, particle, length, beats }) => {
    const active = beats.includes(activeStep) && progress < 1 && !reducedMotion.matches;
    particle.classList.toggle("active", active);
    if (active) {
      const point = path.getPointAtLength(length * fraction);
      particle.setAttribute("cx", point.x);
      particle.setAttribute("cy", point.y);
    }
  });
  previousFrame = time;
  requestAnimationFrame(frame);
}

$("#chapters").addEventListener("click", (event) => {
  const button = event.target.closest("[data-chapter]");
  if (button) select(Number(button.dataset.chapter));
});
$("#previous").addEventListener("click", () => select(current - 1));
$("#next").addEventListener("click", () => select(current + 1));
$("#play").addEventListener("click", () => { if (progress === 1) progress = 0; playing = !playing; update(); });
$("#replay").addEventListener("click", () => { progress = 0; playing = !reducedMotion.matches; update(); });
$("#step").addEventListener("click", () => { playing = false; progress = Math.min(1, (activeStep + 1) / EXPLAINER.chapters[current].steps.length + .001); update(); });
$("#timeline").addEventListener("input", (event) => { playing = false; progress = Number(event.target.value) / 1000; update(); });
$("#speed").addEventListener("click", () => { speed = speed === 1 ? 1.5 : speed === 1.5 ? .5 : 1; $("#speed").textContent = `${speed}×`; });
$("#stage").addEventListener("click", (event) => { const node = event.target.closest("[data-detail]"); if (node) $("#takeaway").textContent = node.dataset.detail; });
$("#stage").addEventListener("keydown", (event) => { if (["Enter", " "].includes(event.key) && event.target.matches("[data-detail]")) { event.preventDefault(); event.target.click(); } });
$("#sources-button").addEventListener("click", () => $("#sources-dialog").showModal());
$("#close-sources").addEventListener("click", () => $("#sources-dialog").close());
$("#all-sources").innerHTML = Object.values(EXPLAINER.sources).map((source) => `<div><a href="${escapeText(source.url)}" target="_blank" rel="noreferrer">${escapeText(source.title)} ↗</a><p>${escapeText(source.note)}</p></div>`).join("");
document.addEventListener("keydown", (event) => {
  if ($("#sources-dialog").open || /INPUT|TEXTAREA|SELECT/.test(event.target.tagName)) return;
  if (event.key === "ArrowRight") select(current + 1);
  if (event.key === "ArrowLeft") select(current - 1);
  if (event.code === "Space") { event.preventDefault(); $("#step").click(); }
  if (event.key.toLowerCase() === "r") $("#replay").click();
});
addEventListener("hashchange", () => { const index = EXPLAINER.chapters.findIndex((chapter) => chapter.id === location.hash.slice(1)); if (index >= 0) { current = index; render(); } });
document.addEventListener("visibilitychange", () => { if (document.hidden) playing = false; });
reducedMotion.addEventListener("change", render);

render();
requestAnimationFrame(frame);
