// usage: node build_basemap.mjs <node_modules dir> <out file>   (OpenFreeMap / OpenStreetMap vector tiles)
import {createRequire} from 'module';import fs from 'fs';import {pathToFileURL} from 'url';
const [nm,out]=process.argv.slice(2),req=createRequire(pathToFileURL(nm+'/x.js'));
const imp=async n=>import(pathToFileURL(req.resolve(n)));
const {VectorTile}=await imp('@mapbox/vector-tile');const P=await imp('pbf');const Pbf=P.default||P.PbfReader;
const tpl=(await (await fetch('https://tiles.openfreemap.org/planet')).json()).tiles[0],z=12,n=2**z;
const X=l=>Math.floor((l+180)/360*n),Y=l=>{const r=l*Math.PI/180;return Math.floor((1-Math.log(Math.tan(r)+1/Math.cos(r))/Math.PI)/2*n)};
const jobs=[];for(let x=X(-123.5);x<=X(-122.2);x++)for(let y=Y(49.48);y<=Y(48.97);y++)jobs.push([x,y]);
const g={water:[],park:[],major:[],minor:[]},places={};
const r5=c=>typeof c[0]=='number'?[+c[0].toFixed(5),+c[1].toFixed(5)]:c.map(r5);
const add=(k,f,pt)=>{const m=f.toGeoJSON(...pt).geometry;const multi=m.type.startsWith('Multi');g[k].push(...(multi?m.coordinates:[m.coordinates]).map(r5))};
async function work(){for(let j;j=jobs.pop();){const [x,y]=j;const r=await fetch(tpl.replace('{z}',z).replace('{x}',x).replace('{y}',y));if(!r.ok)throw Error(r.status+' '+j);
 const t=new VectorTile(new Pbf(new Uint8Array(await r.arrayBuffer()))),L=(n,fn)=>{const l=t.layers[n];if(l)for(let i=0;i<l.length;i++)fn(l.feature(i))};
 L('water',f=>f.type==3&&add('water',f,[x,y,z]));
 L('park',f=>f.type==3&&add('park',f,[x,y,z]));
 L('transportation',f=>{if(f.type!=2)return;const c=f.properties.class;if(['motorway','trunk','primary'].includes(c))add('major',f,[x,y,z]);else if(['secondary','tertiary'].includes(c))add('minor',f,[x,y,z])});
 L('place',f=>{const p=f.properties;if(['city','town','suburb','village'].includes(p.class)){places[p.name]={name:p['name:en']||p.name,cls:p.class,rank:p.rank,xy:r5(f.toGeoJSON(x,y,z).geometry.coordinates)}}});
}}
await Promise.all(Array.from({length:8},work));
const rows=Object.entries(g).map(([k,c])=>({k,type:k=='water'||k=='park'?'MultiPolygon':'MultiLineString',coordinates:c}));
fs.writeFileSync(out,'[\n'+rows.map(r=>JSON.stringify(r)).join(',\n')+'\n]\n');
console.log(rows.map(r=>[r.k,r.coordinates.length,JSON.stringify(r).length]),Object.values(places).filter(p=>p.cls!='suburb').map(p=>[p.name,p.cls,p.rank,p.xy].join(' ')).join(' | '));
