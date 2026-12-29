import unittest
from unittest.mock import patch
import numpy as np
import pandas as pd
from api.routers.evidence import join_observations, summarize, report
from api.routers.grid import get_grid
from fastapi import HTTPException
from models.simulate import apply_intervention, simulate_scenario
from models.train_hotspot import spatial_cv_split

class EvidenceTests(unittest.TestCase):
    def test_matched_cells_and_signed_residual(self):
        def f(id, **p): return {"type":"Feature","properties":{"grid_id":id,**p},"geometry":None}
        grid={"features":[f("a",lst_mean=40),f("b",lst_mean=33),f("c",lst_mean=35)]}
        obs={"features":[f("a",lst_satellite_c=35),f("b",lst_satellite_c=None),f("c",lst_satellite_c=float("nan"))]}
        r=join_observations(grid,obs)
        self.assertEqual(len(r["features"]),1)
        self.assertEqual(r["features"][0]["properties"]["residual_c"],5)
    def test_unweighted_city_averages_ignore_missing(self):
        r=summarize([{"metrics":{"rmse_c":4,"correlation":-.2}},{"metrics":{"rmse_c":8,"correlation":.2}},{"metrics":None}])
        self.assertEqual(r["mean_city_rmse_c"],6)
        self.assertEqual(r["mean_city_correlation"],0)
        self.assertEqual(r["cities_with_comparison"],2)
    def test_committed_report(self):
        r=report()
        self.assertGreater(r["summary"]["cities_with_comparison"],0)
        self.assertEqual(len(r["cities"]),r["summary"]["cities"])
    def test_invalid_bbox(self):
        with patch("api.routers.grid.load_grid",return_value={"features":[]}):
            for bbox in ("x,1,2,3","1,2,3","nan,0,4,5","4,0,1,5"):
                with self.assertRaises(HTTPException) as cm: get_grid("new_delhi",None,bbox)
                self.assertEqual(cm.exception.status_code,422)

class ScenarioTests(unittest.TestCase):
    def setUp(self):
        self.df=pd.DataFrame({"grid_id":["a","b"],"tier":["high","high"],
            "frac_vegetation":[.2,.3],"frac_impervious":[.5,.4],"frac_bare_soil":[.2,.2],"frac_water":[.1,.1],
            "ndvi_mean":[.2,.3],"ndbi_mean":[.1,.2],"tree_canopy_frac":[.1,.2],"park_area_frac":[.1,.1],
            "veg_imperv_ratio":[.3922,.7317],"green_deficit":[.7,.6],"solar_radiation":[300.,300.],"cooling_potential":[240.,210.]})
    def test_empty_noop(self):
        pd.testing.assert_frame_equal(apply_intervention(self.df,"tree_cover",1,[]),self.df)
    def test_zero_noop(self):
        pd.testing.assert_frame_equal(apply_intervention(self.df,"cool_roofs",0,["a"]),self.df)
    def test_land_cover_transfer_and_dependencies(self):
        a=apply_intervention(self.df,"tree_cover",1,["a"])
        cols=["frac_vegetation","frac_impervious","frac_bare_soil","frac_water"]
        self.assertAlmostEqual(a.loc[0,cols].sum(),self.df.loc[0,cols].sum())
        self.assertAlmostEqual(a.loc[0,"veg_imperv_ratio"],a.loc[0,"frac_vegetation"]/(a.loc[0,"frac_impervious"]+.01),places=4)
        self.assertAlmostEqual(a.loc[0,"cooling_potential"],(1-a.loc[0,"frac_vegetation"])*a.loc[0,"solar_radiation"])
        pd.testing.assert_series_equal(a.iloc[1],self.df.iloc[1])
    def test_negative_index_not_clipped_to_zero(self):
        self.df.loc[0,"ndbi_mean"]=-.2
        result=apply_intervention(self.df,"cool_roofs",1,["a"])
        self.assertAlmostEqual(result.loc[0,"ndbi_mean"],-.32)
    def test_invalid_intensity(self):
        for v in [-1,2,float("nan")]:
            with self.assertRaises(ValueError): apply_intervention(self.df,"tree_cover",v,["a"])
    def test_no_target_prediction_delta(self):
        class Scaler:
            def transform(self,x): return x.to_numpy()
        class Model:
            def predict(self,x): return x[:,0]*20
        with patch("models.simulate.load_model_and_data",return_value=(Model(),Scaler(),self.df,["frac_vegetation"])):
            r=simulate_scenario("test",{"tree_cover":1},[])
            self.assertEqual(r["summary"]["cells_modified"],0)
            self.assertEqual(r["summary"]["mean_cooling_c"],0)
            self.assertTrue(all(c["delta_t"]==0 for c in r["cell_results"]))
            with self.assertRaises(ValueError): simulate_scenario("test",{"tree_cover":1},["unknown"])
    def test_warming_is_not_cost_efficient_cooling(self):
        class Scaler:
            def transform(self,x): return x.to_numpy()
        class Model:
            def predict(self,x): return x[:,0]*20
        with patch("models.simulate.load_model_and_data",return_value=(Model(),Scaler(),self.df,["frac_vegetation"])):
            r=simulate_scenario("test",{"tree_cover":1},["a"])
            self.assertGreater(r["summary"]["mean_cooling_c"],0)
            self.assertEqual(r["summary"]["cost_efficiency_c_per_m"],0)
    def test_entire_cities_held_out(self):
        df=pd.DataFrame({"city_id":list("AABBCCDD")})
        folds=spatial_cv_split(df,3)
        seen=[]
        for train,test in folds:
            self.assertFalse(set(df.iloc[train].city_id)&set(df.iloc[test].city_id))
            seen+=list(test)
        self.assertEqual(sorted(seen),list(range(len(df))))

if __name__=="__main__": unittest.main()
