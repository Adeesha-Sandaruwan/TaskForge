(() => {
 const editor=document.getElementById('id_definition_text'), root=document.getElementById('workflow-canvas');
 if(!editor||!root)return;
 let steps;try{steps=JSON.parse(editor.value||'[]')}catch{steps=[]}
 const types={trigger:'Start',action:'Action',condition:'Condition',branch:'Choose a path',loop:'Repeat',validate:'Check data',transform:'Change data',filter:'Filter list'};
 const el=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n};
 const save=()=>{editor.value=JSON.stringify(steps,null,2);document.dispatchEvent(new Event('workflow:changed'))};
 function button(text,fn){const b=el('button',text);b.type='button';b.className='button quiet';b.onclick=fn;return b}
 function field(card,label,value,change,kind='text'){
   const wrap=el('label',label), input=el(kind==='json'?'textarea':'input');
   input.value=kind==='json'?JSON.stringify(value??{},null,2):(value??'');
   input.oninput=()=>{if(kind==='json'){try{change(JSON.parse(input.value));input.setCustomValidity('')}catch{input.setCustomValidity('Enter valid JSON')}}else change(input.value);save()};
   wrap.append(input);card.append(wrap);
 }
 function drawList(list,parent,title,depth=0,path=''){
   if(depth>5)return;
   const section=el('section');section.className='canvas-list';if(title)section.append(el('h3',title));parent.append(section);
   list.forEach((step,i)=>{
     const card=el('article');card.className='canvas-node';card.dataset.stepPath=path+i;card.tabIndex=-1;card.append(el('strong',`${i+1}. ${types[step.type]||step.type}`));
     const handle=el('span','Drag to reorder');handle.draggable=true;handle.className='drag-handle';
     handle.ondragstart=e=>{e.dataTransfer.setData('text/plain',String(i));section._dragList=list};
     card.ondragover=e=>{if(section._dragList===list)e.preventDefault()};
     card.ondrop=e=>{e.preventDefault();const from=Number(e.dataTransfer.getData('text/plain'));if(section._dragList===list&&Number.isInteger(from)&&from>=0&&from<list.length){list.splice(i,0,list.splice(from,1)[0]);save();draw()}};card.append(handle);
     field(card,'Step name',step.name,v=>step.name=v);
     const controls=el('div');controls.className='head-actions';
     controls.append(button('Move up',()=>{if(i){[list[i-1],list[i]]=[list[i],list[i-1]];save();draw()}}),button('Move down',()=>{if(i<list.length-1){[list[i+1],list[i]]=[list[i],list[i+1]];save();draw()}}),button('Remove',()=>{list.splice(i,1);save();draw()}));card.append(controls);
     if(['condition','branch','validate','loop'].includes(step.type))field(card,'Input field',step.field,v=>step.field=v);
     if(['condition','branch','filter'].includes(step.type)){
       const select=el('select');['eq','ne','gt','gte','lt','lte','contains'].forEach(x=>{const o=el('option',x);o.value=x;select.append(o)});select.value=step.operator||'eq';select.onchange=()=>{step.operator=select.value;save()};card.append(el('span','Comparison'),select);field(card,'Compare value',step.value,v=>{try{step.value=JSON.parse(v)}catch{step.value=v}});
     }
     if(!path && ['condition','branch'].includes(step.type)){
       const label=el('label','After the no path, go to'), target=el('select');
       const normal=el('option','Next step');normal.value='';target.append(normal);
       list.forEach((s,n)=>{const option=el('option',(n+1)+'. '+(s.name||s.type));option.value=String(n);target.append(option)});
       target.value=step.else_index===undefined?'':String(step.else_index);
       target.onchange=()=>{if(target.value==='')delete step.else_index;else step.else_index=Number(target.value);save()};
       label.append(target);card.append(label);
     }
     if(step.type==='transform'||step.type==='filter'){field(card,'Source field',step.source,v=>step.source=v);field(card,'Output field',step.target,v=>step.target=v);if(step.type==='transform'){const sel=el('select');['copy','uppercase','lowercase','trim','number'].forEach(x=>{const o=el('option',x);o.value=x;sel.append(o)});sel.value=step.operation||'copy';sel.onchange=()=>{step.operation=sel.value;save()};card.append(sel)}}
     if(step.type==='action'){field(card,'Connection ID (leave blank for a local data change)',step.connector_id,v=>step.connector_id=v?Number(v):null);field(card,'Provider operation (leave blank for local changes)',step.operation,v=>step.operation=v);field(card,'Action input fields',step.input||{},v=>step.input=v,'json');field(card,'Save provider result to field',step.output,v=>step.output=v);field(card,'Sample provider result for preview',step.sample_output||{},v=>step.sample_output=v,'json');field(card,'Local field changes',step.set||{},v=>step.set=v,'json')}
     section.append(card);
     if(['condition','branch'].includes(step.type)){step.then=step.then||[];step.else=step.else||[];drawList(step.then,card,'If yes',depth+1,path+i+'.then.');drawList(step.else,card,'If no',depth+1,path+i+'.else.')}
     if(step.type==='loop'){step.body=step.body||[];drawList(step.body,card,'For each item',depth+1,path+i+'.body.')}
     if(i<list.length-1)section.append((()=>{const d=el('div','↓ Next step');d.className='canvas-next';return d})());
   });
   const picker=el('select');Object.entries(types).forEach(([k,v])=>{const o=el('option',v);o.value=k;picker.append(o)});
   section.append(picker,button('Add step',()=>{list.push({type:picker.value,name:types[picker.value]});save();draw()}));
 }
 function draw(){root.replaceChildren();drawList(steps,root,'')}
 draw();
})();
