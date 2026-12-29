import { ShieldCheck } from 'lucide-react';
import { formatNumber as fmt } from '../analysis';

const names={phoenix:'Phoenix',san_antonio:'San Antonio',pacoima:'Pacoima'};
const temp=v=>Number.isFinite(v)?`${v>0?'+':''}${fmt(v,2)}°C`:'—';
const rmse=v=>Number.isFinite(v)?`${fmt(v,2)}°C`:'—';
export default function FieldMitigation({report}){
 if(!report)return null;
 const internal=report.evaluations?.within_study_held_out_site;
 const external=report.evaluations?.frozen_phoenix_external;
 const albedo=report.albedo_diagnostic;
 return <section className="glass-panel evidence-section observed-benchmark">
  <h2><ShieldCheck size={21}/> Field-measured mitigation benchmark</h2>
  <p>Published treated-versus-uncoated pavement surface temperature contrasts. This independent evidence does not calibrate the synthetic grid model or establish a causal effect.</p>
  <div className="evidence-metrics">{[[report.studies,'Published studies'],[report.locations,'Sampled locations'],[report.site_periods,'Site-period contrasts'],[Object.values(report.evidence_by_study||{}).reduce((n,r)=>n+r.warming_site_periods,0),'Warming contrasts']].map(([v,l])=><div className="kpi-card" key={l}><span>{l}</span><strong>{v}</strong></div>)}</div>
  <div className="evidence-table"><table><thead><tr><th>Study</th><th>Locations</th><th>Contrasts</th><th>Mean treatment difference</th><th>Warming</th></tr></thead><tbody>{Object.entries(report.evidence_by_study||{}).map(([id,r])=><tr key={id}><td>{names[id]}</td><td>{r.locations}</td><td>{r.site_periods}</td><td>{temp(r.observed_mean_c)}</td><td>{r.warming_site_periods}</td></tr>)}</tbody></table></div>
  <h3>Held-out evaluation · RMSE (lower is better)</h3>
  <p>Model uses only time of day; entire locations are withheld. External results train on Phoenix and hold out the other studies.</p>
  <div className="evidence-table"><table><thead><tr><th>Test cohort</th><th>No effect</th><th>Training mean</th><th>Time of day</th></tr></thead><tbody>{[[ 'Within-study · held-out locations',internal?.pooled],...Object.entries(external?.by_study||{}).map(([id,r])=>[`External · ${names[id]}`,r])].map(([label,r])=><tr key={label}><td>{label}</td><td>{rmse(r?.no_effect?.rmse_c)}</td><td>{rmse(r?.training_mean?.rmse_c)}</td><td>{rmse(r?.time_of_day?.rmse_c)}</td></tr>)}</tbody></table></div>
  <p className="benchmark-limit"><strong>{report.transfer_gate?.passed?'External comparison passed in studied contexts only':'Transfer gate failed — abstain from external quantitative forecasts'}</strong>. Products, climate, measurement methods and time windows differ. No Indian city or pixel-scale prediction is validated by these results.</p>
  {albedo&&<details><summary>Albedo-aware diagnostic · three sites, six daytime contrasts</summary><p>Post-hoc energy-balance sensitivity, using measured site albedo from a separate campaign and assumed solar forcing/conductance. No causal or calibrated prediction claim.</p><div className="evidence-table"><table><thead><tr><th>Method</th><th>RMSE</th></tr></thead><tbody><tr><td>No effect</td><td>{rmse(albedo.no_effect.rmse_c)}</td></tr><tr><td>Fixed physics (assumption-based)</td><td>{rmse(albedo.fixed_physics.rmse_c)}</td></tr><tr><td>Held-out site fit</td><td>{rmse(albedo.heldout_site_fit.rmse_c)}</td></tr></tbody></table></div><p>All 27 forcing/conductance assumptions reported; RMSE range {rmse(albedo.sensitivity_rmse_range_c[0])}–{rmse(albedo.sensitivity_rmse_range_c[1])}. Not a confidence interval.</p></details>}
  <details><summary>Field data by local period and study</summary><div className="evidence-table"><table><thead><tr><th>Study</th><th>Period</th><th>Mean</th><th>Observed range</th></tr></thead><tbody>{(report.profiles||[]).map(r=><tr key={r.study+r.period}><td>{names[r.study]}</td><td>{r.period}</td><td>{temp(r.mean_c)}</td><td>{temp(r.min_c)} to {temp(r.max_c)}</td></tr>)}</tbody></table></div></details>
  <p>Pacoima published example: {temp(report.pacoima_did_context?.mean_c)} mean surface difference-of-differences over six correlated street segments; a separate observational outcome, not included as a target in this benchmark.</p>
  <a href="https://github.com/Zephyrex21/urban-heat-mitigation/blob/main/docs/FIELD_MITIGATION.md" target="_blank" rel="noreferrer">Source tables, benchmark design and limitations ↗</a>
 </section>
}
