import { Microscope } from 'lucide-react';
import { formatNumber as fmt } from '../analysis';

const names={baansera:'Baansera · Delhi',bopal:'Bopal Ecology Park · Ahmedabad',scissortail:'Scissortail Park · Oklahoma City',westside:'Westside Park · Atlanta',gavia:'La Gavia · Madrid'};
const temp=v=>Number.isFinite(v)?`${v>0?'+':''}${fmt(v,2)}°C`:'—';

export default function InterventionPilot({pilot,scenarios}){
 if(!pilot)return null;
 const rows=pilot.results||[];
 return <section className="glass-panel evidence-section observed-benchmark intervention-pilot">
  <h2><Microscope size={20}/> Public cooling intervention pilot</h2>
  <p>Historical satellite observations at documented parks and matched nearby control candidates. Negative differences indicate relative surface cooling, not proven intervention causality.</p>
  <div className="evidence-metrics">{[[pilot.sites_screened,'Documented sites'],[pilot.accepted_scenes,'Quality-screened scenes'],[pilot.records.toLocaleString('en-IN'),'Cell-date observations'],[pilot.exploratory_sites,'Eligible exploratory comparisons']].map(([value,label])=><div className="kpi-card" key={label}><span>{label}</span><strong>{value}</strong></div>)}</div>
  <div className="evidence-table"><table><thead><tr><th>Project</th><th>Scenes</th><th>Evidence status</th><th>Relative LST change</th><th>Pretrend check</th></tr></thead><tbody>
   {rows.map(row=><tr key={row.site}><td>{names[row.site]||row.site}</td><td>{row.accepted_scenes??0}</td><td>{row.status==='exploratory'?'Exploratory estimate':row.status==='pretrend_failed'?'Pretrend failed':'Insufficient data'}</td><td>{temp(row.did_c)}</td><td>{temp(row.pretrend_placebo_c)}</td></tr>)}
  </tbody></table></div>
  {rows.filter(row=>Array.isArray(row.years)).map(row=><details key={row.site}><summary>{names[row.site]||row.site} · annual observations and sensitivity</summary>
   <div className="evidence-table"><table><thead><tr><th>Scene date</th><th>Project sample</th><th>Matched controls</th><th>Gap</th></tr></thead><tbody>{row.years.map((year,i)=><tr key={year}><td>{row.scene_dates?.[i]||year}</td><td>{fmt(row.treated_lst_c[i],2)}°C</td><td>{fmt(row.control_lst_c[i],2)}°C</td><td>{temp(row.treated_lst_c[i]-row.control_lst_c[i])}</td></tr>)}</tbody></table></div>
   <p>{row.complete_controls?.length??0} fixed controls with complete observations. Leave-one-control sensitivity: {temp(row.leave_one_control_range_c?.[0])} to {temp(row.leave_one_control_range_c?.[1])} (not a confidence interval).</p>
  </details>)}
  {scenarios&&<><h3>Existing model · illustrative tree-cover scenarios</h3><p>These are independent synthetic model dose sweeps, not calibrated predictions of the real interventions. A 500 m modeled cell and 150 m observation are not equivalent.</p>
   <div className="evidence-table"><table><thead><tr><th>Project</th><th>25% intensity</th><th>50% intensity</th><th>100% intensity</th></tr></thead><tbody>{(scenarios.results||[]).filter(r=>r.status==='illustrative_only').map(row=><tr key={row.site}><td>{names[row.site]||row.site}</td>{(row.dose_sweep||[]).map(d=><td key={d.intensity}>{temp(d.predicted_delta_c)}</td>)}</tr>)}</tbody></table></div></>}
  <p className="benchmark-limit"><strong>Exploratory only.</strong> Treatment boundaries, dose and untreated status of controls are not independently established. Surface temperature is not air temperature; this pilot does not validate synthetic scenario accuracy.</p>
  <a href="https://github.com/Zephyrex21/urban-heat-mitigation/blob/main/docs/INTERVENTION_PILOT.md" target="_blank" rel="noreferrer">Methods, source records and reproducibility ↗</a>
 </section>
}
