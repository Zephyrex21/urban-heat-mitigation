import { formatNumber as fmt } from '../analysis';
import { FlaskConical, MapPin } from 'lucide-react';

export default function ObservedBenchmark({benchmark}){
 if(!benchmark)return null;
 const {spatial,transfer,parameters:p}=benchmark;
 const idw=spatial.metrics.idw,base=spatial.metrics.train_mean,geo=transfer.metrics.geo_date_idw,transferBase=transfer.metrics.train_mean;
 const improvement=100*(1-idw.pooled_rmse_c/base.pooled_rmse_c);
 return <section className="glass-panel evidence-section observed-benchmark">
  <h2><FlaskConical size={21}/> Observed-data benchmark</h2>
  <p>Separate models evaluated on archived Landsat surface temperatures, not generated XGBoost targets.</p>
  <div className="evidence-metrics">
   {[[`${benchmark.observations.toLocaleString('en-IN')} cells`,'Actual satellite observations'],[fmt(idw.pooled_rmse_c,2)+'°C','Buffered interpolation RMSE'],[fmt(improvement,1)+'%','RMSE reduction vs training mean'],[fmt(geo.rmse_c,2)+'°C','Held-out city mean RMSE']].map(([value,label])=><div className="kpi-card" key={label}><span>{label}</span><strong>{value}</strong></div>)}
  </div>
  <div className="benchmark-comparison">
   <div><h3>Same-scene spatial holdout</h3><p>{spatial.tested_cells.toLocaleString('en-IN')} held-out cells · {spatial.cities_tested} cities · {p.folds} folds · {p.block_m/1000} km blocks · ≥{p.buffer_m/1000} km nearest training-cell separation.</p>
    {[['Training mean',base.pooled_rmse_c],['Nearest observation',spatial.metrics.nearest.pooled_rmse_c],['Inverse-distance model',idw.pooled_rmse_c]].map(([label,value])=><div className="benchmark-bar-row" key={label}><span>{label}</span><div className="benchmark-track"><div style={{width:`${100*value/Math.max(base.pooled_rmse_c,spatial.metrics.nearest.pooled_rmse_c,idw.pooled_rmse_c)}%`}}/></div><strong>{fmt(value,2)}°C</strong></div>)}
    <p>Lower is better. This estimates held-out cells given other observations from the same scene.</p>
   </div>
   <div><h3><MapPin size={16}/> Leave-one-city-out transfer</h3><p>{transfer.cities_tested} held-out cities. Predict the city scene's observed mean from other cities' observed means, coordinates and dates.</p>
    {[['Other-city mean',transferBase.rmse_c],['Geography + date IDW',geo.rmse_c]].map(([label,value])=><div className="benchmark-bar-row" key={label}><span>{label}</span><div className="benchmark-track"><div style={{width:`${100*value/Math.max(transferBase.rmse_c,geo.rmse_c)}%`}}/></div><strong>{fmt(value,2)}°C</strong></div>)}
    <p>City means, not cell-level prediction. This is a more difficult transfer task; it does not prove accuracy in future scenes.</p>
   </div>
  </div>
  <details><summary>Per-city spatial results and exclusions</summary><div className="evidence-table"><table><thead><tr><th>City</th><th>Valid observations</th><th>Held-out cells</th><th>Mean baseline RMSE</th><th>IDW RMSE</th><th>IDW MAE</th><th>Spatial status</th></tr></thead><tbody>{benchmark.cities.map(c=><tr key={c.city_id}><td>{c.city}</td><td>{c.observations.toLocaleString('en-IN')}</td><td>{c.spatial.tested_cells.toLocaleString('en-IN')}</td><td>{fmt(c.spatial.metrics?.train_mean?.rmse_c,2)}</td><td>{fmt(c.spatial.metrics?.idw?.rmse_c,2)}</td><td>{fmt(c.spatial.metrics?.idw?.mae_c,2)}</td><td>{c.spatial.status.replaceAll('_',' ')}</td></tr>)}</tbody></table></div></details>
  <details><summary>Per-city transfer results</summary><div className="evidence-table"><table><thead><tr><th>Held-out city</th><th>Observed mean °C</th><th>Other-city mean °C</th><th>Geo-date IDW °C</th><th>Training cities</th></tr></thead><tbody>{transfer.rows.map(c=><tr key={c.city_id}><td>{benchmark.cities.find(x=>x.city_id===c.city_id)?.city||c.city_id}</td><td>{fmt(c.observed_mean_c,2)}</td><td>{fmt(c.train_mean_c,2)}</td><td>{fmt(c.geo_date_idw_c,2)}</td><td>{c.training_cities}</td></tr>)}</tbody></table></div></details>
  <p className="benchmark-limit"><strong>Scope:</strong> {benchmark.scope} {benchmark.quality_limits} Mumbai and Guwahati do not meet the minimum-coverage sample requirement.</p>
  <a href="https://github.com/Zephyrex21/urban-heat-mitigation/blob/main/docs/RESEARCH.md" target="_blank" rel="noreferrer">Reproduce the protocol ↗</a>
 </section>
}
