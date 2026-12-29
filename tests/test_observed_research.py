import unittest
import numpy as np
import pandas as pd
from pipeline.observed_quality import cell_features,cover_features,quality_mask
from models.train_observed import prepare,cohorts,evaluate
from models.validate_interventions import analyze, REQUIRED

class QualityTests(unittest.TestCase):
    def test_mask_all_bits_and_cloud_distance(self):
        dn=np.full(10,45000.);qa=np.array([0,1,2,4,8,16,32,128,0,0.])
        rad=np.zeros(10);rad[8]=16;st=np.full(10,100.);cd=np.full(10,200.);cd[9]=99.
        ok,*_=quality_mask(dn,qa,rad,st,cd,[np.full(10,15000.)]*4)
        self.assertEqual(ok.tolist(),[True,False,False,False,False,False,False,True,False,False])
    def test_coverage_and_thermal_uncertainty(self):
        dn=np.full((10,10),45000.);qa=np.zeros_like(dn);rad=qa.copy()
        st=np.full_like(dn,100);st[:4]=201;cd=np.full_like(dn,200)
        a=cell_features(dn,qa,rad,st,cd,*[np.full_like(dn,15000.)]*4)
        self.assertAlmostEqual(a["valid_fraction"][0,0],.6)
        self.assertAlmostEqual(a["lst_c"][0,0],45000*.00341802+149-273.15)
    def test_cover_fractions_exclude_invalid(self):
        a=np.full((30,30),10.);a[:10]=50;a[-10:]=0
        res=cover_features(a)
        self.assertAlmostEqual(res["cover_fraction"][0,0],2/3)
        self.assertAlmostEqual(res["tree"][0,0],.5)
        self.assertAlmostEqual(res["built"][0,0],.5)

def fixture():
    rows=[]
    for c,city in enumerate("abcd"):
        for year in (2024,2025):
            for season,month in (("winter",1),("pre_monsoon",4),("monsoon",8)):
                for j in range(40):
                    rows.append(dict(city=city,date=f"{year}-{month:02d}-15",year=year,season=season,
                        scene_id=f"{city}-{year}-{month}",cell_id=str(j),lst_c=20+c+month+j/10,
                        valid_fraction=.9,cover_fraction=1.,st_uncertainty_k=1.,latitude=20+c,
                        longitude=78+c,tree=j/100,built=.3,crop=.2,grass_shrub=.1,water=.1,bare=0,
                        ndvi=.4,ndbi=.1,mndwi=-.1))
    return pd.DataFrame(rows)
class TrainingTests(unittest.TestCase):
    def test_cohorts_no_leakage(self):
        df=prepare(fixture());folds=list(cohorts(df))
        self.assertEqual(len(folds),5)
        for protocol,city,train,test in folds:
            self.assertEqual(set(train.year),{2024});self.assertEqual(set(test.year),{2025})
            self.assertFalse(set(train.scene_id)&set(test.scene_id))
            if city!="all": self.assertFalse(set(train.city)&set(test.city))
    def test_invalid_quality_rejected(self):
        df=fixture();df.loc[0,"valid_fraction"]=.5
        with self.assertRaises(ValueError):prepare(df)
    def test_insufficient_years(self):
        with self.assertRaises(ValueError):list(cohorts(prepare(fixture().query("year==2024"))))
    def test_actual_training_on_fixture(self):
        # Test behavior only; fixture scores never published.
        r=evaluate(prepare(fixture()))
        self.assertEqual(r["summary"]["future_year_unseen_city"]["tested_rows"],480)
        self.assertIn("land_cover_optical",r["summary"]["future_year_seen_cities"]["pooled_metrics"])

def intervention_fixture():
    return pd.DataFrame([dict(project_id=f"p{i}",treated_site_id=f"t{i}",control_site_id=f"c{i}",
        intervention="trees",source_url="https://example.org/fixture",pre1_date="2024-01-01",pre2_date="2024-02-01",
        intervention_date="2024-03-01",post_date="2024-04-01",treated_pre1_c=30,treated_pre2_c=31,
        treated_post_c=29,control_pre1_c=30,control_pre2_c=31,control_post_c=32,predicted_delta_c=-3,
        outcome_type="land_surface_temperature_c",independent_of_training=True,matched_acquisition=True) for i in range(5)])
class InterventionTests(unittest.TestCase):
    def test_did(self):
        report=analyze(intervention_fixture());self.assertEqual(report["status"],"evaluated")
        self.assertEqual(report["mean_measured_did_c"],-3);self.assertEqual(report["prediction_error"]["rmse_c"],0)
    def test_empty_and_air_temperature_rejected(self):
        with self.assertRaises(ValueError):analyze(pd.DataFrame(columns=list(REQUIRED)))
        f=intervention_fixture();f.loc[0,"outcome_type"]="air_temperature_c"
        with self.assertRaises(ValueError):analyze(f)
    def test_pretrend_exclusion(self):
        f=intervention_fixture();f.loc[0,"treated_pre1_c"]=10
        self.assertEqual(analyze(f)["status"],"insufficient_independent_projects")
    def test_shared_sites_rejected(self):
        f=intervention_fixture();f.loc[0,"treated_site_id"]=f.loc[1,"treated_site_id"]
        with self.assertRaises(ValueError):analyze(f)
if __name__=="__main__":unittest.main()
