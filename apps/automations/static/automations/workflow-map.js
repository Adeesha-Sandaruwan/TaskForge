(() => {
  const editor=document.getElementById("id_definition_text"), root=document.getElementById("workflow-canvas");
  if (!editor || !root) return;
  const ns="http://www.w3.org/2000/svg", wrap=document.createElement("div");
  wrap.className="canvas-map";wrap.setAttribute("aria-label","Workflow connections");root.before(wrap);
  function svg(tag,attrs={}) { const el=document.createElementNS(ns,tag); for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);return el; }
  function draw() {
    let steps;try{steps=JSON.parse(editor.value||"[]")}catch{return}
    if(!Array.isArray(steps))return;
    let row=0;const nodes=[],edges=[],jumps=[];
    function walk(list,x,path,depth) {
      if(!Array.isArray(list)||depth>5)return {entry:null,exits:[]};
      let entry=null,exits=[];
      list.forEach((step,i)=>{
        if(!step||typeof step!=="object")return;
        const n={x,y:30+row++*74,path:path+i,label:String(step.name||step.type||"Step")};nodes.push(n);
        if(!entry)entry=n;
        for(const prev of exits)edges.push([prev,n]);
        if(["condition","branch"].includes(step.type)) {
          const yes=walk(step.then,x-100,path+i+".then.",depth+1);
          const no=walk(step.else,x+100,path+i+".else.",depth+1);
          if(yes.entry)edges.push([n,yes.entry]);
          if(no.entry)edges.push([n,no.entry]);
          const noExits=no.entry?no.exits:[n];
          if(!path && Number.isInteger(step.else_index)) {
            for(const end of noExits)jumps.push([end,step.else_index]);
            exits=yes.entry?yes.exits:[n];
          } else exits=[...(yes.entry?yes.exits:[n]),...noExits];
        } else if(step.type==="loop") {
          const body=walk(step.body,x+100,path+i+".body.",depth+1);
          if(body.entry){edges.push([n,body.entry]);for(const end of body.exits)edges.push([end,n]);}
          exits=[n];
        } else exits=[n];
      });
      return {entry,exits};
    }
    walk(steps,600,"",0);
    for(const [from,index] of jumps){const to=nodes.find(n=>n.path===String(index));if(to)edges.push([from,to]);}
    const canvas=svg("svg",{viewBox:"0 0 1200 "+Math.max(90,row*74+20),role:"group","aria-label":"Workflow map"});
    const defs=svg("defs"), marker=svg("marker",{id:"map-arrow",viewBox:"0 0 10 10",refX:9,refY:5,markerWidth:6,markerHeight:6,orient:"auto-start-reverse"});
    marker.append(svg("path",{d:"M 0 0 L 10 5 L 0 10 z",fill:"currentColor"}));defs.append(marker);canvas.append(defs);
    for(const [a,b] of edges) {
      const d=b.y>a.y ? "M "+a.x+" "+(a.y+18)+" L "+b.x+" "+(b.y-18) :
        "M "+(a.x+80)+" "+a.y+" C "+(a.x+115)+" "+a.y+" "+(b.x+115)+" "+b.y+" "+(b.x+80)+" "+b.y;
      canvas.append(svg("path",{d, "marker-end":"url(#map-arrow)"}));
    }
    for(const n of nodes) {
      const group=svg("g",{tabindex:0,role:"button","aria-label":"Edit "+n.label});
      group.append(svg("rect",{x:n.x-80,y:n.y-18,width:160,height:36,rx:9}));
      const label=svg("text",{x:n.x,y:n.y+4,"text-anchor":"middle"});
      label.textContent=n.label.length>23?n.label.slice(0,22)+"…":n.label;group.append(label);
      const focus=()=>{const card=[...root.querySelectorAll("[data-step-path]")].find(el=>el.dataset.stepPath===n.path);if(card){card.scrollIntoView({block:"center"});card.focus();}};
      group.addEventListener("click",focus);group.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();focus();}});
      canvas.append(group);
    }
    wrap.replaceChildren(canvas);
  }
  document.addEventListener("workflow:changed",()=>requestAnimationFrame(draw));
  editor.addEventListener("input",draw);draw();
})();

