import { FlaskConical, ShieldCheck } from 'lucide-react';
import { formatNumber as fmt } from '../analysis';

const models=[['season_mean','Training seasonal mean'],['geography_date','Location + season'],['land_cover','+ WorldCover'],['land_cover_optical','+ Landsat optical indices']];
const cohorts=[['future_year_seen_cities','Held-out year · known cities'],['future_year_unseen_city','Held-out year · unseen cities']];

export default function ResearchValidation({supervised,intervention}){
 const ready=supervised?.status==='evaluated'&&supervised.summary;
 const measured=intervention?.status==='evaluated';
 return <section className="glass-panel evidence-section observed-benchmark">
  <h2><FlaskConical size={21}/> Multi-date real-data research</h2>
  <p>Supervised LST estimation from quality-screened Landsat and independent ESA WorldCover features. Separate from synthetic scenario predictions.</p>
  {ready?<><div className="evidence-metrics">
   {[[supervised.data_rows.toLocaleString('en-IN'),'Quality-screened cell dates'],[supervised.scene_count,'City-scenes'],[supervised.cities.length,'Acquired cities'],[supervised.years.join('–'),'Acquisition years']].map(([v,l])=><div className="kpi-card" key={l}><span>{l}</span><strong>{v}</strong></div>)}
  </div><div className="benchmark-comparison">{cohorts.map(([id,label])=>{const cohort=supervised.summary[id];if(!cohort)return null;const max=Math.max(...models.map(([k])=>cohort.pooled_metrics[k]?.rmse_c??0),1);return <div key={id}><h3>{label}</h3><p>{cohort.tested_rows.toLocaleString('en-IN')} scored cell dates · {cohort.cities} cities · {cohort.scenes} scenes</p>{models.map(([k,name])=><div className="benchmark-bar-row" key={k}><span>{name}</span><div className="benchmark-track"><div style={{width:`${100*(cohort.pooled_metrics[k]?.rmse_c??0)/max}%`}}/></div><strong>{fmt(cohort.pooled_metrics[k]?.rmse_c,2)}°C</strong></div>)}<details><summary>Seasonal errors</summary><div className="evidence-table"><table><thead><tr><th>Season</th><th>Cells</th><th>Baseline RMSE</th><th>Full model RMSE</th></tr></thead><tbody>{Object.entries(cohort.by_season||{}).map(([s,v])=><tr key={s}><td>{s.replaceAll('_',' ')}</td><td>{v.rows}</td><td>{fmt(v.metrics?.season_mean?.rmse_c,2)}</td><td>{fmt(v.metrics?.land_cover_optical?.rmse_c,2)}</td></tr>)}</tbody></table></div></details></div>})}</div><p className="benchmark-limit"><strong>Scope:</strong> {supervised.scope} Selected clear scenes do not represent all weather. The optical inputs must be available on the target scene; this is not a forecast. If a season is absent from the table, no eligible test evidence was available.</p></>:<p className="benchmark-limit"><strong>Awaiting verified execution.</strong> The acquisition, quality controls and held-out training protocol are implemented. No supervised accuracy is reported until real observations have been acquired and evaluated.</p>}
  <h3><ShieldCheck size={18}/> Independent mitigation validation</h3>
  {measured?<><p>{intervention.projects_eligible} independent projects · mean matched measured change {fmt(intervention.mean_measured_did_c,2)}°C · prediction RMSE {fmt(intervention.prediction_error?.rmse_c,2)}°C.</p><p>{intervention.scope}</p></>:<p className="benchmark-limit"><strong>Confirmatory intervention validation not yet available.</strong> Treatment/control sites, at least two pre-intervention acquisitions, a post-intervention acquisition and independently documented interventions are required. See the public intervention pilot below for exploratory evidence. Simulated cooling remains hypothetical.</p>}
  <a href="https://github.com/Zephyrex21/urban-heat-mitigation/blob/main/docs/OBSERVED_RESEARCH.md" target="_blank" rel="noreferrer">Inspect acquisition and validation protocol ↗</a>
 </section>
}
