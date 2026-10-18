// Hover and focus readouts for the build-time SVG charts: a hairline crosshair
// snaps to the nearest x and one tooltip lists every series there.
"use strict";
(function () {
  const tip = document.createElement("div");
  tip.className = "tip";
  tip.setAttribute("role", "status");
  document.body.appendChild(tip);

  function show(rect, evt) {
    const svg = rect.ownerSVGElement;
    const cross = svg.querySelector(".cross");
    const x = rect.dataset.x;
    if (cross) { cross.setAttribute("x1", x); cross.setAttribute("x2", x); cross.setAttribute("visibility", "visible"); }
    tip.textContent = "";
    const head = document.createElement("div");
    head.className = "th";
    head.textContent = rect.dataset.head;
    tip.appendChild(head);
    for (const row of (rect.dataset.rows || "").split(";;")) {
      if (!row) continue;
      const [cls, kind, value, label] = row.split("|");
      const r = document.createElement("div");
      r.className = "tr";
      const k = document.createElement("i");
      k.className = `key ${kind === "dash" ? "dash" : kind === "rect" ? "rect" : kind === "star" ? "star" : "line"} ${cls}`;
      const v = document.createElement("b");
      v.textContent = value;
      const l = document.createElement("span");
      l.textContent = label;
      r.append(k, v, l);
      tip.appendChild(r);
    }
    const box = svg.getBoundingClientRect();
    const vb = svg.viewBox.baseVal;
    const px = box.left + (parseFloat(x) / vb.width) * box.width;
    tip.style.display = "block";
    const tw = tip.offsetWidth, th = tip.offsetHeight;
    let left = px + 14;
    if (left + tw > window.innerWidth - 8) left = px - tw - 14;
    let top = (evt && evt.clientY ? evt.clientY : box.top + box.height / 3) - th / 2;
    top = Math.max(8, Math.min(window.innerHeight - th - 8, top));
    tip.style.left = `${left + window.scrollX}px`;
    tip.style.top = `${top + window.scrollY}px`;
  }
  function hide(rect) {
    const cross = rect.ownerSVGElement.querySelector(".cross");
    if (cross) cross.setAttribute("visibility", "hidden");
    tip.style.display = "none";
  }
  document.querySelectorAll("svg.chart rect.hit").forEach((r) => {
    r.addEventListener("pointermove", (e) => show(r, e));
    r.addEventListener("pointerleave", () => hide(r));
    r.addEventListener("focus", () => show(r));
    r.addEventListener("blur", () => hide(r));
  });
})();
