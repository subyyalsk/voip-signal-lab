import {$,api,act,boot,note,button,badge,metrics,tag,group,row,table,download} from './ui.js';
const headers={rtp:'stream,seq,timestamp,arrival_ms,clock_hz',sip:'call_id,ms,source,target,message',cdr:'call_id,trunk,duration,billsec,disposition'};
function fields(){
  const k=$('#kind').value;
  $('#header').replaceChildren(tag('strong','CSV header'),tag('code',headers[k]));
  $('#example').textContent='Analyze sample '+k.toUpperCase();
}
$('#kind').onchange=fields;fields();
async function example(){return (await api('examples/'+$('#kind').value)).csv;}
$('#template').onclick=()=>act(async()=>download('sample-'+$('#kind').value+'.csv',await example()));
$('#example').onclick=()=>act(async()=>{
  const kind=$('#kind').value;
  const data=await api('reports',{kind,title:'Synthetic '+kind.toUpperCase()+' report',csv_text:await example()});await load(data);
});
$('#upload').onsubmit=e=>{e.preventDefault();act(async()=>{
  const file=$('#file').files[0];
  if(file.size>3000000)throw Error('File is larger than 3 MB.');
  const report=await api('reports',{title:$('#title').value,kind:$('#kind').value,csv_text:await file.text()});
  await load(report);note('Report saved.');
});};
const fmt=v=>v===null?'—':v+' ms';
function render(rec){
  const el=$('#detail');el.replaceChildren();
  if(!rec){
    $('#metrics').replaceChildren();el.append(tag('h2','Report preview'),tag('p','Load a sample or choose a CSV file. Each format has its own metrics and downloadable example.'));return;
  }
  const d=rec.result,s=d.summary;
  el.append(row(tag('h2',rec.title),badge(d.kind.toUpperCase())),tag('small',d.rows+' input rows · '+new Date(rec.at*1000).toLocaleString()));
  if(d.kind==='rtp'){
    metrics([['Streams',s.streams,'One stream per direction / SSRC'],['Received',s.unique,'Unique packets'],['Sequence gaps',s.loss_pct+'%','Inside observed range'],['Peak jitter',fmt(s.peak_ms),'Smoothed interarrival']]);
    el.append(tag('h3','Stream quality'),table(['Stream','Packets','Loss','Jitter','Peak','Advisory'],d.streams.slice(0,100).map(x=>
      [x.stream,x.received,x.loss_pct+'%',fmt(x.jitter_ms),fmt(x.peak_ms),badge(x.advisory.label,x.advisory.label==='low variation'?'':'warn')])));
    el.append(tag('h3','Sequence checks'),table(['Stream','Expected','Gaps','Duplicate','Reordered'],d.streams.slice(0,100).map(x=>[x.stream,x.expected,x.missing,x.duplicate,x.reordered])));
    el.append(tag('p','The local nearest-neighbor advisory uses illustrative labels. Sequence gaps can include capture loss. Check endpoint counters before diagnosing the network.'));
  }else if(d.kind==='sip'){
    metrics([['Dialogs',s.dialogs,'Single INVITE attempts'],['2xx',s.answered,'Final success responses'],['Incomplete',s.incomplete,'No observed final'],['Setup p95',fmt(s.p95_ms),'All observed finals']]);
    for(const item of d.dialogs.slice(0,100)){
      const details=tag('details'),head=tag('summary',item.call_id+' · '+(item.final||'Incomplete')+' · '+fmt(item.setup_ms));
      details.append(head,table(['Time','From','Message','To'],item.timeline.slice(0,200).map(t=>[fmt(t.ms),t.source,t.message,t.target])));
      details.open=d.dialogs[0]===item;el.append(details);
    }
  }else{
    metrics([['Legs',s.legs,'Records analyzed'],['Answer rate',s.answer_pct+'%','Answered / all legs'],['Mean talk',s.acd_s===null?'—':s.acd_s+' s','Answered legs'],['Wait p95',s.wait_p95_s===null?'—':s.wait_p95_s+' s','Duration minus billsec']]);
    el.append(tag('h3','Trunk comparison'),table(['Trunk','Legs','Answered','Rate','ACD (s)','p95 wait (s)'],d.groups.slice(0,100).map(x=>[x.trunk,x.legs,x.answered,x.answer_pct+'%',x.acd_s,x.wait_p95_s])));
    el.append(tag('h3','Disposition breakdown'));
    for(const [reason,count] of Object.entries(d.dispositions)){
      const bar=tag('progress');bar.max=s.legs;bar.value=count;bar.setAttribute('aria-label',reason);
      el.append(group(tag('small',reason+' · '+count),bar));
    }
  }
  el.append(tag('small','Preview limited to 100 groups and 200 events per SIP dialog. Export for full results.'));
  el.append(row(button('Export report',()=>download('signal-'+rec.id.slice(0,8)+'.json',rec)),button('Delete report',async()=>{
    if(confirm('Delete this saved report?')){await api('reports/'+rec.id,undefined,'DELETE');await load();}
  },'danger')));
}
async function load(rec){
  const reports=await api('reports'),list=$('#reports');list.replaceChildren();
  for(const r of reports)list.append(row(button(r.title,async()=>render(await api('reports/'+r.id)),'quiet'),badge(r.kind)));
  if(!reports.length)list.append(tag('p','No saved reports.'));
  render(rec??(reports.length?await api('reports/'+reports[0].id):null));
}
boot(()=>load());
