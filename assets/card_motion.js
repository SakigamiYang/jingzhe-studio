// All transitions depend on media time, including after a backward seek.
function itemMotion(count, update) {
  return (elapsed, duration, starts) => {
    const matched = starts.length === count;
    const spread = Math.min(duration * .48, 1.15);
    const start = i => matched ? starts[i] : spread * i / (count - 1);
    for (let i = 0; i < count; i++) {
      const next = i + 1 < count ? start(i + 1) : duration;
      const age = elapsed - start(i);
      const ramp = Math.max(.001, Math.min(.36, (next - start(i)) * .55));
      update(i, smooth(age / ramp), age >= 0 && elapsed < next, matched);
    }
  };
}

function textMotion(body, kind) {
  const rows = [...body.querySelectorAll(kind === "列表" ? ".item" : ".compare section")];
  return itemMotion(rows.length, (i, progress, active, matched) => {
    const row = rows[i];
    row.style.opacity = i === 0 ? 1 : progress;
    row.style.transform = "translateY(" + (i ? 16*(1-progress) : 0) + "px)";
    row.classList.toggle("current", matched && active);
  });
}

function chartMotion(body, data) {
  // Only Python-generated charts reach this branch; uploads remain isolated images.
  const xml = new TextDecoder().decode(Uint8Array.from(atob(data.split(",")[1]), c => c.charCodeAt(0)));
  const doc = new DOMParser().parseFromString(xml, "image/svg+xml");
  const chart = document.importNode(doc.documentElement, true);
  chart.style.display = "block";
  body.append(chart);
  const numbers = [...chart.querySelectorAll(".number")];
  const bars = [...chart.querySelectorAll(".bar")];
  const dots = [...chart.querySelectorAll("circle")];
  const line = chart.querySelector("polyline");
  const points = dots.map(dot => [dot.cx.baseVal.value, dot.cy.baseVal.value]);
  return itemMotion(numbers.length, (i, progress, active, matched) => {
    const label = numbers[i];
    label.style.opacity = smooth((progress-.5)*2);
    label.setAttribute("fill", matched && active ? "#165e56" : "#422512");
    if (bars.length) {
      const bar = bars[i];
      const base = Number(bar.dataset.base);
      bar.setAttribute("transform", "matrix(1 0 0 "+progress+" 0 "+base*(1-progress)+")");
    } else {
      dots[i].style.opacity = progress;
      dots[i].setAttribute("r", matched && active ? 14 : 11);
      if (i === 0) line.setAttribute("points", points[0].join(","));
      else if (progress > 0) {
        const end = points[i].map((v, j) => points[i-1][j] + (v-points[i-1][j])*progress);
        line.setAttribute("points", [...points.slice(0, i), end].join(" "));
      }
    }
  });
}

function codeMotion(body) {
  const lines = body.textContent.replace(/\n$/, "").split("\n");
  const rows = lines.map((s, i) => s.trim() ? i : -1).filter(i => i >= 0);
  return (elapsed, duration, starts) => {
    const current = starts.findLastIndex(t => t <= elapsed);
    const enabled = rows.length > 1 && rows.length === starts.length && current >= 0;
    body.classList.toggle("highlight", enabled);
    if (enabled) body.style.backgroundPositionY = rows[current] * 1.32 + "em";
  };
}

function formulaMotion(body) {
  const parts = [...body.querySelectorAll(".katex-html > :is(.katex-base, .base)")];
  const equals = parts.findLastIndex(part =>
    [...part.querySelectorAll(":scope > .mrel")].some(node => node.textContent === "="));
  if (equals < 0 || equals === parts.length - 1) return;
  const result = parts.slice(equals + 1);
  return (elapsed, duration, starts) => {
    const start = starts.length === 2 ? starts[1] : Math.min(.6, duration * .3);
    const amount = smooth((elapsed-start) / Math.min(.3, duration*.2));
    for (const part of result) {
      part.style.backgroundSize = 100*amount + "% 85%";
      part.classList.add("result");
    }
  };
}
