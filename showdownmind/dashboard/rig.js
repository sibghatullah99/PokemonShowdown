// Joint positions and contours are in the supplied 475-square sprite coordinates.
// Positive angles swing the forward limbs up. Both sides share a left-facing rig.
window.createDuelRig = (() => {
  const profiles = {
    Pikachu: {
      color:"#ffcb26", light:"#fff9b1", eye:[125,174], size:.83, base:438,
      bones:[
        ["tail",305,346, [285,190,389,61,475,55,475,385,328,380,303,355,303,331,289,286,314,251]],
        ["ear",205,152, [189,133,234,60,358,53,356,116,292,153,213,166]],
        ["ear",102,142, [65,151,57,20,136,10,128,130,99,146]],
        ["jab",108,283, [108,249,110,320,0,321,0,244]],
      ],
    },
    Garchomp: {
      color:"#829aff",light:"#c6f8ff",eye:[212,72],size:1.06,base:453,
      bones:[
        ["claw",179,176,[179,126,196,190,175,213,153,239,121,294,88,354,65,373,39,277,16,260,36,170]],
        ["back",300,168,[299,129,318,154,448,143,470,223,418,367,350,385,329,246,312,220,287,188]],
        ["neck",239,122,[113,0,304,0,309,103,262,111,264,126,219,127,199,126,122,103]],
      ],
    },
    Charizard: {
      color:"#ff6129",light:"#ffe174",eye:[226,87],size:1.14,base:404,
      bones:[
        ["wing",177,198,[186,181,176,214,138,223,119,263,4,278,0,59,153,39,173,120]],
        ["farWing",304,205,[316,180,399,51,470,164,474,298,425,282,405,209,377,259,362,245,344,231,303,215]],
        ["neck",242,182,[185,140,160,41,307,40,295,159,265,180,223,174]],
        ["jab",191,223,[188,211,195,239,143,295,115,291,127,233,157,220]],
      ],
    },
    Lucario: {
      color:"#32c8ff",light:"#a6faff",eye:[225,127],size:1,base:453,
      bones:[
        ["jab",182,184,[110,143,168,166,190,162,193,210,161,276,163,300,85,307,92,231]],
        ["back",249,187,[255,177,357,183,427,201,412,247,343,261,274,212,232,200]],
        ["neck",210,150,[126,0,305,0,339,187,299,179,252,159,205,164,165,150]],
        ["step",260,331,[240,326,277,323,304,368,349,458,196,472,205,394]],
      ],
    },
    Gengar: {
      color:"#b572ff",light:"#ffc2fd",eye:[199,232],size:.88,base:452,
      bones:[
        ["jab",110,147,[0,60,112,67,132,109,93,170,0,151]],
        ["back",344,259,[339,215,470,211,475,316,350,315,329,286]],
        ["step",240,380,[193,379,288,371,299,461,182,465]],
      ],
    },
  };

  // Partition each original at its joints once. Leave an overlapping root at
  // each pivot so the parts remain joined through a swing.
  function boneLayer(img, path) {
    const layer=document.createElement("canvas");
    layer.width=layer.height=img.naturalWidth;
    const ctx=layer.getContext("2d");
    ctx.scale(layer.width/475,layer.height/475);
    ctx.clip(path);
    ctx.drawImage(img,0,0,475,475);
    return layer;
  }

  const cache = new Map();
  return function rig(img) {
    const name=img.alt;
    const spec=profiles[name];
    if (!cache.has(name) || cache.get(name).core.width!==img.naturalWidth) {
      const body=new Path2D();
      body.rect(0,0,475,475);
      const pieces=spec.bones.map(([bone,x,y,points])=>{
        const shape = new Path2D();
        shape.moveTo(points[0],points[1]);
        for(let i=2; i < points.length; i+=2) shape.lineTo(points[i],points[i+1]);
        shape.closePath();
        return {bone,x,y,shape,layer:boneLayer(img,shape)};
      });
      const core=boneLayer(img,body);
      const cut=core.getContext("2d");
      cut.globalCompositeOperation="destination-out";
      for(const piece of pieces) {
        cut.fill(piece.shape);
        cut.save();
        cut.beginPath();
        const root={jab:33,ear:23,neck:31,claw:37,back:34,wing:31,farWing:27,step:35,tail:15};
        cut.arc(piece.x,piece.y,root[piece.bone],0,Math.PI*2);
        cut.clip();
        cut.globalCompositeOperation="source-over";
        cut.drawImage(img,0,0,475,475);
        cut.restore();
      }
      cache.set(name,{pieces,core});
    }
    const {pieces,core}=cache.get(name);
    return {...spec,name,img,draw(ctx,pose,clock) {
      const {strike,guard,hit}=pose;
      const beat=Math.sin(clock*3.7);
      const flap=Math.sin(clock*5);
      const angle={
        jab:.07*beat+.78*strike-.36*guard-.42*hit,
        claw:.05*beat+.68*strike-.32*guard-.37*hit,
        back:-.06*beat+.38*strike-.22*guard+.23*hit,
        neck:.035*beat-.14*guard-.20*strike+.27*hit,
        ear:.072*beat+.36*strike-.17*guard-.24*hit,
        step:.03*beat-.24*guard-.32*strike+.29*hit,
        tail:.08*beat+.24*strike-.13*guard-.25*hit,
        wing:.11*flap+.31*strike-.22*guard-.15*hit,
        farWing:-.11*flap-.31*strike+.22*guard+.15*hit,
      };
      for(const {bone,x,y,layer} of pieces) {
        ctx.save();
        ctx.translate(x,y);
        ctx.rotate(angle[bone]);
        ctx.drawImage(layer,-x,-y,475,475);
        ctx.restore();
      }
      ctx.drawImage(core,0,0,475,475);
    }};
  };
})();
