let token='',busy=false;
export const $=query=>document.querySelector(query);
export function tag(type,text,cls=''){
  const n=document.createElement(type);
  if(text!==undefined&&text!==null)n.textContent=String(text);
  if(cls)n.className=cls;
  return n;
}
export function group(...items){
  const n=tag('div');n.append(...items);return n;
}
export function button(label,fn,cls='minor'){
  const n=tag('button',label,cls); n.type='button';n.onclick=()=>act(fn);return n;
}
export function badge(label,cls=''){return tag('span',label,'badge '+cls);}
export function row(...nodes){
  const line=group(...nodes);line.className='row';return line;
}
export function metrics(data){
  $('#metrics').replaceChildren(...data.map(([label,val,hint])=>{
    const n=group(tag('span',label),tag('strong',val),tag('small',hint));n.className='metric';return n;
  }));
}
export function table(labels,rows){
  const t=tag('table'),head=t.createTHead().insertRow();
  for(const label of labels)head.append(tag('th',label));
  const b=t.createTBody();
  for(const cells of rows){
    const r=b.insertRow();
    for(const content of cells){
      const cell=r.insertCell();
      if(content instanceof Node)cell.append(content);else cell.textContent=content??'—';
    }
  }
  const box=group(t);box.className='table-wrap';return box;
}
export function download(name,object){
  const a=tag('a');const raw=typeof object==='string'?object:JSON.stringify(object,null,2);
  a.href=URL.createObjectURL(new Blob([raw],{type:'application/octet-stream'}));
  a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000);
}
export function note(message,failed=false){
  $('#message').textContent=message;
  $('#message').className=failed?'error':'';
}
export async function api(path,body,method=body===undefined?'GET':'POST'){
  const resp=await fetch('/api/'+path,{method,body:body===undefined?undefined:JSON.stringify(body),
    headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'}});
  const data=await resp.json();
  if(!resp.ok){
    if(resp.status===401)login();
    throw Error(typeof data.detail==='string'?data.detail:'Check the fields and try again.');
  }
  return data;
}
export async function act(fn){
  if(busy)return;
  busy=true;document.body.setAttribute('aria-busy','true');note('Working…');
  try{await fn();if($('#message').textContent==='Working…')note('');}
  catch(e){note(e.message,true);}
  finally{busy=false;document.body.removeAttribute('aria-busy');}
}
function login(){
  token='';$('#login').hidden=false;$('#desk').hidden=true;$('#lock').hidden=true;
  $('#pass').focus();
}
export async function boot(refresh){
  const mode=await (await fetch('/mode')).json();
  $('#environment').textContent=mode.demo?'Local demo':'Private deployment';
  document.querySelectorAll('[data-demo]').forEach(x=>x.hidden=!mode.demo);
  $('#lock').onclick=()=>location.reload();
  async function enter(key){
    token=key;await refresh(mode);$('#login').hidden=true;$('#desk').hidden=false;$('#lock').hidden=mode.quick;
  }
  $('#login').onsubmit=e=>{e.preventDefault();const key=$('#pass').value;$('#pass').value='';act(()=>enter(key));};
  if(mode.quick)await act(()=>enter('local-demo'));else login();
}
