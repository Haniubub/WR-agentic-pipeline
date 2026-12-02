from agentic_pipeline.review.validation import ValidationLoop, ValidationStage


def _asset(**specs):
    base = {"width": 1080, "height": 1080, "file_size_mb": 2, "format": "png"}
    base.update(specs)
    return {"id": "a1", "type": "image", "specs": base}


async def _technical(asset):
    report = await ValidationLoop().validate_asset(asset, stages=[ValidationStage.TECHNICAL], auto_fix=False)
    return {r.rule_id: r.status.value for r in report["stages"]["technical"]["results"]}


async def test_resolution_below_minimum_fails():
    statuses = await _technical(_asset(width=640, height=480))
    assert statuses["tech_001"] == "failed"


async def test_valid_asset_passes_resolution_and_size():
    statuses = await _technical(_asset())
    assert statuses["tech_001"] == "passed"
    assert statuses["tech_002"] == "passed"
