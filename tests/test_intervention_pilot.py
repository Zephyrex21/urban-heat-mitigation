import numpy as np
import pandas as pd
import unittest
from models.research_intervention_pilot import assess, CENTER

def sample():
    years=[2018,2019,2023,2024]
    cells=[(10,10),(4,10),(10,4),(16,10),(10,16),(4,4),(16,16),(4,16),(16,4)]
    rows=[]
    for y in years:
        for x,z in cells:
            treated=(x,z)==(10,10)
            rows.append(dict(year=y,x=x,y=z,cell_id=f"{z}:{x}",lst_c=30+(y>=2023)*2-(y>=2023)*3*treated,
                ndvi=.3,ndbi=.1,mndwi=-.2,date=f"{y}-04-04"))
    site={"id":"fixture","pre":years[:2],"post":years[2:],"risk":"test"}
    return site,pd.DataFrame(rows)

class InterventionPilotTests(unittest.TestCase):
    def test_recovers_known_did(self):
        site,frame=sample();r=assess(site,frame)
        self.assertEqual(r["status"],"exploratory")
        self.assertAlmostEqual(r["did_c"],-3)
        self.assertAlmostEqual(r["pretrend_placebo_c"],0)
        np.testing.assert_allclose(r["leave_one_control_range_c"],[-3,-3])
        self.assertTrue(r["prediction_status"].startswith("not_comparable"))

    def test_pretrend_failure(self):
        site,frame=sample()
        frame.loc[(frame.cell_id==CENTER)&(frame.year==2019),"lst_c"]+=3
        self.assertEqual(assess(site,frame)["status"],"pretrend_failed")

    def test_no_replacement_on_missing_post(self):
        site,frame=sample()
        old=assess(site,frame)["matched_controls_fixed"]
        keep=~((frame.year==2024)&(frame.cell_id.isin(old[:5])))
        result=assess(site,frame[keep])
        self.assertEqual(result["matched_controls_fixed"],old)
        self.assertEqual(result["status"],"insufficient")

    def test_missing_period_and_duplicates(self):
        site,frame=sample()
        self.assertEqual(assess(site,frame[frame.year!=2024])["status"],"insufficient")
        with self.assertRaises(ValueError):assess(site,pd.concat([frame,frame]))
