function structuredCard(body, kind, fields) {
  function add(parent, tag, className, text = "") {
    const node = document.createElement(tag);
    node.className = className;
    node.textContent = text;
    parent.append(node);
    return node;
  }
  body.className = "structured";
  if (kind === "对比") {
    const columns = add(body, "div", "compare");
    for (const i of [0, 2]) {
      const column = add(columns, "section", "");
      add(column, "strong", "", fields[i]);
      add(column, "span", "", fields[i + 1]);
    }
  } else if (kind === "列表") {
    fields.forEach((text, i) => {
      const row = add(body, "div", "item");
      add(row, "b", "", String(i + 1));
      add(row, "span", "", text);
    });
  } else {
    add(body, "div", kind === "引用" ? "quote" : "source", fields[0]);
    if (fields[1]) add(body, "small", "", fields[1]);
  }
}

const panels = [];
window.prepareCards = async entries => {
  for (const [kind, value, line] of entries) {
    const panel = document.createElement("div");
    panel.className = "card";
    panel.dataset.label = kind === "公式" ? "数学小课堂" : kind;
    const body = document.createElement(kind === "代码" ? "pre" : "div");
    panel.append(body);
    document.body.append(panel);
    try {
      if (Array.isArray(value)) {
        structuredCard(body, kind, value);
        if (kind === "对比" || kind === "列表") panel.reveal = textMotion(body, kind);
      } else if (kind === "推导") {
        body.className = "derivation";
        const steps = value.split("=>").map(tex => {
          const row = document.createElement("div");
          body.append(row);
          katex.render(tex, row, {displayMode:true, trust:false, maxSize:10, maxExpand:500});
          return row;
        });
        panel.reveal = (elapsed, duration, starts) => {
          const interval = duration / steps.length;
          const times = starts.length === steps.length ? starts : steps.map((_, i) => i * interval);
          steps.forEach((row, i) => {
            const age = elapsed - times[i];
            const reveal = i ? smooth(age / Math.min(.25, interval * .4)) : 1;
            row.style.opacity = reveal;
            row.style.transform = "translateY(" + 14*(1-reveal) + "px)";
            row.style.color = i < steps.length-1 && elapsed >= times[i+1] ? "#86634b" : "#205f55";
          });
        };
      } else if (kind === "公式") {
        katex.render(value, body, {displayMode:true, trust:false, maxSize:10, maxExpand:500});
        panel.reveal = formulaMotion(body);
      } else if (kind === "柱状图" || kind === "折线图") {
        panel.reveal = chartMotion(body, value);
      } else if (kind === "图片") {
        const image = new Image();
        image.src = value;
        await image.decode();
        body.append(image);
      } else if (kind === "代码") {
        // Only Pygments-escaped HTML reaches this branch.
        body.innerHTML = value;
        panel.reveal = codeMotion(body);
      } else {
        body.textContent = value;
      }
      body.getBoundingClientRect();
      await document.fonts.ready;
      let size = parseFloat(getComputedStyle(body).fontSize);
      while (body.scrollWidth > 760 || panel.offsetHeight > 490) {
        size -= 2;
        if (size < (kind === "代码" ? 26 : 36)) throw Error("内容过长，请拆分卡片");
        body.style.fontSize = size+"px";
      }
    } catch (error) {
      throw Error("第 "+line+" 行："+error.message);
    }
    panels.push(panel);
  }
};

let previous;
const drawActor = window.draw;
window.draw = frame => {
  drawActor(frame);
  const [index, elapsed, left] = frame.slice(7);
  const panel = panels[index];
  if (previous && previous !== panel) previous.style.opacity = 0;
  previous = panel;
  if (!panel) return;
  if (panel.reveal) panel.reveal(elapsed, elapsed + left, frame[10] || []);
  const amount = smooth(Math.min(elapsed/.18,left/.12));
  panel.style.opacity = amount;
  panel.style.transform = "translate(-50%,-50%) translateY("+24*(1-amount)+"px) scale("+(.96+.04*amount)+")";
};
