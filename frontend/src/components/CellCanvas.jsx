import {useEffect,useRef} from 'react';
import './CellCanvas.css';

// A non-WebGL spatial alternative. Geographic cell coordinates are projected
// locally for display; this is not a street basemap or a navigation tool.
export function supportsWebGL(){
  try {const c=document.createElement('canvas');const gl=c.getContext('webgl2');if(!gl)return false;gl.getExtension('WEBGL_lose_context')?.loseContext();return true;}catch{return false}
}
export default function CellCanvas({data,color,opacity=.8,onCell,highlightIds=[]}){
 const canvas=useRef(null),hits=useRef([]);
 useEffect(()=>{
   const c=canvas.current;if(!c)return;
   const draw=()=>{
     const rect=c.getBoundingClientRect(),w=rect.width,h=rect.height; if(!w||!h)return;
     const dpr=Math.min(window.devicePixelRatio||1,2);c.width=Math.round(w*dpr);c.height=Math.round(h*dpr);
     const ctx=c.getContext('2d');if(!ctx)return;ctx.scale(dpr,dpr);ctx.clearRect(0,0,w,h);hits.current=[];
     const fs=data?.features||[];
     const polys=fs.flatMap(f=>{
       const g=f.geometry;if(!g)return [];
       const rings=g.type==='Polygon'?[g.coordinates[0]]:g.type==='MultiPolygon'?g.coordinates.map(p=>p[0]):[];
       return rings.filter(r=>r?.length>2).map(r=>({r,p:f.properties}));
     });
     let west=Infinity,east=-Infinity,south=Infinity,north=-Infinity;
     for(const {r} of polys)for(const [x,y] of r){west=Math.min(west,x);east=Math.max(east,x);south=Math.min(south,y);north=Math.max(north,y)}
     if(!polys.length)return;
     const lonScale=Math.cos((north+south)/2*Math.PI/180),dx=Math.max((east-west)*lonScale,1e-6),dy=Math.max(north-south,1e-6);
     const k=Math.min((w-28)/dx,(h-45)/dy),ox=(w-dx*k)/2,oy=(h-dy*k)/2;
     const highlighted=new Set(highlightIds);
     for(const {r,p} of polys){
       const path=new Path2D();
       r.forEach(([x,y],i)=>{const a=ox+(x-west)*lonScale*k,b=oy+(north-y)*k;i?path.lineTo(a,b):path.moveTo(a,b)});
       path.closePath();ctx.fillStyle=`rgba(${color(p).join(',')},${opacity})`;ctx.fill(path);
       if(highlighted.has(p.grid_id)){ctx.strokeStyle='#147bdb';ctx.lineWidth=2;ctx.stroke(path)}
       hits.current.push({path,p});
     }
   };
   const ro=new ResizeObserver(draw);ro.observe(c);draw();return()=>ro.disconnect();
 },[data,color,opacity,highlightIds]);
 function click(e){const c=canvas.current,ctx=c.getContext('2d'),r=c.getBoundingClientRect(),x=(e.clientX-r.left)*c.width/r.width,y=(e.clientY-r.top)*c.height/r.height;
   for(const hit of hits.current){if(ctx.isPointInPath(hit.path,x,y)){onCell?.(hit.p);break}}
 }
 return <div className="cell-canvas-wrap"><canvas ref={canvas} onClick={click} aria-label="Spatial cells plotted in geographic coordinates"/><span className="canvas-fallback-note">2D cell view · WebGL unavailable · no street basemap</span></div>
}
