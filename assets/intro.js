const el = id => document.getElementById(id);
const set = (id, value) => el(id).setAttribute("transform", value);
const smooth = x => {
  x = Math.min(1, Math.max(0, x));
  return x*x*(3-2*x);
};
const pulse = x => Math.exp(-x*x);
const {sin, cos} = Math;
const svg = document.querySelector("svg");
svg.insertAdjacentHTML("beforeend", `
  <text id="subtitle" x="470" y="1504" font-family="PingFang SC" font-size="55" font-weight="700" stroke="#fff1d8" stroke-width="10" paint-order="stroke" fill="#361907" text-anchor="middle"/>
`);
for (const side of ["left","right"]) {
  const x = side === "left" ? 391 : 554;
  el("paws").insertAdjacentHTML("afterbegin", `<path id="arm-${side}" stroke="#301300" stroke-width="9" fill="#ffa536"/>`);
  el("eye-"+side).insertAdjacentHTML("afterend", `<path id="lid-${side}" d="M${x-39} 1025 q39 11 78 0" fill="none" stroke="#301300" stroke-width="10"/>`);
}
el("mouth").insertAdjacentHTML("afterend", '<path id="tongue" fill="#ff9380" stroke="none"/>');

// Resting mouth curvature, eyebrow angle, gaze offset, eye closure.
const moods = {
  默认:[24,0,0,0], 微笑:[40,0,0,0], 开心:[52,0,0,1],
  认真:[8,-14,0,0], 疑惑:[12,5,0,0], 惊讶:[0,14,0,0],
  思考:[5,8,-17,0], 无语:[0,9,0,1], 无奈:[-9,20,7,.45],
  生气:[-18,-26,0,0], 得意:[36,-8,-6,.3], 坏笑:[31,-15,0,.4]
};

window.draw = ([t, mood, action, u, remaining, level, subtitle]) => {
  const [curve, angle, gaze, closure] = moods[mood];
  const weight = smooth(u*6)*smooth(remaining*6);
  const move = name => action === name ? weight*smooth((1.65-u)*3) : 0;
  const tilt = move("歪头");
  // Timeline-driven motion keeps every frame reproducible when seeking.
  const quiet = !action && (mood === "默认" || mood === "微笑" || mood === "认真");
  const beat = pulse((u-.35)*6) * weight * (subtitle && !action ? .5+.42*sin(2.4*(t-u)) : 0);
  const glance = quiet ? weight * pulse((t%9.8-3.1)*3.6) : 0;
  const listen = quiet ? weight * pulse((t%11.2-5.8)*2.5) : 0;
  const rise = 5*sin(t*2.7);
  const nod = rise + 12*beat + level*5 + 18*move("点头")*sin(8*u);
  const shake = move("摇头")*sin(10*u);
  set("body", "translate(0 "+(rise-6)+")");
  set("head", `translate(${shake*14} ${nod}) rotate(${1.4*sin(3*t)-2.5*listen+8*tilt+shake*4} 472 1160)`);
  set("clip", `rotate(${3*sin(6*t)+4*level-6*beat-8*shake} 472 838)`);
  const cycle = t % 13.7;
  const blink = Math.max(...[1.64, 5.86, 6.14, 9.92, 12.28].map(at => pulse((cycle-at)*17)));
  for (const [side,sign,x] of [["left",-1,391],["right",1,554]]) {
    const shut = Math.max(blink,closure*weight);
    const look = gaze*weight-19*move("看向上方")-11*move("指向上方");
    set("pupil-"+side, `translate(${10*sign+6*glance} ${look-4*glance})`);
    set("eye-"+side, `translate(0 1024) scale(1 ${1-.99*shut}) translate(0 -1024)`);
    el("lid-"+side).style.opacity = shut;
    el("lid-"+side).setAttribute("d",`M${x-39} 1025 q39 ${mood==="开心"?-28:11} 78 0`);
    const eyebrow = mood==="疑惑" ? -sign*23 : mood==="惊讶" ? -26 : 0;
    set("brow-"+side, `translate(0 ${eyebrow*weight-beat*7-5*listen}) rotate(${sign*angle*weight} ${x} 910)`);
    set("ear-"+side, `rotate(${sign*((!action ? 7*pulse((t%6.8-1.1-.12*sign)*8) : 0)+2*sin(t*4)+13*move("抖耳朵")*sin(u*18))} ${x+sign*60} 958)`);
    const wave = sign===1 ? move("挥手") : 0;
    const point = sign===1 ? move("指向上方") : 0;
    const shrug = move("摊手");
    const base = sign < 0 ? 337 : 604;
    const end = base+sign*(shrug*67+wave*87+point*108);
    const lift = shrug*76+wave*136+point*171;
    el("arm-"+side).setAttribute("d",`M${base-43} 1340 Q${end-47} 1330 ${end-38} ${1340-lift} h76 Q${end+62} 1370 ${base+38} 1360 Z`);
    el("arm-"+side).style.opacity = smooth(lift/45);
    set("paw-"+side, `translate(${end-base} ${-lift}) rotate(${sign*(shrug*112+point*175+wave*(128+22*sin(13*u)))} ${base} 1340)`);
  }
  const arc = (24+(curve-24)*weight)*(1-level);
  const depth = 102*level;
  const y = 1125;
  set("mouth",`rotate(${mood==="坏笑"?-10*weight:0} 473 1125)`);
  set("tongue",el("mouth").getAttribute("transform"));
  el("mouth").setAttribute("fill","#61291e");
  el("mouth").setAttribute("d",`M433 ${y} q40 ${arc} 80 0 q-40 ${arc+depth} -80 0Z`);
  el("tongue").setAttribute("d",level>.45 ? `M455 ${y+(arc+depth)*.36} q18 -10 36 0 q-18 ${depth*.17} -36 0` : "");
  el("subtitle").textContent = subtitle;
};
