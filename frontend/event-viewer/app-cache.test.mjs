import test from 'node:test';
import assert from 'node:assert/strict';

const flush=()=>new Promise(resolve=>setImmediate(resolve));

// Drive the shipped app handlers with synthetic runs, images and clock ticks.
async function setup(t){
  const elements=new Map(),images=[],run={key:'A',runId:'a',label:'A',frames:3,fps:5,cameras:['CAM'],status:'OK'};
  let tick;
  const el=()=>({set id(value){elements.set(value,this);},classList:{toggle(){}},dataset:{},style:{},add(){},append(){},addEventListener(k,f){this[k]=f;},replaceChildren(){}});
  function byId(id){if(!elements.has(id))elements.set(id,el());return elements.get(id);}
  const globals={
    document:{body:el(),getElementById:byId,createElement:el,querySelector:()=>null,querySelectorAll:()=>[]},
    window:{addEventListener(){}},location:{search:''},Option:class {},
    fetch:async()=>({json:async()=>[run,{...run,key:'B',runId:'b',status:'UNAVAILABLE'}]}),
    Image:class {constructor(){images.push(this);}},
    setInterval:fn=>{tick=fn;},
  };
  for(const [k,v] of Object.entries(globals)){
    const prior=Object.getOwnPropertyDescriptor(globalThis,k);
    Object.defineProperty(globalThis,k,{value:v,writable:true,configurable:true});
    t.after(()=>{if(prior)Object.defineProperty(globalThis,k,prior);else delete globalThis[k];});
  }
  await import('./app.mjs?test='+encodeURIComponent(t.name));await flush();
  const matching=i=>images.filter(img=>img.src==='/media/A/CAM/00000'+i+'.png');
  matching(0)[0].onload();await flush();
  return {byId,matching,tick:()=>tick(performance.now()+500),select:i=>{byId('run').value=String(i);return byId('run').onchange();}};
}

test('pending stale prefetch cannot advance a recreated same-URL frame',async t=>{
  const {byId,matching,select,tick}=await setup(t);
  const oldDone=matching(1)[0].onerror;
  const reload=select(0);matching(0)[1].onload();await reload;
  const current=matching(1)[1];oldDone();await flush();
  byId('play').onclick();tick();
  assert.equal(byId('frameno').textContent,'frame 0 / 2');
  current.onload();await flush();tick();
  assert.equal(byId('frameno').textContent,'frame 1 / 2');
  assert.equal(byId('img-CAM').src,'/media/A/CAM/000001.png');
  assert.match(byId('cap-CAM').textContent,/CAM/);
});

test('late prefetch completion after clearing the cache settles without exception',async t=>{
  const {byId,matching,select}=await setup(t);
  const oldDone=matching(1)[0].onload;
  await select(1);oldDone();await flush();
  assert.equal(byId('grid').hidden,true);
  assert.match(byId('unavailable').textContent,/UNAVAILABLE/);
});

test('a detached grid image cannot report the status of a new grid camera',async t=>{
  const {byId,matching,select}=await setup(t);
  const oldImage=byId('img-CAM');
  const reload=select(0),newFigure=byId('fig-CAM'),newImage=byId('img-CAM');
  oldImage.error();assert.equal(newFigure.dataset.status,'PENDING');
  matching(0)[1].onload();await reload;newImage.load();
  oldImage.error();assert.equal(newFigure.dataset.status,'READY');
  assert.equal(byId('miss-CAM').hidden,true);
});
