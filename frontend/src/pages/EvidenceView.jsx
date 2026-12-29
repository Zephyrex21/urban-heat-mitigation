import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { API_BASE } from '../api';
import { formatNumber as fmt } from '../analysis';
import { Satellite, AlertTriangle, Download } from 'lucide-react';
import './EvidenceView.css';
import ObservedBenchmark from '../components/ObservedBenchmark';
import ResearchValidation from '../components/ResearchValidation';
import InterventionPilot from '../components/InterventionPilot';
import FieldMitigation from '../components/FieldMitigation';
const avg=a=>a?.length?a.reduce((s,x)=>s+x,0)/a.length:null;
export default function EvidenceView(){
 const [report,setReport]=useState(null),[error,setError]=useState(''),[attempt,setAttempt]=useState(0);
 useEffect(()=>{const c=new AbortController();fetch(API_BASE+'/api/v1/evidence/report',{signal:c.signal}).then(r=>{if(!r.ok)throw Error('Evidence service unavailable');return r.json()}).then(setReport).catch(e=>{if(!c.signal.aborted)setError(e.message)});return()=>c.abort()},[attempt]);
 function download(){const b=new Blob([JSON.stringify(report,null,2)],{type:'application/json'});const u=URL.createObjectURL(b);const a=document.createElement('a');a.href=u;a.download='urban-heat-evidence.json';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)}
 const s=report?.summary,cv=report?.synthetic_cv_folds;
 return <main className="evidence-page"><header className="heat-header"><div><p className="section-kicker">Research & reproducibility</p><h1>Evidence Lab</h1><p>Separate experimental model performance from real-world observations.</p></div>{report&&<button className="map-action" onClick={download}><Download size={16}/> Export evidence</button>}</header>
 <section className="evidence-alert"><AlertTriangle size={22}/><div><h3>Research prototype, not an operational heat warning system</h3><p>Urban morphology and baseline LST are generated. Archived satellite scenes independently reveal where those estimates disagree. Scenario changes are model sensitivity experiments, not proven cooling effects.</p></div></section>
 {error?<section className="glass-panel evidence-section"><p>{error}</p><button className="map-action" onClick={()=>{setError('');setAttempt(a=>a+1)}}>Retry</button></section>:!report?<p>Loading archived evidence…</p>:<>
 <div className="evidence-metrics">{[['Cities with paired evidence',s.cities_with_comparison+' / '+s.cities],['Mean city RMSE',fmt(s.mean_city_rmse_c,2)+'°C'],['Mean city MAE',fmt(s.mean_city_mae_c,2)+'°C'],['Mean spatial correlation',fmt(s.mean_city_correlation,3)]].map(([l,v])=><div className="glass-panel evidence-stat" key={l}><span>{l}</span><strong>{v}</strong></div>)}</div>
 <ObservedBenchmark benchmark={report.observed_validation}/>
 <ResearchValidation supervised={report.observed_supervised} intervention={report.intervention_validation}/>
 <InterventionPilot pilot={report.intervention_pilot} scenarios={report.intervention_scenarios}/>
 <FieldMitigation report={report.field_mitigation}/>
 <section className="glass-panel evidence-section"><h2><Satellite size={20}/> Satellite comparison</h2><p>{report.comparison_scope} Missing values mean no usable comparison; they are not treated as zero error.</p><div className="evidence-table"><table><thead><tr><th>City</th><th>Scene date (UTC)</th><th>Coverage</th><th>RMSE °C</th><th>MAE °C</th><th>Correlation</th></tr></thead><tbody>{report.cities.map(c=><tr key={c.city_id}><td>{c.city}</td><td>{c.scene_datetime?.slice(0,10)||'—'}</td><td>{c.coverage_pct==null?'—':fmt(c.coverage_pct)+'%'}</td><td>{fmt(c.metrics?.rmse_c,2)}</td><td>{fmt(c.metrics?.mae_c,2)}</td><td>{fmt(c.metrics?.correlation,3)}</td></tr>)}</tbody></table></div></section>
 <section className="glass-panel evidence-section"><h2>Historical synthetic cross-validation</h2><p>{report.cv_scope} The preprocessing implementation has been corrected for future training; these committed scores have not been regenerated.</p><div className="evidence-metrics">{[['Fold mean RMSE',fmt(avg(cv.rmse),3)+'°C'],['Fold mean MAE',fmt(avg(cv.mae),3)+'°C'],['Fold mean R²',fmt(avg(cv.r2),3)]].map(([l,v])=><div className="kpi-card" key={l}><span>{l}</span><strong>{v}</strong></div>)}</div><p>The real-data research protocol above is separate from historical synthetic evaluation.</p><Link to="/">Explore spatial disagreement →</Link></section></>}
 </main>
}
