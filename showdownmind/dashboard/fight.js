// Hand-timed animation tracks. Both sides use the server's resolved moves and rolls.
// Units are CSS pixels and seconds, independent of the display refresh rate.
window.createFight = (stage, data, fighters, sound) => {
  const canvas=document.createElement("canvas");
  canvas.className="combat";
  canvas.setAttribute("aria-hidden","true");
  stage.append(canvas);
  const c=canvas.getContext("2d");
  const vista=stage.querySelector(".landscape");
  const title=stage.querySelector(".attack-title");
  const winner=stage.querySelector(".winner");
  const tau=2*Math.PI;
  const {sin,cos,abs,min,max}=Math;
  const clamp=x=>min(1,max(0,x));
  const ease=x=>{ x=clamp(x);return x*x*(3-2*x); };
  const out=x=>1-(1-clamp(x))**3;
  const mix=(a,b,t)=>a+(b-a)*t;
  // Deterministic particles also reproduce when Replay is pressed.
  const noise=n=>{ const z=sin(145.13*n+1.89)*43572.731;return z-Math.floor(z); };
  let w,h,floor,unit,dpr,small;
  const bars=[1,2].map(n=>{
    const hud=stage.querySelector(".side.p"+n);
    const bar=hud.querySelector(".health div");
    const numbers=hud.querySelector(".numbers");
    let prev;
    return hp=>{
      if(prev===hp)return;
      prev=hp;
      const pct=100*hp/data.max;
      bar.style.width=pct+"%";
      numbers.querySelector("span").firstChild.textContent=hp+" ";
      numbers.lastChild.textContent=Math.round(pct)+"%";
    };
  });

  function resize(){
    w=stage.clientWidth;h=stage.clientHeight;
    dpr=min(2,window.devicePixelRatio||1);
    canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);
    floor=h*.87; small=w < 630;
    unit=min(w*.40,h*.57);
    c.setTransform(dpr,0,0,dpr,0,0);
    c.imageSmoothingQuality="high";
  }
  resize();

  function glow(x,y,r,color,alpha=1,ratio=1) {
    if(!(r>0 && alpha>0))return;
    c.save();
    c.translate(x,y);c.scale(1,ratio);c.globalAlpha*=clamp(alpha);
    const g=c.createRadialGradient(0,0,0,0,0,r);
    g.addColorStop(0,color);g.addColorStop(.32,color+"92");g.addColorStop(1,color+"00");
    c.fillStyle=g;c.fillRect(-r,-r,2*r,2*r);c.restore();
  }

  function streak(x,y,dx,dy,width,color,alpha=1) {
    const scale=width/(Math.hypot(dx,dy)||1);
    c.save();c.globalAlpha*=clamp(alpha);c.fillStyle=color;
    c.beginPath();c.moveTo(x,y);c.lineTo(x+.23*dx-dy*scale,y+.23*dy+dx*scale);
    c.lineTo(x+dx,y+dy);c.lineTo(x+.23*dx+dy*scale,y+.23*dy-dx*scale);
    c.closePath();c.fill();c.restore();
  }
  function ring(x,y,r,ratio,color,a,line=2,tilt=0) {
    if(!(r>0 && a>0))return;
    c.save();c.globalAlpha*=clamp(a);
    c.strokeStyle=color;c.lineWidth=line;
    c.beginPath();c.ellipse(x,y,r,r*ratio,tilt,0,tau);c.stroke();c.restore();
  }
  function bolt(x,y,dx,dy,rig,time,strength=1){
    const segments=13;
    const flicker=Math.floor(time*20)+dx*.12;
    const length=Math.hypot(dx,dy);
    c.save();c.beginPath();c.moveTo(x,y);
    for(let i=1;i<=segments;i++){
      const p=i/segments;
      const amp=min(45,length*.24)*sin(p*Math.PI);
      const xx=x+dx*p+amp*(noise(i+flicker)-.5);
      const yy=y+dy*p+amp*(noise(i*3+flicker)-.5);
      c.lineTo(xx,yy);
      if(i===5||i===9) {
        const sign=i===5?1:-1;
        c.lineTo(xx+dx*.09,yy+dy*.1+amp*sign*.5);
        c.lineTo(xx+dx*.22,yy+dy*.23+amp*sign*.4);
        c.moveTo(xx,yy);
      }
    }
    for(const [size,alpha,color] of [[10,.23,rig.color],[4,.92,rig.color],[1.6,1,"#ffffff"]]){
      c.globalAlpha=alpha*strength;c.strokeStyle=color;c.lineWidth=size*min(1,unit/205);c.stroke();
    }
    c.restore();
  }
  function dust(x,y,r,t,dir) {
    if(t<=0||t>=1)return;
    for(let j=0;j < 22;j++) {
      const a=noise(j)*2.7+.24;
      const l=r*out(t)*(.35+noise(j*12)*.76);
      const dx=dir*l*cos(a),dy=-l*sin(a)*.34*(1-t);
      const opacity=(1-t)**2;
      if(j%3)glow(x+dx,y+dy,r*.22,"#ebbc85",opacity*.62,.46);
      else streak(x+dx,y+dy,dx*.08,dy*.3,3,"#281f28",opacity);
    }
  }
  function aura(x,y,r,f,time,power) {
    glow(x,y,r,f.color,.15+power*.4);
    glow(x,floor,r*.72,f.color,.48+power*.48,.14);
    const count=Math.round(9+power*20);
    for(let j=0;j < count;j++) {
      const age=(noise(j+4)+time*(.32+noise(j)*.4))%1;
      const dx=r*(noise(j*29)-.5);
      const py=floor-age*r*(.68+.62*power);
      const sway=sin(8*age+j)*.06*r;
      streak(x+dx+sway,py,sway*.24,-r*(.03+power*.16),1.25+power,f.light,sin(age*Math.PI)*(.55+power));
    }
    if(power>.05) {
      ring(x,floor,r*(.45+power*.29),.16,f.light,power*.8);
      if(f.name==="Pikachu"||f.name==="Lucario"){
        for(let i=0;i < 3;i++) {
          const a=time*5+tau*i/3;
          bolt(x+.2*r*cos(a),y+.2*r*sin(a),r*.45*cos(a+.6),r*.46*sin(a+.6),f,time,power*.87);
        }
      }
    }
  }
  function speedLines(x,y,amount,clock,color){
    if(amount<=0)return;
    const step=Math.floor(clock*22);
    for(let i=0;i < 80;i++){
      const a=(i+noise(i+step))*tau/80;
      const r=.20+noise(i*6+step)*.32;
      const dx=cos(a)*w,dy=sin(a)*h;
      streak(x+dx*r,y+dy*r,dx*.49,dy*.49,(i%6===0?4:1)*amount,
        i%3?color:"#ffffff",amount*(i%3 ? .65:.38));
    }
  }
  function slash(x,y,r,tilt,f,k) {
    c.save();c.translate(x,y);c.rotate(tilt);
    c.globalAlpha*=clamp(1-k);
    for(let i=-1;i<=1;i++){
      c.save();c.translate(i*r*.19,0);
      for(const [width,color] of [[.24,f.color],[.10,"#ffffff"]]){
        c.fillStyle=color;
        c.beginPath();c.moveTo(0,-r);
        c.quadraticCurveTo(r*(.58+width),-r*.28,0,r);
        c.quadraticCurveTo(r*.55,-r*.28,0,-r);
        c.fill();
      }
      c.restore();
    }
    c.restore();
  }
  function orb(x,y,r,f,clock,dir){
    glow(x,y,r*2.8,f.color,.94);
    glow(x,y,r,f.light,.95);
    if(f.name==="Gengar") {
      c.fillStyle="#150525";c.beginPath();c.arc(x,y,r*.72,0,tau);c.fill();
    }
    for(let j=0;j < 4;j++)ring(x,y,r*(.94+j*.06),.35+.11*j,j%2?f.color:f.light,.95,2,dir*clock*9+j);
    if(f.name!=="Gengar")glow(x,y,r*.67,"#ffffff");
  }
  function projectile(x,y,tx,ty,f,t,age,dir){
    const dx=tx-x,dy=ty-y;
    const px=x+dx*t,py=y+dy*t;
    const r=unit*.12;
    c.save();
    if(f.name==="Pikachu"){
      for(let i=0;i < 3;i++)bolt(x,y,px-x,py-y,f,age+i*.33,.86);
      streak(x,y,dx*t,dy*t,r*.13,"#fffce5");
    } else if(f.name==="Charizard"){
      // Widen the jet as it moves away from the mouth.
      for(let i=0;i < 26;i++) {
        const q=i/25,u=t*q;
        const xx=x+dx*u,yy=y+dy*u+sin(q*19+age*23)*r*q*.5;
        glow(xx,yy,r*(.62+q*1.67),f.color,.9);
        const flame=r*(.34+q*1.25);
        streak(xx,yy,-dir*r*(.2+noise(i)*2),-r*q*noise(i)*2,flame*.55,
          i%3?"#ff9834":f.light,.94);
        glow(xx,yy,flame*.68,"#fff9cf",.92);
      }
      glow(px,py,r*1.5,f.light,.92);
      c.restore();return;
    } else if(f.name==="Gengar"){
      for(let k=0;k < 13;k++){
        const u=t*k/13,radius=r*(.2+.8*k/13);
        const xx=x+u*dx,yy=y+u*dy+sin(k+age*7)*r*.35;
        glow(xx,yy,radius*2.4,"#6434a8");
        glow(xx,yy,radius,"#1b1028");
      }
    } else if(f.name==="Garchomp"){
      slash(px,py,r*2.8,dir*.68,f,.03);
      c.restore();return;
    } else {
      for(let i=0;i < 8;i++) {
        const v=r*(noise(i)-.5);
        streak(px,py+v,-dx*t,-dy*t+v,3,i%3?f.color:f.light,.62);
      }
      for(let i=0;i < 4;i++)ring(x+dx*i*.23,y+dy*i*.23,r*1.55,.26,f.light,clamp((t-i*.23)*4)*.77,2,Math.PI*.5);
    }
    orb(px,py,r,f,age,dir);
    c.restore();
  }

  function impact(x,y,f,time,heavy,dir){
    const u=clamp(time/.54),r=unit*(heavy ? .70:.46);
    const p=out(time/.36);
    if(time < .13){
      glow(x,y,r*.94,"#ffffff",.69*(1-u));
      for(let j=0;j < 14;j++){
        const a=j*tau/14;
        const l=r*(.36+.8*noise(j));
        streak(x,y,l*cos(a),l*sin(a),r*.10,j%2?f.light:"#ffffff",1-time/.15);
      }
    }
    if(f.name==="Garchomp")slash(x,y,r*1.06,.77*dir,f,clamp(time/.33));
    if(f.name==="Lucario"){
      for(let k=0;k < 4;k++)ring(x,y,r*p*(1.2-.16*k),.28,f.light,1-u,3,dir*(k*.67+u));
    }
    if(f.name==="Gengar"){
      for(let k=0;k < 10;k++){
        const a=k*tau/10+2*u;
        const xx=x+cos(a)*r*p*.85,yy=y+sin(a)*r*p*.85;
        glow(xx,yy,r*.38,f.color,1-u);
        glow(xx,yy,r*.25,"#1e092c",1-u);
      }
    }
    if(f.name==="Charizard"){
      for(let k=0;k < 17;k++){
        const xx=x+r*(noise(k)-.5)*p,yy=y-r*p*(.15+noise(k+51)*.9);
        glow(xx,yy,r*.33,f.color,1-u);
        streak(xx,yy,-dir*r*.13,-r*.4,r*.07,f.light,1-u);
      }
    }
    if(f.name==="Pikachu" && heavy && time < .29) {
      bolt(x,y,dir*.12*r,-h,f,time,1-u);
      bolt(x,y,-dir*.34*r,-h,f,time+.14,1-u);
    }
    for(let j=0;j < 42;j++) {
      const a=noise(j*4)*tau;
      const l=(.25+noise(j+12))*r;
      const vx=cos(a)*l+dir*r*.23,vy=sin(a)*l*.79;
      const px=x+vx*p,py=y+vy*p+u*u*r*.48;
      streak(px,py,vx*(1-p*.8)*.72,vy*(1-p*.8)*.72+u*r*.09,
        (j%5?1.6:4)*(1-u),j%3?f.light:f.color,(1-u)*1.4);
    }
    ring(x,y,r*p,.96,f.color,1-p,8);
    ring(x,y,r*p*.91,.98,"#ffffff",1-p,2);
    ring(x,y,r*p*1.26,.18,f.light,1-p,3,-dir*.8);
  }

  // Cropped close-up between diagonal panels on a power move.
  function cutIn(f,side,p) {
    const dir=side?-1:1;
    const strength=min(out(p*5),out((1-p)*5));
    const width=w*strength;
    const top=h*(small ? .48:.42),height=h*.34;
    c.save();
    c.translate(side?w:0,top);c.scale(dir,1);
    c.beginPath();c.moveTo(0,0);c.lineTo(width,-h*.13);
    c.lineTo(width,height-h*.13);c.lineTo(0,height);c.closePath();c.clip();
    const grad=c.createLinearGradient(0,0,w,0);
    grad.addColorStop(0,f.color);grad.addColorStop(.48,"#141223");grad.addColorStop(1,"#080914");
    c.fillStyle=grad;c.fillRect(0,-h*.13,w,height+h*.13);
    for(let j=0;j < 74;j++){
      const xx=w*((p*1.45+noise(j))%1);
      streak(xx,noise(3*j)*height-xx*h*.13/w,-w*.54,h*.074,1+3*noise(j+3),f.light,.4);
    }
    const z=min(h*1.53,w*.90)*(1+.13*p);
    const cx=w*(.19+.16*p),cy=height*.5-cx*h*.13/w;
    c.save();c.translate(cx,cy);c.scale(-1,1);
    c.drawImage(f.img,-f.eye[0]*z/475,-f.eye[1]*z/475,z,z);c.restore();
    glow(cx,cy,z*.09,f.color,.65);
    streak(cx-z*.19,cy,z*.40,0,1.1,"#ffffff",.68);
    c.beginPath();c.moveTo(0,0);c.lineTo(width,-h*.13);
    c.moveTo(0,height);c.lineTo(width,height-h*.13);
    c.strokeStyle=f.light;c.lineWidth=4;c.stroke();c.restore();
  }
  function character(f,pose,side,clock,opacity=1) {
    const size=unit*f.size;
    c.save();
    c.globalAlpha*=opacity;
    c.translate(pose.x,pose.y);
    c.scale(side?1:-1,1);
    c.rotate(-.33*pose.strike-.11*pose.guard+.42*pose.hit+pose.spin);
    const scale=size/475;
    c.scale(scale,scale*(1-.105*pose.guard+.012*sin(clock*3.7)));
    c.translate(-237,-f.base);
    f.draw(c,pose,clock);
    c.restore();
  }
  function damageNumber(x,y,value,t,dir,f) {
    const p=clamp(t/.72);
    const size=min(w*.067,h*.102);
    c.save();
    c.translate(x-dir*unit*.12,y-unit*(.26+.26*out(p)));
    c.rotate(-.12*dir);
    c.globalAlpha=clamp((1-p)*3);
    const s=1+.35*sin(Math.PI*clamp(t/.17));c.scale(s,s);
    c.font="italic 900 "+size+"px Orbitron, sans-serif";
    c.textAlign="center";c.lineJoin="round";c.lineWidth=5;c.strokeStyle="#0e0d19";
    const text=value?"−"+value:"MISS";
    c.strokeText(text,0,0);c.fillStyle=value?f.light:"#ffffff";c.fillText(text,0,0);
    c.restore();
  }
  const home=i=>w*(i ? .756:.244);
  function neutral(i,clock) {
    const floating=["Charizard","Gengar"].includes(fighters[i].name);
    return {x:home(i),y:floor-(floating?unit*(.06+.028*sin(clock*3+i)):0),
            guard:0,strike:0,hit:0,spin:0};
  }
  // Wind-up, contact and recovery times. The opponent can retaliate even on
  // the knockout turn because combat is simultaneous in the simulator.
  let tracks=[],length=0,ending=0;
  const cues=new Set();
  function start() {
    stage.classList.add("playing");winner.hidden=true;
    cues.clear();
    let cursor=0;
    tracks=data.moves.map((move,i)=>{
      const heavy=move==="heavy";
      const featured=data.moves[0]===data.moves[1]?Math.floor(data.turn/3)%2:data.moves.indexOf("heavy");
      const panel=heavy && (data.turn%3===1 || data.ended) && i===featured;
      const lead=panel ? .56:0;
      const release=lead+(heavy ? .51:move==="precise" ? .41:.20);
      const contact=release+(heavy ? .24:move==="precise" ? .30:.17);
      const track={i,move,heavy,panel,lead,release,contact,from:cursor,to:cursor+contact+.72};
      cursor+=contact+.69;
      return track;
    });
    ending=cursor;
    length=tracks.length?ending+(data.ended?1.04:.06):.87;
  }
  function cue(key,fn) {
    if(!cues.has(key)) { cues.add(key);fn(); }
  }
  function label(text,color){
    if(title.textContent!==text) {
      title.textContent=text;
      title.style.setProperty("--attack",color);
    }
  }
  function draw(t,clock,playing) {
    if(stage.clientWidth!==w||stage.clientHeight!==h)resize();
    if(!w || !h)return;
    c.clearRect(0,0,w,h);
    const pose=[neutral(0,clock),neutral(1,clock+1.35)];
    const track=playing?tracks.find(s=>s.from<=t && t < s.to):null;
    let zoom=1, shakeX=0, shakeY=0, target=w*.5, rush=0, power=0, dim=0;
    const fall=playing?ease((t-ending)/.66):1;
    const entrance=playing && !tracks.length;
    let age,dt,i,j,f,dir,hit,travel,ranged,x,y,tx,ty,heavy;
    let caption="";
    if(entrance){
      pose.forEach((p,n)=>{
        const k=clamp((t-n*.08)/.62);
        p.x+=w*(n?1:-1)*.52*(1-out(k));
        p.y-=unit*.20*(1-k*k);
        p.guard=sin(Math.PI*clamp((t-.56-n*.08)/.22));
      });
      if(t>.58)cue("intro",()=>sound("land"));
    }
    if(track) {
      ({i,heavy}=track);
      j=1-i;f=fighters[i];dir=i?-1:1;
      hit=data.damage[i];ranged=track.move==="precise";
      age=t-track.from;
      dt=age-track.contact;
      const a=pose[i],b=pose[j];
      const wind=ease(age/track.release);
      travel=clamp((age-track.release)/(track.contact-track.release));
      const flight=ranged?travel:travel*travel*(2-travel);
      const recovery=ease((dt-.10)/.51);
      const attack=flight*(1-recovery);
      power=wind*(1-ease((dt+.04)/.29));
      a.guard=wind*(1-travel);
      a.strike=ease((age-track.release+.07)/.19)*(1-recovery);
      const gap=unit*(f.size*.28+fighters[j].size*.245);
      const offset=dir*(home(j)-home(i))-gap;
      const drive=offset*(ranged ? .085:1);
      const recoil=-unit*(heavy ? .14:.085);
      a.x+=dir*(drive*attack+recoil*a.guard);
      const dive=f.name==="Charizard"||f.name==="Pikachu";
      const height=unit*(heavy ? (dive ? .40:.19):.08);
      const airborne=sin(Math.PI*flight)*height;
      a.y-=airborne+unit*(heavy ? .11:.026)*attack+height*.54*sin(Math.PI*recovery);
      if(heavy) {
        // Different fighting styles share the same travel and contact times.
        const leap=sin(Math.PI*flight);
        if(f.name==="Charizard")a.spin=-.47*leap;
        if(f.name==="Pikachu")a.spin=-.28*leap+.18*attack;
        if(f.name==="Lucario")a.spin=-.43*leap;
        if(f.name==="Garchomp")a.spin=.22*wind*(1-flight)-.23*attack;
        if(f.name==="Gengar")a.spin=-tau*ease(travel);
      }
      x=a.x+dir*unit*(.24+.11*a.strike);
      y=a.y-unit*.46;
      if(ranged && f.name==="Charizard"){
        // Follow both the neck and the forward tilt of the torso.
        const pitch=.33*a.strike+.11*a.guard;
        const jaw=.16+.05*a.strike, rise=.74*(1-.105*a.guard);
        x=a.x+dir*unit*(jaw*cos(pitch)+rise*sin(pitch));
        y=a.y-unit*(rise*cos(pitch)-jaw*sin(pitch));
      }
      tx=home(j)-dir*unit*fighters[j].size*.18;
      ty=floor-unit*fighters[j].size*.45;
      const kick=out((dt-.055)/.16)*(1-ease((dt-.21)/.41));
      if(hit) {
        b.hit=kick;
        b.x+=dir*unit*.23*kick;
        const hop=clamp((dt-.07)/.4);
        b.y-=4*hop*(1-hop)*unit*(heavy ? .24:.12);
      } else {
        const hop=clamp((dt+.19)/.58);
        b.y-=4*hop*(1-hop)*unit*.6;
        b.x+=dir*unit*.10*sin(Math.PI*hop);
        b.spin=.25*sin(tau*hop);
      }
      const anticipation=ease(age/.36)*(1-ease((dt-.14)/.49));
      const stop=hit?ease((dt+.05)/.09)*(1-ease((dt-.10)/.45)):0;
      const tremor=dt>0 && hit?max(0,1-dt/.27)**2*(heavy?11:5):0;
      shakeX=sin(114*dt)*tremor;shakeY=cos(139*dt)*tremor*.56;
      target=mix(home(i),tx,ease(travel));
      zoom=1+anticipation*(heavy ? .20:.105)+stop*(heavy ? .17:.09);
      rush=sin(Math.PI*travel);
      dim=anticipation*(heavy ? .43:.26);
      if(dt < .29)caption=data.labels[i];
      cue("wind"+i,()=>sound(track.move));
      if(age>=track.release)cue("launch"+i,()=>sound("launch"));
      if(dt>=0)cue("hit"+i,()=>sound(hit?(heavy?"smash":"land"):"miss"));
    }
    label(caption,f?.color||"#ffd43b");
    const panX=target*(1-zoom)+shakeX;
    const panY=h*.79*(1-zoom)+shakeY;
    vista.style.transform="translate3d("+panX+"px,"+panY+"px,0) scale("+zoom+")";
    vista.style.opacity=1-dim;

    // Midground atmosphere, contact shadows and energy behind the fighters.
    c.save();
    c.translate(panX,panY);c.scale(zoom,zoom);
    for(let k=0;k < 40;k++) {
      const u=(noise(k*7)+clock*(.07+.09*noise(k)))%1;
      const ex=w*((noise(k+3)+clock*.022+sin(u*5+k)*.024)%1);
      const ey=floor*(1-u*.87);
      streak(ex,ey,3+6*noise(k),-5,1.15,"#ffce70",.82*sin(Math.PI*u));
    }
    pose.forEach((p,n)=>{
      const faded=!data.hp[n]?fall:0;
      glow(p.x,floor+3,unit*.59,"#070613",.9-faded*.6,.13);
      if(faded>=1)return;
      const force=i===n?power:0;
      aura(p.x,p.y-unit*.37,unit*fighters[n].size,fighters[n],clock,force);
      if(entrance)dust(p.x,floor,unit*.68,(t-.57-.08*n)/.37,n?-1:1);
    });
    if(track){
      speedLines(tx,ty,rush,clock,f.light);
      if(!ranged && travel>0 && dt < .12) {
        for(let q=3;q>0;q--) {
          const ghost={...pose[i],x:pose[i].x-dir*q*unit*.21};
          character(f,ghost,i,clock,(4-q)*.065*(1-clamp(dt/.12)));
        }
      }
      dust(home(i),floor,unit*.83,(age-track.release)/.45,dir);
    }
    for(const n of (i===0?[1,0]:[0,1])){
      const fade=!data.hp[n]?fall:0;
      const p=pose[n];
      if(fade){
        p.y+=fade*unit*.15;p.spin+=fade*(n ? .68:-.68);
        for(let k=0;k < 28;k++){
          const a=noise(k)*tau;
          streak(p.x+unit*fade*cos(a)*.59,p.y-unit*(.1+fade*.76+.4*sin(a)),3,-12,2,
            fighters[n].light,sin(Math.PI*fade));
        }
      }
      if(fade < 1) character(fighters[n],p,n,clock+n*1.35,1-fade);
    }
    if(track) {
      if(ranged && travel===0)orb(x,y,unit*.136*power,f,clock,dir);
      if(ranged && travel>0 && dt < .08)projectile(x,y,tx,ty,f,travel,age,dir);
      if(!ranged && travel>0 && dt < .18){
        const px=pose[i].x+unit*.16*dir,py=pose[i].y-unit*.43;
        for(let k=0;k < 8;k++) {
          const length=unit*(.55+noise(k))*dir;
          const oy=unit*(noise(k*3)-.5)*.43;
          streak(px,py+oy,-length,unit*.085,3+k%3,k%2?f.light:f.color,.88*(1-clamp(dt/.18)));
        }
        if(f.name==="Pikachu")bolt(px,py,-dir*unit,unit*.1,f,clock);
        if(f.name==="Charizard"||f.name==="Gengar")orb(px,py,unit*.16,f,clock,dir);
      }
      if(hit && dt>=0 && dt < .54) {
        impact(tx,ty,f,dt,heavy,dir);
        dust(home(j),floor,unit,(dt-.05)/.47,dir);
      }
      if(dt>=0)damageNumber(tx,ty,hit,dt,dir,f);
    }
    c.restore();
    if(track?.panel && age < track.lead)cutIn(f,i,age/track.lead);
    if(data.ended && fall>0 && playing) {
      cue("end",()=>sound("victory"));
      for(let k=0;k < 44;k++){
        streak(w*noise(k),h*(1.04-fall*noise(k+9)),6,-14,2,"#ffe387",sin(fall*Math.PI));
      }
    }
    bars.forEach((update,n)=>{
      const enemy=tracks[1-n];
      const progress=playing&&enemy?out((t-enemy.from-enemy.contact)/.39):1;
      update(Math.round(mix(data.before[n],data.hp[n],progress)));
    });
  }
  return {start,draw,get length(){return length;},winner};
};
