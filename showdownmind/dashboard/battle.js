(() => {
  // The Python app owns every turn. The transport only requests another one
  // once both attacks finish, and only while the arena is on screen.
  const state=window.duelPlayer ||= {speed:1, auto:false, audio:false, beat:0};
  state.listeners?.abort();
  state.listeners=new AbortController();
  const signal=state.listeners.signal;
  const $=selector=>document.querySelector(selector);
  const reduced=matchMedia("(prefers-reduced-motion: reduce)");

  function sound(event) {
    if(!state.audio || document.hidden)return;
    const ctx=state.context;
    function tone(start,end,duration,volume,type="sine",delay=0) {
      const osc=ctx.createOscillator(),gain=ctx.createGain(),now=ctx.currentTime+delay;
      osc.type=type;osc.frequency.setValueAtTime(start,now);
      osc.frequency.exponentialRampToValueAtTime(end,now+duration);
      gain.gain.setValueAtTime(.0001,now);
      gain.gain.linearRampToValueAtTime(volume,now+.012);
      gain.gain.exponentialRampToValueAtTime(.0001,now+duration);
      osc.connect(gain).connect(ctx.destination);osc.start(now);osc.stop(now+duration);
    }
    function hiss(hz,len,vol) {
      const source=ctx.createBufferSource(),filter=ctx.createBiquadFilter(),g=ctx.createGain();
      if(!state.noise) {
        state.noise=ctx.createBuffer(1,ctx.sampleRate,ctx.sampleRate);
        const samples=state.noise.getChannelData(0);
        for(let i=0;i < samples.length;i++)samples[i]=Math.random()*2-1;
      }
      source.buffer=state.noise;
      filter.type="lowpass";filter.frequency.setValueAtTime(hz,ctx.currentTime);
      filter.frequency.exponentialRampToValueAtTime(70,ctx.currentTime+len);
      g.gain.setValueAtTime(vol,ctx.currentTime);
      g.gain.exponentialRampToValueAtTime(.0001,ctx.currentTime+len);
      source.connect(filter).connect(g).connect(ctx.destination);
      source.start();source.stop(ctx.currentTime+len);
    }
    switch(event){
      case "heavy": tone(63,247,.62,.08,"triangle");tone(110,880,.49,.04);break;
      case "precise": tone(225,1150,.44,.035);break;
      case "quick": tone(490,110,.14,.03);break;
      case "launch":hiss(3100,.31,.19);break;
      case "miss":hiss(1300,.48,.12);break;
      case "smash":hiss(7400,.55,.35);tone(120,27,.64,.17);tone(242,44,.23,.08,"triangle",.08);break;
      case "land":hiss(2200,.23,.23);tone(164,39,.3,.125);break;
      case "victory":[392,494,587,784].forEach((v,i)=>tone(v,v,.58,.07,"triangle",i*.11));break;
      case "pulse":{
        const notes=[110,220,330,440,165,330,494,330,131,262,392,524,147,294,440,330];
        const n=notes[state.beat++%notes.length];
        tone(n,n,.4,.021,"triangle");break;
      }
    }
  }

  function sync() {
    const play=$(".start-fight"),speed=$(".stage-tools .speed");
    const replay=$(".stage-tools .replay"),audio=$(".stage-tools .sound");
    const set=(node,value)=>{ if(node && node.textContent!==value)node.textContent=value; };
    set(play,state.auto?"Pause":"Start fight");
    play?.setAttribute("aria-pressed",state.auto);
    set(speed,state.speed+"×");
    set(audio,state.audio?"Sound on":"Sound off");
    audio?.setAttribute("aria-pressed",state.audio);
    if(replay)replay.disabled=state.busy||state.pending||reduced.matches;
    const stage=$(".stadium");
    stage?.classList.toggle("resolving",!!state.pending);
    stage?.classList.toggle("auto",state.auto);
  }

  function visible(stage) {
    const box=stage.getBoundingClientRect();
    return !document.hidden && box.width>0 && box.bottom>0 && box.top < innerHeight;
  }

  function advance() {
    const stage=$(".stadium"),btn=$(".st-key-advance_battle button");
    if(!state.auto||state.pending||state.busy||!stage||!visible(stage)||!btn||btn.disabled)return;
    state.automatic=true;
    try {btn.click();} finally {state.automatic=false;}
  }

  document.addEventListener("click",e=>{
    const button=e.target.closest("button");
    if(!button)return;
    if(button.closest(".st-key-modes,.st-key-arena_heading,.st-key-reset_battle") ||
       button.matches('[role="tab"]')) {
      state.auto=false;sync();return;
    }
    if(!button.closest(".st-key-moves"))return;
    if(button.matches(".start-fight")){
      state.auto=!state.auto;
      if(state.auto){
        state.next=0;
        const stage=$(".stadium");
        if(stage && !visible(stage))stage.scrollIntoView({block:"center",behavior:reduced.matches?"instant":"smooth"});
      }
    }else if(button.matches(".speed")) {
      state.speed=state.speed===1?1.5:state.speed===1.5?2:1;
    }else if(button.matches(".sound")){
      state.context ||= new AudioContext();
      state.audio=!state.audio;
      if(state.audio){state.context.resume();sound("pulse");}
      else state.context.suspend();
    }else if(button.matches(".replay")){
      state.auto=false;
      state.replay?.();
    }else {
      if(state.busy||state.pending){
        e.preventDefault();e.stopPropagation();return;
      }
      if(!state.automatic)state.auto=false;
      state.pending=true;
      state.sent=performance.now();
    }
    sync();
  },{capture:true,signal});

  async function mount(stage) {
    state.stage=stage;
    const data=JSON.parse(stage.dataset.frame);
    if(state.match!==data.match||data.error||data.ended)state.auto=false;
    state.match=data.match;
    state.pending=false;
    state.busy=true;
    state.replay=null;
    sync();
    const imgs=Array.from(stage.querySelectorAll(".sprite"));
    try {
      await Promise.all(imgs.map(img=>img.decode()));
    }catch {
      if(stage.isConnected){state.busy=false;state.auto=false;sync();}
      return;
    }
    if(!stage.isConnected||state.stage!==stage)return;
    const scene=window.createFight(stage,data,imgs.map(window.createDuelRig),sound);
    stage.classList.add("loaded");
    let time=0, last=performance.now(), clock=last/1000, playing=false;
    let width=stage.clientWidth,height=stage.clientHeight;
    function finish() {
      playing=false;state.busy=false;
      stage.classList.remove("playing");
      scene.winner.hidden=false;
      state.next=performance.now()+(reduced.matches?1200:440)/state.speed;
      scene.draw(0,clock,false);sync();
    }
    function play() {
      last=performance.now();time=0;
      state.busy=playing=true;
      scene.start();scene.draw(0,clock,true);sync();
    }
    state.replay=play;
    if(!reduced.matches && state.frame!==data.key && !data.error)play();
    else finish();
    state.frame=data.key;
    function tick(now){
      if(!stage.isConnected||state.stage!==stage)return;
      if(!visible(stage)){
        last=performance.now();
        setTimeout(()=>requestAnimationFrame(tick),240);
        return;
      }
      const dt=Math.max(0,Math.min(.10,(now-last)/1000));
      if(playing||dt>=.033){
        clock+=dt;
        last=now;
        if(playing) {
          time+=dt*state.speed;
          if(reduced.matches||time>=scene.length)finish();
          else scene.draw(time,clock,true);
        } else if(!reduced.matches || width!==stage.clientWidth || height!==stage.clientHeight) {
          width=stage.clientWidth;height=stage.clientHeight;
          scene.draw(0,clock,false);
        }
      }
      if(state.pending && now-state.sent>125000){
        state.pending=state.auto=false;sync();
      }
      if(!playing && !data.ended && state.auto && now>=state.next)advance();
      if(state.audio && now>=(state.musicAt||0)){ sound("pulse");state.musicAt=now+270; }
      requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  }

  const observe=()=>{
    const stage=$(".stadium");
    if(!stage)return;
    if(stage!==state.stage)mount(stage);
    const tools=$(".stage-tools");
    if(state.tools!==tools||state.playButton!==$(".start-fight")){
      state.tools=tools;state.playButton=$(".start-fight");sync();
    }
  };
  state.observer?.disconnect();
  state.observer=new MutationObserver(observe);
  state.observer.observe(document.body,{childList:true,subtree:true});
  observe();
})();
