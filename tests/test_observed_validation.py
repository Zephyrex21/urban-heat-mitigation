import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from models.validate_observed import (
    BUFFER_M, BLOCK_M, FOLDS, evaluate_spatial, evaluate_transfer,
    read_observations, spatial_masks, predict_neighbors, verify_report, normalize_number,
)
from api.routers.evidence import report


class ObservedValidationTests(unittest.TestCase):
    def test_blocks_and_buffer_disjoint(self):
        xy = np.array([(x, y) for x in range(-6000, 6001, 500) for y in range(-6000, 6001, 500)])
        counts = np.zeros(len(xy), dtype=int)
        for fold in range(FOLDS):
            train, test = spatial_masks(xy, fold)
            counts += test
            self.assertFalse(np.any(train & test))
            self.assertGreaterEqual(cKDTree(xy[train]).query(xy[test])[0].min(), BUFFER_M)
            blocks = np.floor(xy/BLOCK_M).astype(int)
            self.assertFalse(set(map(tuple, blocks[train])) & set(map(tuple, blocks[test])))
        np.testing.assert_array_equal(counts, np.ones(len(xy)))

    def test_weighted_model_constant_and_no_test_target_input(self):
        train = np.array([[0.,0.],[0.,1000.],[1000.,0.]])
        prediction, _ = predict_neighbors(train, np.array([40.,40.,40.]), np.array([[2500.,0.]]))
        self.assertAlmostEqual(prediction["idw"][0], 40.)
        self.assertAlmostEqual(prediction["train_mean"][0], 40.)

    def test_sparse_scene_excluded(self):
        self.assertEqual(evaluate_spatial([("a",0.,0.,40.)],(0.,0.))["status"], "insufficient_observations")

    def test_transfer_does_not_use_held_out_target(self):
        cities = [{"city_id": str(i), "center":[70+i,20+i*.5], "date":"2026-04-01",
                   "observations":100,"observed_mean_c":30+i} for i in range(8)]
        original = evaluate_transfer(cities)["rows"][0]
        cities[0]["observed_mean_c"] = 99
        changed = evaluate_transfer(cities)["rows"][0]
        self.assertEqual(original["geo_date_idw_c"], changed["geo_date_idw_c"])
        self.assertEqual(original["train_mean_c"], changed["train_mean_c"])
        self.assertEqual(changed["training_cities"], 7)

    def test_cross_runtime_tie_rounding(self):
        self.assertEqual(normalize_number(32.0078125, 6), 32.007813)

    def test_parser_drops_invalid_observation(self):
        def feature(id, value):
            return {"properties":{"grid_id":id,"lst_satellite_c":value},"geometry":{"type":"Polygon","coordinates":[[[0,0],[1,0],[1,1],[0,1],[0,0]]]}}
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"data.json"
            p.write_text(json.dumps({"features":[feature("a",40),feature("b",None)]}))
            self.assertEqual(read_observations(p),[("a",.5,.5,40.)])

    def test_replay_detects_different_metrics(self):
        verify_report({"a":1.0},{"a":1.00000001})
        with self.assertRaises(ValueError): verify_report({"a":1.0},{"a":1.1})

    def test_committed_report_consistency(self):
        benchmark=report()["observed_validation"]
        self.assertEqual(benchmark["observations"], sum(c["observations"] for c in benchmark["cities"]))
        self.assertEqual(benchmark["spatial"]["tested_cells"],sum(c["spatial"]["tested_cells"] for c in benchmark["cities"]))
        self.assertEqual(benchmark["transfer"]["cities_tested"], len(benchmark["transfer"]["rows"]))
        for c in benchmark["cities"]:
            for f in c["spatial"].get("folds",[]):
                if f["status"]=="evaluated":
                    self.assertGreaterEqual(f["min_train_distance_m"],BUFFER_M-1e-8)

if __name__=="__main__": unittest.main()
