"""
Cooling scenario simulation endpoint.
"""

import json
from fastapi import APIRouter, HTTPException, Depends

from api.schemas import ScenarioRequest, ScenarioResponse, PresetScenario
from pipeline.config import city_presets_file, MODEL_DIR
from api.deps import get_city_id

router = APIRouter(prefix="/api/v1/scenarios", tags=["scenarios"])


@router.post("/simulate", response_model=ScenarioResponse)
def simulate_scenario(request: ScenarioRequest, city_id: str = Depends(get_city_id)):
    """
    Simulate a custom cooling intervention scenario for one city.
    """
    try:
        from models.simulate import simulate_scenario as run_simulation

        interventions = {i.type: i.intensity for i in request.interventions}
        if len(interventions) != len(request.interventions):
            raise ValueError("Duplicate intervention types")

        # Run simulation
        result = run_simulation(
            city_id=city_id,
            interventions=interventions,
            target_cells=request.target_cells,
        )

        evidence_path=MODEL_DIR / "field_mitigation.json"
        result["evidence"]={"transfer_status":"not_established"}
        if evidence_path.exists():
            benchmark=json.loads(evidence_path.read_text())
            result["evidence"]["transfer_status"]="benchmark_passed_in_studied_context_only" if benchmark.get("transfer_gate",{}).get("passed") else "benchmark_failed_external_transfer"
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail="Simulation could not be completed") from e


@router.get("/presets", response_model=list[PresetScenario])
async def get_presets(city_id: str = Depends(get_city_id)):
    """
    Returns list of pre-computed scenario summaries for one city.
    """
    presets_file = city_presets_file(city_id)
    if not presets_file.exists():
        return []

    with open(presets_file) as f:
        return json.load(f)
