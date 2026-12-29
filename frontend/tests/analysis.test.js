import test from 'node:test';
import assert from 'node:assert/strict';
import {thermalColor,residualColor,mergeSimulation,formatNumber} from '../src/analysis.js';
test('fixed temperature scale clamps endpoints and handles missing',()=>{
 assert.deepEqual(thermalColor(20),thermalColor(-10));
 assert.deepEqual(thermalColor(65),thermalColor(90));
 assert.notDeepEqual(thermalColor(20),thermalColor(65));
 assert.equal(formatNumber(null),'—');
});
test('residual direction and zero',()=>{
 assert.deepEqual(residualColor(0),[241,241,235]);
 assert.ok(residualColor(-12)[2]>residualColor(-12)[0]);
 assert.ok(residualColor(12)[0]>residualColor(12)[2]);
});
test('before and after map use the exact same model baseline',()=>{
 const grid={features:[{properties:{grid_id:'a',lst_mean:55,tier:'high'}}]};
 const result={cell_results:[{grid_id:'a',lst_before:45,lst_after:42,tier_before:'high',tier_after:'moderate',delta_t:-3}]};
 assert.equal(mergeSimulation(grid,result,'before').features[0].properties.lst_mean,45);
 assert.equal(mergeSimulation(grid,result,'after').features[0].properties.lst_mean,42);
 assert.equal(grid.features[0].properties.lst_mean,55);
});
