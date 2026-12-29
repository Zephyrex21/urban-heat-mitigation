// Fixed color ramps avoid rescaling the same temperature differently across cities.
const lerp=(a,b,t)=>a.map((v,i)=>Math.round(v+(b[i]-v)*t));
export function thermalColor(v) {
  if(typeof v!=='number'||!Number.isFinite(v))return [148,153,162];
  const t=Math.max(0,Math.min(1,(v-20)/45))*3;
  const colors=[[37,92,173],[82,177,175],[245,196,91],[187,36,58]];
  return lerp(colors[Math.min(2,Math.floor(t))],colors[Math.min(3,Math.floor(t)+1)],t===3?1:t%1);
}
export function residualColor(v) {
  if(typeof v!=='number'||!Number.isFinite(v))return [148,153,162];
  const t=Math.min(1,Math.abs(v)/12);
  return lerp([241,241,235],v<0?[40,93,175]:[188,35,55],t);
}
export const formatNumber=(v,d=1)=>typeof v==='number'&&Number.isFinite(v)?v.toFixed(d):'—';
export function mergeSimulation(grid,result,side) {
  if(!grid||!result)return grid;
  const cells=new Map(result.cell_results.map(r=>[r.grid_id,r]));
  return {...grid,features:grid.features.map(f=>{const r=cells.get(f.properties.grid_id);
    return r?{...f,properties:{...f.properties,lst_mean:r['lst_'+side],tier:r['tier_'+side],delta_t:r.delta_t}}:f;
  })};
}
