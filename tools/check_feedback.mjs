// Run with node tools/check_feedback.mjs. No server, image decoder or DOM required.
import assert from 'node:assert/strict';
import fs from 'node:fs';
const read = file => fs.readFileSync(new URL('../'+file,import.meta.url));
const src = read('tools/script.js').toString();
assert(read('index.html').toString().includes(src), 'Rebuild index.html');
function part(start,end){
  const i = src.indexOf(start), j = src.indexOf(end,i);
  assert(i >= 0 && j > i, start);
  return src.slice(i,j);
}
const atlas = read('art/feedback.webp');
assert.equal(atlas.toString('ascii',8,16),'WEBPVP8X');
const width = atlas.readUIntLE(24,3)+1, height = atlas.readUIntLE(27,3)+1;
const cues = new Function(part('const SFX_FILES =','const SMP =')+'return {SFX_FILES,SFX_GAIN}')();
for (const [k,n] of Object.entries(cues.SFX_FILES)){
  assert(cues.SFX_GAIN[k]>0,k);
  for (let i=0; i<n; i++) assert(read('art/audio/sfx/'+k+'_'+i+'.mp3').length>100,k);
}
const clips = [], particles = [];
const settings = {flash:1};
const run = {speed:1,fxTime:0,sceneryTime:0,strips:[]};
const draw = {drawImage:(...args)=>clips.push(args.slice(1))};
class Sheet { complete=true; naturalWidth=width; }
const setup = new Function('RM','S','ctx','Image','FEEL_SET','burst','PCOL',
  part('const STRIPS =','function drawAmbient()')+
  'return {STRIPS,emitStrip,tickStrips,drawStrips,upgradeBurst,feedbackSheet}');
const init = reduced => setup(reduced,run,draw,Sheet,settings,(x,y,c,n)=>particles.push(n),['red']);
const fx = init(false);
for (const [key,[sy,w,h,n,ax,ay,fps]] of Object.entries(fx.STRIPS)){
  assert(w>0 && h>0 && ax>0 && ax<w && ay>0 && ay<h && fps>0,key);
  assert(n*(w+2)<=width && sy+h<=height,key);
}
assert(!init(true).emitStrip('build_dust',0,0,90));
fx.feedbackSheet.complete=false;
assert(!fx.emitStrip('build_dust',0,0,90));
fx.feedbackSheet.complete=true;
for (const speed of [1,2,3]){
  run.speed=speed;
  assert(fx.emitStrip('build_dust',70,60,90));
  fx.drawStrips(false);
  assert.equal(clips.length,0);
  fx.drawStrips(true);
  assert.equal(clips.pop()[0],1);
  fx.tickStrips(.18*speed);
  fx.drawStrips(true);
  assert(clips.pop()[0]>1);
  fx.tickStrips(1.5*speed);
  assert.equal(run.strips.length,0);
}
for (const lv of [4,5,6]){
  fx.upgradeBurst({p:[lv],x:10,y:20},0,26);
  assert.equal(particles.pop(),lv===4?26:12);
  assert.equal(run.strips.length,lv===4?0:1);
}
assert.equal(run.strips[0].width,106);
settings.flash=0;
assert(!fx.emitStrip('upgrade_sparkle',80,80,94));
fx.tickStrips(3);
for (let i=0;i<80;i++) fx.emitStrip('splash',10,10,59);
assert.equal(run.strips.length,1);
for (let i=0;i<80;i++) fx.emitStrip('frost_burst',30*i,100,92);
assert.equal(run.strips.length,24);
fx.tickStrips(3);
assert.equal(run.strips.length,0);
console.log('PASS: samples, atlas, layer order, fallback, reduced motion, upgrades, effect limits and expiry at all speeds');
