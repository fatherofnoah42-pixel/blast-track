// Run with node tools/check_forge.mjs. Exercise the actual browser functions without a DOM.
import fs from 'node:fs';
import assert from 'node:assert/strict';
const read=name=>fs.readFileSync(new URL('../'+name,import.meta.url),'utf8');
const src=read('tools/script.js');
assert.ok(read('index.html').includes(src),'Rebuild index.html from tools/script.js');
const part=(a,b)=>src.slice(src.indexOf(a),src.indexOf(b,src.indexOf(a)));
const api=new Function('LAND',`
 const W=LAND?600:360,H=LAND?360:600, CUR_MAP="test",IMG_MAPS={test:{}},S={towers:[]};
 const CH1=[], FORGE_MAPS={}, FORGE_BG={};
 ${part('const MAP_BLOCKS =','const FORGE_BG =')}
 ${part('function checkForge','const previewLevel')}
 ${part('function forgeRoutes','function paintForge')}
 ${part('const imgScale =','const imgBlocked')}
 ${part('const CELL = 20;', 'function findFit(')}
 ${part('function buildSpots(', 'function drawPads(')}
 return {FORGE_MAPS,registerForgeMaps,gridBase,gridSolid,mapGrid,fitAt,forgeInfo,checkForge,forgeRoutes,forgeGrid,im:IMG_MAPS.test,buildSpots,imgToField,fieldToImg};
`);
for(const land of [true,false]){
 const a=api(land);
 for(let i=1;i<=6;i++){
  const id='c1l'+i, map=a.checkForge(id,JSON.parse(read('maps/'+id+'.json')));
  const routes=a.forgeRoutes(map);
  assert.equal(routes.length,i===1?1:2);
  assert.equal(routes.reduce((s,r)=>s+r.w,0),1);
  if(i===5)assert.ok(routes[0].pts[0][1]<routes[1].pts[0][1]&&routes[0].pts.at(-1)[1]>routes[1].pts.at(-1)[1]);
  if(i===6){assert.deepEqual(routes[0].pts.at(-1),routes[1].pts.at(-1));assert.ok(routes[0].pts.some(p=>p[1]<130)&&routes[1].pts.some(p=>p[1]>730))}
  a.im.h=map.height;a.im.w=map.width;
  a.im.grid=a.forgeGrid(map.game.mask,land);
  for(const node of map.nodes){
   const pt=a.fieldToImg(a.im,...a.imgToField(a.im,node.x,node.y));
   assert.ok(Math.hypot(pt[0]-node.x,pt[1]-node.y)<.001);
  }
  const expected=n=>map.game.mask.reduce((count,row,y)=>count+[...row].filter((_,x)=>
     Array.from({length:n},(_,d)=>map.game.mask[y+d]?.slice(x,x+n)).every(r=>r==='0'.repeat(n))).length,0);
  for(const n of [2,3])assert.equal(a.buildSpots(n).length,expected(n));
  a.FORGE_MAPS[id]=map;
  a.registerForgeMaps();
  const grid=a.forgeInfo(id,map).grid;
  if(i<=2){
    assert.ok(grid.includes(2),'scenery mask missing');
    a.im.grid=grid;
    for(const n of [2,3]){
      const free=a.buildSpots(n).length;
      assert.ok(free>0 && free<expected(n),id+' invalid scenery footprint '+n+': '+free);
    }
    assert.deepEqual(a.forgeInfo(id,{...map,seed:map.seed+1}).grid,a.forgeGrid(map.game.mask,land));
  }
  const base=a.gridBase(id,map), solid=a.gridSolid(map);
  const edit=(p,c)=>'.'.repeat(p)+c+'.'.repeat(509-p);
  assert.throws(()=>a.checkForge(id,{...map,gridEdits:'+'}));
  let found=false;
  for(let y=0;y<16&&!found;y++)for(let x=0;x<29&&!found;x++){
    const k=y*30+x,blocked=[k,k+1,k+30,k+31].filter(j=>base[j]);
    if(blocked.length!==1||solid(blocked[0]))continue;
    const p=blocked[0],gx=land?x:15-y,gy=land?y:x;
    for(const [c,can] of [['.',false],['+',true],['x',false],['.',false]]){
      const m=a.checkForge(id,{...map,gridEdits:edit(p,c)});
      a.im.grid=a.forgeInfo(id,m).grid;
      assert.equal(a.fitAt(gx,gy,2),can);
    }
    found=true;
  }
  assert.ok(found,id+' no near miss');
  const locked=base.findIndex((v,j)=>v&&solid(j));
  assert.ok(locked>=0);
  const rotated=j=>land?j:(j%30)*17+16-Math.floor(j/30);
  assert.ok(a.mapGrid(id,{...map,gridEdits:edit(locked,'+')},land)[rotated(locked)]);
  const free=base.indexOf(0);
  assert.ok(a.mapGrid(id,{...map,gridEdits:edit(free,'x')},land)[rotated(free)]);
  if(i===1)assert.throws(()=>a.checkForge('c1l2',map));
 }
}
console.log('PASS: six packages, both orientations, route topology, tower footprints, per-cell overrides and coordinate mapping');
