import { useState, useEffect, useMemo } from 'react';
import DeckGL from '@deck.gl/react';
import { GeoJsonLayer } from '@deck.gl/layers';
import Map from 'react-map-gl/maplibre';
import { Info, Layers, MapPin, RotateCcw } from 'lucide-react';
import 'maplibre-gl/dist/maplibre-gl.css';
import { API_BASE } from '../api';
import { useTheme } from '../ThemeContext';
import LstExplainerModal from '../components/LstExplainerModal';
import ServerWakingNotice from '../components/ServerWakingNotice';
import ValidationBadge from '../components/ValidationBadge';
import { thermalColor, residualColor, formatNumber } from '../analysis';
import './MapView.css';
import CellCanvas,{supportsWebGL} from '../components/CellCanvas';

const STYLES = {dark:'https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json',light:'https://basemaps.cartocdn.com/gl/positron-gl-style/style.json'};
const TIERS = {critical:[187,36,58],high:[239,108,47],moderate:[245,185,79],normal:[100,168,146],cool:[53,111,192]};
const MODES = [['synthetic','Synthetic LST'],['observed','Landsat LST'],['residual','Difference'],['tier','Relative tiers']];
const get = async (path, signal) => {
  const r=await fetch(API_BASE+path,{signal}); if(!r.ok) throw Error(`Request failed (${r.status})`); return r.json();
};

export default function MapView({ city, cityInfo }) {
  const {theme}=useTheme();
  const [webgl]=useState(supportsWebGL);
  const [data,setData]=useState(null),[evidence,setEvidence]=useState(null),[mode,setMode]=useState('synthetic');
  const [loading,setLoading]=useState(true),[error,setError]=useState(''),[attempt,setAttempt]=useState(0);
  const [selected,setSelected]=useState(null),[showLstInfo,setShowLstInfo]=useState(false),[observing,setObserving]=useState(false);
  const [obsError,setObsError]=useState(''),[evidenceAttempt,setEvidenceAttempt]=useState(0),[opacity,setOpacity]=useState(0.8),[onlyHot,setOnlyHot]=useState(false);
  const [longitude,latitude]=cityInfo?.center || [77.2,28.61];
  const initial=useMemo(()=>({longitude,latitude,zoom:10.5,pitch:0,bearing:0}),[longitude,latitude]);
  const [camera,setCamera]=useState(initial);
  useEffect(()=>{
    const c=new AbortController();
    Promise.all([get('/api/v1/grid?city='+city,c.signal),get('/api/v1/overview?city='+city,c.signal),get('/api/v1/validation?city='+city,c.signal).catch(()=>null)])
      .then(([grid,overview,validation])=>{if(!c.signal.aborted){setData({grid,overview,validation});setError('')}})
      .catch(e=>{if(!c.signal.aborted)setError(e.message)})
      .finally(()=>{if(!c.signal.aborted)setLoading(false)});
    return ()=>c.abort();
  },[city,attempt]);
  const needEvidence=mode==='observed'||mode==='residual';
  useEffect(()=>{
    if(!needEvidence||evidence||!data?.validation?.available||!data.validation.cells_covered)return;
    const c=new AbortController();
    get('/api/v1/evidence/cells?city='+city,c.signal).then(d=>{if(!c.signal.aborted){setEvidence(d);setObsError('')}})
      .catch(e=>{if(!c.signal.aborted)setObsError(e.message)})
      .finally(()=>{if(!c.signal.aborted)setObserving(false)});
    return ()=>c.abort();
  },[city,needEvidence,evidence,data?.validation,evidenceAttempt]);
  const mapData=useMemo(()=>{
    const src=needEvidence?evidence:data?.grid;
    if(!src)return null;
    return onlyHot?{...src,features:src.features.filter(f=>['high','critical'].includes(f.properties.tier))}:src;
  },[needEvidence,evidence,data,onlyHot]);
  const layers=useMemo(()=>[new GeoJsonLayer({id:'heat-cells',data:mapData,pickable:true,stroked:true,filled:true,
    getLineColor:[90,90,90,40],lineWidthMinPixels:0.5,opacity,
    getFillColor:d=>mode==='tier'?(TIERS[d.properties.tier]||[128,128,128]):mode==='residual'?residualColor(d.properties.residual_c):thermalColor(mode==='observed'?d.properties.lst_satellite_c:d.properties.lst_mean),
    updateTriggers:{getFillColor:mode},onClick:i=>{if(i.object)setSelected(i.object.properties)}
  })],[mapData,mode,opacity]);
  const ov=data?.overview, val=data?.validation;
  const obsAvailable=Boolean(val?.available&&val.cells_covered>0);
  function choose(m){setSelected(null);setMode(m);if(['observed','residual'].includes(m)&&!evidence){setObserving(true);setObsError('')}}
  const metric=(label,value)=> <div className="kpi-card" key={label}><span className="kpi-label">{label}</span><strong className="kpi-value">{value}</strong></div>;
  return <div className="heat-workspace">
    <header className="heat-header"><div><p className="section-kicker">Spatial explorer</p><h1>{cityInfo?.name||city.replaceAll('_',' ')}</h1><p>Land-surface temperature · not air temperature or live heat risk</p></div><button className="map-action" onClick={()=>setShowLstInfo(true)}><Info size={17}/> LST guide</button></header>
    <div className="heat-layout">
      <section className="heat-map-panel glass-panel" aria-label="Interactive heat map">
        <div className="map-toolbar"><div className="layer-switch" aria-label="Map layer">{MODES.map(([id,label])=><button key={id} aria-pressed={mode===id} disabled={['observed','residual'].includes(id)&&!obsAvailable} onClick={()=>choose(id)}>{label}</button>)}</div><button className="map-action" title="Reset map" aria-label="Reset map" onClick={()=>setCamera(initial)}><RotateCcw size={16}/></button></div>
        <div className="map-canvas">
          {webgl?<DeckGL viewState={camera} onViewStateChange={({viewState})=>setCamera(viewState)} controller layers={layers}
            getTooltip={({object})=>object?{text:`${object.properties.grid_id}\nSynthetic: ${formatNumber(object.properties.lst_mean)}°C${object.properties.lst_satellite_c!=null?`\nLandsat: ${formatNumber(object.properties.lst_satellite_c)}°C`:''}`}:null}>
            <Map mapStyle={STYLES[theme]}/>
          </DeckGL>:<CellCanvas data={mapData} opacity={opacity} onCell={setSelected} color={p=>mode==='tier'?(TIERS[p.tier]||[128,128,128]):mode==='residual'?residualColor(p.residual_c):thermalColor(mode==='observed'?p.lst_satellite_c:p.lst_mean)}/>}
          {(loading|| (needEvidence&&observing&&!evidence))&&<div className="loading-overlay"><ServerWakingNotice compact/></div>}
          {error&&<div className="loading-overlay"><p>{error}</p><button className="map-action" onClick={()=>{setLoading(true);setError('');setAttempt(a=>a+1)}}>Retry</button></div>}
          {needEvidence&&obsError&&<div className="loading-overlay"><p>Satellite cells could not be loaded: {obsError}</p><button className="map-action" onClick={()=>{setObserving(true);setObsError('');setEvidenceAttempt(a=>a+1)}}>Retry</button></div>}
          <div className="map-caption"><Layers size={15}/>{mode==='synthetic'?'Generated baseline':mode==='tier'?'City-relative synthetic tiers':mode==='observed'?'Archived satellite scene · valid cells only':'Synthetic minus Landsat · valid cells only'}</div>
        </div>
        <div className="map-bottom"><label>Overlay opacity <input type="range" min=".15" max="1" step=".05" value={opacity} onChange={e=>setOpacity(+e.target.value)}/></label><label><input type="checkbox" checked={onlyHot} onChange={e=>setOnlyHot(e.target.checked)}/> Synthetic hotspots only</label></div>
      </section>
      <aside className="heat-inspector glass-panel">
        <div className="inspector-title"><span className="section-kicker">Study area</span><h2>{ov?.city||cityInfo?.name||'City overview'}</h2><p>{ov?.analysis_period||'Loading study period'} · synthetic baseline</p></div>
        {ov&&<div className="kpi-grid">{metric('Mean surface temp',formatNumber(ov.mean_lst_c)+'°C')}{metric('Max synthetic LST',formatNumber(ov.max_lst_c)+'°C')}{metric('Hotspot grid area',formatNumber(ov.hotspot_area_km2)+' km²')}{metric('Max above city mean','+'+formatNumber(ov.uhi_intensity_c)+'°C')}</div>}
        <div className="legend"><h3>{mode==='tier'?'Relative heat tiers':mode==='residual'?'Difference (°C)':'Surface temperature (°C)'}</h3>
        {mode==='tier'?<div className="legend-items">{Object.entries(TIERS).map(([t,c])=><span className="legend-item" key={t}><span className="color-box" style={{background:`rgb(${c})`}}/>{t}</span>)}</div>:<><div className={'legend-gradient '+(mode==='residual'?'difference':'temperature')}/><div className="legend-scale">{(mode==='residual'?['−12','0','+12']:['20','35','50','65']).map(x=><span key={x}>{x}</span>)}</div><p>{mode==='residual'?'Blue: synthetic cooler. Red: synthetic warmer. Outside ±12°C saturates.':'Fixed 20–65°C scale across cities and observed/synthetic layers; values outside saturate.'}</p></>}
        </div>
        <ValidationBadge validation={val}/>
        {!obsAvailable&&val&&<p className="evidence-note">No usable satellite cells are available for this city.</p>}
        <section className="cell-inspector"><h3><MapPin size={16}/> Cell inspection</h3>{selected?<><p className="cell-id">{selected.grid_id}</p><dl><dt>Synthetic LST</dt><dd>{formatNumber(selected.lst_mean)}°C</dd><dt>Observed LST</dt><dd>{selected.lst_satellite_c==null?'Not loaded / unavailable':formatNumber(selected.lst_satellite_c)+'°C'}</dd><dt>Difference</dt><dd>{selected.residual_c==null?'Unavailable':formatNumber(selected.residual_c)+'°C'}</dd><dt>Vegetation fraction (synthetic)</dt><dd>{formatNumber(selected.frac_vegetation==null?null:selected.frac_vegetation*100)}%</dd><dt>Relative tier</dt><dd>{selected.tier}</dd></dl></>:<p>Click a colored cell to inspect its temperature and evidence.</p>}</section>
      </aside>
    </div>
    {showLstInfo&&<LstExplainerModal onClose={()=>setShowLstInfo(false)}/>}
  </div>
}
