import { useState, useEffect, useCallback, useMemo } from 'react';
import DeckGL from '@deck.gl/react';
import { GeoJsonLayer } from '@deck.gl/layers';
import Map from 'react-map-gl/maplibre';
import { Info } from 'lucide-react';
import { Link } from 'react-router-dom';
import 'maplibre-gl/dist/maplibre-gl.css';
import { API_BASE } from '../api';
import { useTheme } from '../ThemeContext';
import LstExplainerModal from '../components/LstExplainerModal';
import './ScenarioView.css';
import CellCanvas,{supportsWebGL} from '../components/CellCanvas';
import { mergeSimulation, thermalColor, residualColor } from '../analysis';

const MAP_STYLE_DARK = 'https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json';
const MAP_STYLE_LIGHT = 'https://basemaps.cartocdn.com/gl/positron-gl-style/style.json';

const INTERVENTIONS = [
  { id: 'tree_cover', label: 'Tree Cover', icon: '🌳', maxImpact: 'High' },
  { id: 'cool_roofs', label: 'Cool Roofs', icon: '🏢', maxImpact: 'Medium' },
  { id: 'green_roofs', label: 'Green Roofs', icon: '🌿', maxImpact: 'Medium' },
  { id: 'water_bodies', label: 'Water Bodies', icon: '💧', maxImpact: 'Low' },
  { id: 'albedo_improvement', label: 'Albedo', icon: '⬜', maxImpact: 'High' }
];

const EMPTY_INTENSITIES = {
  tree_cover: 0, cool_roofs: 0, green_roofs: 0, water_bodies: 0, albedo_improvement: 0
};

export default function ScenarioView({ city, cityInfo }) {
  const { theme } = useTheme();
  const [webgl]=useState(supportsWebGL);
  const [showLstInfo, setShowLstInfo] = useState(false);
  const [gridData, setGridData] = useState(null);
  const [presets, setPresets] = useState([]);
  const [intensities, setIntensities] = useState(EMPTY_INTENSITIES);
  const [simulationResult, setSimulationResult] = useState(null);
  const [isSimulating, setIsSimulating] = useState(false);
  const [activePresetId, setActivePresetId] = useState(null);
  // Feedback for cases that previously failed silently: no sliders
  // moved, or the API call itself failing.
  const [statusMessage, setStatusMessage] = useState(null);
  const [targetMode,setTargetMode]=useState('hotspots');
  const [targetIds,setTargetIds]=useState([]);
  const [difference,setDifference]=useState(false);
  const [camera,setCamera]=useState({longitude:cityInfo?.center?.[0]||77.2,latitude:cityInfo?.center?.[1]||28.61,zoom:10,pitch:0,bearing:0});

  useEffect(() => {
    if (!city) return;

    // Fetch grid geometry
    fetch(`${API_BASE}/api/v1/grid?city=${city}`)
      .then(res => {if(!res.ok)throw Error("Request failed");return res.json()})
      .then(data => setGridData(data))
      .catch(err => {
        console.error('Failed to load grid', err);
        setStatusMessage({ type: 'error', text: 'Could not load the map for this city.' });
      });

    // Fetch presets
    fetch(`${API_BASE}/api/v1/scenarios/presets?city=${city}`)
      .then(res => {if(!res.ok)throw Error("Request failed");return res.json()})
      .then(data => setPresets(data))
      .catch(err => console.error('Failed to load presets', err));
  }, [city]);

  const handleSliderChange = (id, value) => {
    setIntensities(prev => ({ ...prev, [id]: parseFloat(value) }));
    setActivePresetId(null);
    setSimulationResult(null);
  };

  // Shared simulation runner — used by both the manual "Run Simulation"
  // button (current slider state) and preset buttons (a fixed
  // intervention set), so both paths behave identically and both
  // actually update the After map.
  const runInterventions = useCallback(async (interventionDict) => {
    const activeInterventions = Object.entries(interventionDict)
      .filter(([, intensity]) => intensity > 0)
      .map(([type, intensity]) => ({ type, intensity }));

    if (activeInterventions.length === 0) {
      // Previously this just silently did nothing, which looked
      // exactly like a broken button. Now it says so.
      setSimulationResult(null);
      setStatusMessage({ type: 'info', text: 'Move at least one slider above zero, or pick a preset, before running a simulation.' });
      return;
    }

    if(targetMode==='selected'&&!targetIds.length){setStatusMessage({type:'info',text:'Select at least one cell on the before map.'});return;}
    setSimulationResult(null);
    setIsSimulating(true);
    setStatusMessage(null);

    try {
      const res = await fetch(`${API_BASE}/api/v1/scenarios/simulate?city=${city}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ interventions: activeInterventions, ...(targetMode==='selected'?{target_cells:targetIds}:{}) })
      });

      if (res.ok) {
        const data = await res.json();
        setSimulationResult(data);
      } else {
        const errBody = await res.json().catch(() => ({}));
        setStatusMessage({ type: 'error', text: typeof errBody.detail==='string'?errBody.detail:'Simulation failed. Please try again.' });
      }
    } catch (err) {
      console.error(err);
      setStatusMessage({ type: 'error', text: 'Could not reach the server. Is the backend running?' });
    } finally {
      setIsSimulating(false);
    }
  }, [city,targetMode,targetIds]);

  const runSimulation = () => {
    setActivePresetId(null);
    runInterventions(intensities);
  };

  const loadPreset = (preset) => {
    const newIntensities = { ...EMPTY_INTENSITIES };
    Object.entries(preset.interventions).forEach(([k, v]) => {
      newIntensities[k] = v;
    });
    setIntensities(newIntensities);
    setActivePresetId(preset.scenario_id);

    if (Object.keys(preset.interventions).length === 0) {
      // The "Baseline" preset has no interventions by design.
      setSimulationResult(null);
      setStatusMessage({ type: 'info', text: 'Baseline has no interventions applied — this is the current, unmodified city.' });
      return;
    }

    // Run the preset's interventions through the live simulator so the
    // After map and the summary numbers are guaranteed consistent with
    // each other (previously, presets only showed static precomputed
    // stats and the After map never changed at all).
    runInterventions(preset.interventions);
  };

  const beforeGrid=useMemo(()=>mergeSimulation(gridData,simulationResult,'before'),[gridData,simulationResult]);
  const afterGrid=useMemo(()=>mergeSimulation(gridData,simulationResult,'after'),[gridData,simulationResult]);
  const selectCell=p=>{if(targetMode==='selected'&&!isSimulating){const id=p.grid_id;setTargetIds(ids=>ids.includes(id)?ids.filter(x=>x!==id):[...ids,id]);setSimulationResult(null)}};
  const beforeLayer=new GeoJsonLayer({id:'before-layer',data:beforeGrid,pickable:true,stroked:true,filled:true,
    getFillColor:d=>thermalColor(d.properties.lst_mean),opacity:.8,
    getLineColor:d=>targetIds.includes(d.properties.grid_id)?[20,150,240,255]:[40,40,40,40],
    lineWidthMinPixels:1,updateTriggers:{getLineColor:targetIds},
    onClick:info=>{if(info.object)selectCell(info.object.properties)}
  });
  const afterLayer=new GeoJsonLayer({id:'after-layer',data:afterGrid,pickable:true,stroked:false,filled:true,opacity:.8,
    getFillColor:d=>difference&&simulationResult?residualColor(d.properties.delta_t):thermalColor(d.properties.lst_mean),
    updateTriggers:{getFillColor:[difference,simulationResult]}
  });
  const tooltip=({object})=>object?{text:`${object.properties.grid_id}\nLST: ${object.properties.lst_mean?.toFixed(2)}°C${object.properties.delta_t!=null?`\nΔ: ${object.properties.delta_t.toFixed(2)}°C`:''}`}:null;
  const download=()=>{const u=URL.createObjectURL(new Blob([JSON.stringify({city,interventions:intensities,target_mode:targetMode,target_cells:targetMode==='selected'?targetIds:null,result:simulationResult},null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=u;a.download=city+'-scenario.json';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)};
  const hasActiveIntervention = Object.values(intensities).some(v => v > 0);

  return (
    <div className="page-container animate-fade-in">
      <div className="scenario-layout">

        {/* Left Panel: Builder */}
        <div className="builder-panel glass-panel">
          <div className="panel-header">
            <h2>Interventions</h2>
            <p>Hypothetical model sensitivity, not a causal cooling forecast.</p>
            <div className="scenario-evidence-notice">
              <strong>Field transfer not established</strong>
              <p>Measured pavement effects varied by location; the external benchmark did not support universal cooling predictions. Roof, tree and grid-scale estimates remain unvalidated.</p>
              <Link to="/evidence">Inspect the mitigation benchmark</Link>
            </div>
            <label className="scenario-target">Target cells<select disabled={isSimulating} value={targetMode} onChange={e=>{setTargetMode(e.target.value);setSimulationResult(null)}}><option value="hotspots">Model-baseline hotspots</option><option value="selected">Select on before map</option></select></label>
            {targetMode==='selected'&&<p>{targetIds.length} selected · click cells to toggle <button className="map-action" disabled={isSimulating} onClick={()=>{setTargetIds([]);setSimulationResult(null)}}>Clear</button></p>}
          </div>

          <div className="sliders-container">
            {INTERVENTIONS.map(inv => (
              <div key={inv.id} className="slider-group">
                <div className="slider-label">
                  <span className="icon">{inv.icon}</span>
                  <span className="name">{inv.label}</span>
                  <span className="value">{(intensities[inv.id] * 100).toFixed(0)}%</span>
                </div>
                <input
                  type="range"
                  min="0" max="1" step="0.05"
                  value={intensities[inv.id]}
                  disabled={isSimulating}
                  aria-label={inv.label}
                  onChange={(e) => handleSliderChange(inv.id, e.target.value)}
                  className="range-slider"
                />
              </div>
            ))}
          </div>

          <button
            className="btn-simulate"
            onClick={runSimulation}
            disabled={isSimulating || !hasActiveIntervention}
            title={!hasActiveIntervention ? 'Move at least one slider first' : undefined}
          >
            {isSimulating ? 'Simulating...' : '▶ Run Simulation'}
          </button>

          {statusMessage && (
            <div className={`status-message status-${statusMessage.type}`}>
              {statusMessage.text}
            </div>
          )}

          <div className="presets-section">
            <h3>Presets</h3>
            <div className="preset-buttons">
              {presets.map(p => (
                <button
                  key={p.scenario_id}
                  onClick={() => loadPreset(p)}
                  className={`btn-preset${activePresetId === p.scenario_id ? ' active' : ''}`}
                  disabled={isSimulating}
                >
                  {p.name}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Right Panel: Maps & Results */}
        <div className="results-panel">
          <div className="scenario-scale"><span>{difference?'Δ LST: blue cooling / red warming (−12 to +12°C)':'Shared absolute LST scale: 20°C to 65°C'}</span><div className={'legend-gradient '+(difference?'difference':'temperature')}/></div>
          <div className="split-maps">
            <div className="map-half">
              <div className="map-label">
                {simulationResult?'Model before':'Synthetic baseline'}
                <button
                  className="info-trigger"
                  onClick={() => setShowLstInfo(true)}
                  aria-label="What does LST mean?"
                >
                  <Info size={12} />
                </button>
              </div>
              {webgl?<DeckGL key={`before-${city}`} viewState={camera} onViewStateChange={({viewState})=>setCamera(viewState)} getTooltip={tooltip} controller={true} layers={[beforeLayer]}>
                <Map mapStyle={theme === 'light' ? MAP_STYLE_LIGHT : MAP_STYLE_DARK} />
              </DeckGL>:<CellCanvas data={beforeGrid} color={p=>thermalColor(p.lst_mean)} onCell={selectCell} highlightIds={targetIds}/>}
            </div>
            <div className="map-half">
              <div className="map-label">{simulationResult?(difference?'Change: after − before':'Model after'):'Await simulation'}</div>
              {webgl?<DeckGL key={`after-${city}`} viewState={camera} onViewStateChange={({viewState})=>setCamera(viewState)} getTooltip={tooltip} controller={true} layers={[afterLayer]}>
                <Map mapStyle={theme === 'light' ? MAP_STYLE_LIGHT : MAP_STYLE_DARK} />
              </DeckGL>:<CellCanvas data={afterGrid} color={p=>difference&&simulationResult?residualColor(p.delta_t):thermalColor(p.lst_mean)}/>}
            </div>
          </div>

          {simulationResult && simulationResult.summary && (
            <div className="results-summary glass-panel">
              <div className="result-metric"><button className="map-action" onClick={()=>setDifference(x=>!x)}>{difference?'Show LST':'Show Δ map'}</button><button className="map-action" onClick={download}>Export JSON</button></div>
              <div className="result-metric">
                <span className="metric-label">Mean Δ LST (targeted)</span>
                <span className="metric-value">{simulationResult.summary.mean_cooling_c.toFixed(2)}°C</span>
              </div>
              <div className="result-metric">
                <span className="metric-label">Hotspot Reduction</span>
                <span className="metric-value text-success">{simulationResult.summary.hotspot_reduction_pct.toFixed(1)}%</span>
              </div>
              <div className="result-metric">
                <span className="metric-label">Remaining Hotspots</span>
                <span className="metric-value">{simulationResult.summary.hotspots_after} cells</span>
              </div>
              <div className="result-metric">
                <span className="metric-label">Illustrative cost</span>
                <span className="metric-value text-warning">{simulationResult.summary.cost_estimate_m.toFixed(1)}M units</span>
              </div>
            </div>
          )}
        </div>

      </div>

      {showLstInfo && <LstExplainerModal onClose={() => setShowLstInfo(false)} />}
    </div>
  );
}
