import json
import unittest
import numpy as np
from models.field_mitigation import ROOT, load_evidence, report, assess, fold, albedo_diagnostic

class FieldTests(unittest.TestCase):
    def test_source_coverage_and_units(self):
        frame,_=load_evidence()
        self.assertEqual(len(frame),42)
        self.assertEqual(len(frame[["study","site"]].drop_duplicates()),15)
        x=frame[(frame.site=="Grant Ave.")&(frame.period=="noon")].iloc[0]
        self.assertAlmostEqual(x.delta_c,7.2)
        self.assertEqual(int((frame.delta_c>0).sum()),8)

    def test_no_site_leakage_and_frozen_external(self):
        frame,_=load_evidence()
        a,b=assess(frame)
        self.assertEqual(len(a),36);self.assertEqual(len(b),30)
        self.assertEqual(set(b.study),{"san_antonio","pacoima"})
        with self.assertRaises(ValueError): fold(frame,frame)
        changed=frame.copy()
        changed.loc[changed.study!="phoenix","delta_c"]+=10
        _,after=assess(changed)
        np.testing.assert_allclose(b.predicted_c,after.predicted_c)

    def test_abstention_and_outcomes(self):
        result=report()
        self.assertFalse(result["transfer_gate"]["passed"])
        self.assertFalse(result["synthetic_scenario_validated"])
        self.assertEqual(result["pacoima_did_context"]["segments"],6)
        self.assertEqual(result["evaluations"]["frozen_phoenix_external"]["rows"],30)
        self.assertGreater(result["evaluations"]["frozen_phoenix_external"]["pooled"]["time_of_day"]["rmse_c"],
                           result["evaluations"]["frozen_phoenix_external"]["pooled"]["no_effect"]["rmse_c"])

    def test_scenario_response_disclaims_validation(self):
        from api.schemas import ScenarioEvidence
        evidence=ScenarioEvidence(transfer_status="benchmark_failed_external_transfer")
        self.assertFalse(evidence.field_validated)
        self.assertFalse(evidence.external_prediction_allowed)
        self.assertIn("synthetic",evidence.model_scope)

    def test_albedo_sign_and_full_sweep(self):
        frame,_=load_evidence()
        r=albedo_diagnostic(ROOT,frame)
        self.assertEqual(len(r["sensitivity_cases"]),27)
        for row in r["predictions"]:
            self.assertEqual(np.sign(row["reference_prediction_c"]),-np.sign(row["delta_albedo"]))
        self.assertLess(r["fixed_physics"]["rmse_c"],r["no_effect"]["rmse_c"])
