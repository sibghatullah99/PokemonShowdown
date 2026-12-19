(() => {
  const stage = document.querySelector(".opening");
  const actor = stage?.querySelector(".mascot");
  if (!actor || actor.dataset.ready) return;
  actor.dataset.ready = "true";
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const clamp = (n, a, b) => Math.max(a, Math.min(b, n));
  const saved = window.showdownHero ||= {start: performance.now()};
  let x = 0, y = 0, vx = 0, vy = 0, drag, cursor, frame, last = 0;
  let width, height, radius, floor;
  function measure() {
    width = stage.clientWidth;
    height = stage.clientHeight;
    radius = actor.offsetWidth / 2;
    floor = stage.querySelector(".enter-arena").offsetTop - 35 - radius;
  }
  function pin(px, py) {
    x = clamp(px, radius, width - radius);
    y = clamp(py, radius, floor);
    vx = vy = 0;
    saved.pin = [x / width, y / height];
  }
  function home() { saved.pin = cursor = null; }
  function tick(now) {
    if (!stage.isConnected) { observer.disconnect(); resize.disconnect(); return; }
    const dt = Math.max(0, Math.min(.032, (now - last) / 1000));
    last = now;
    const age = (now - saved.start) / 1000;
    const t = motion.matches ? 0 : Math.max(0, age - 1.4);
    let tx = saved.pin ? saved.pin[0]*width : width/2 + Math.min(420, (width-2*radius)*.39)*Math.sin(t*.42);
    let ty = saved.pin ? saved.pin[1]*height : height*.46;
    ty += Math.sin(t*1.7) * (saved.pin ? 4 : radius*.065);
    if (!drag && !motion.matches && cursor && now - cursor.time < 600) {
      const dx = x - cursor.x, dy = y - cursor.y;
      const d = Math.hypot(dx,dy) || 1;
      const pressure = Math.max(0, radius*1.22 - d) * .46;
      tx += pressure*dx/d;
      ty += pressure*dy/d;
    }
    tx = clamp(tx, radius, width-radius);
    ty = clamp(ty, radius, floor);
    if (!drag) {
      if (motion.matches || !x || dt === 0) { x=tx; y=ty; vx=vy=0; }
      vx += ((tx-x)*72 - vx*13)*dt;
      vy += ((ty-y)*72 - vy*13)*dt;
      x += vx*dt; y += vy*dt;
    }
    const p = motion.matches || saved.pin ? 1 : clamp(age/1.55, 0, 1);
    const entry = (1-p)**3;
    const angle = motion.matches ? 0 : Math.sin(t*1.6)*3 + clamp(vx*.022,-8,8) - 24*entry;
    actor.style.transform = "translate3d(" + (x-(width/2+radius)*entry) + "px," +
      (y + 52*entry - 45*Math.sin(p*Math.PI)) + "px,0) rotate(" + angle + "deg)";
    if (!motion.matches) frame=requestAnimationFrame(tick);
  }
  const draw = () => { cancelAnimationFrame(frame); tick(performance.now()); };
  const resize = new ResizeObserver(() => { measure(); x=0; draw(); });
  resize.observe(stage);
  const observer = new IntersectionObserver(([e]) => {
    cancelAnimationFrame(frame);
    if (e.isIntersecting) draw();
  });
  observer.observe(stage);
  actor.addEventListener("pointerdown", e => {
    if (e.button || drag) return;
    const b=actor.getBoundingClientRect();
    drag = {id:e.pointerId, dx:e.clientX-b.left-b.width/2, dy:e.clientY-b.top-b.height/2};
    actor.setPointerCapture(e.pointerId);
    actor.classList.add("held");
    cursor=null;
  });
  stage.addEventListener("pointermove", e => {
    const b=stage.getBoundingClientRect();
    const px=e.clientX-b.left, py=e.clientY-b.top;
    if (drag?.id === e.pointerId) { pin(px-drag.dx,py-drag.dy); draw(); }
    else if (!drag && e.pointerType==="mouse") cursor={x:px,y:py,time:performance.now()};
  });
  actor.addEventListener("lostpointercapture", () => { drag=null; actor.classList.remove("held"); });
  actor.addEventListener("dblclick", () => { home(); draw(); });
  actor.addEventListener("keydown", e => {
    const dir={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowDown:[0,1],ArrowUp:[0,-1]}[e.key];
    if (dir) pin(x+dir[0]*24,y+dir[1]*24);
    else if (["Home","Enter"," "].includes(e.key)) home();
    else return;
    e.preventDefault(); draw();
  });
  motion.onchange = draw;
  measure(); draw();
})();
