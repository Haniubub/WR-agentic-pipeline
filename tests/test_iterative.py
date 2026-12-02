import asyncio

from agentic_pipeline.review.iterative import CheckpointDecision, IterativeCheckpointSystem


async def _decide_when_pending(system, action, *args):
    while not system.get_pending_checkpoints():
        await asyncio.sleep(0.005)
    checkpoint_id = system.get_pending_checkpoints()[0]
    await action(checkpoint_id, *args)
    return checkpoint_id


async def test_timeout_fails_closed():
    system = IterativeCheckpointSystem(poll_interval=0.01)
    system.checkpoint_config["research_review"]["timeout"] = 0.05
    result = await system.create_iterative_checkpoint("c1", "research_review", {"sources": []})
    assert result["decision"] == CheckpointDecision.REJECT.value
    assert result["auto_approved"] is False


async def test_human_approval_works_without_redis():
    system = IterativeCheckpointSystem(poll_interval=0.01)
    task = asyncio.create_task(
        system.create_iterative_checkpoint("c1", "research_review", {"sources": ["a"]}))
    await _decide_when_pending(system, system.approve_checkpoint, {"note": "looks good"})
    result = await task
    assert result["decision"] == CheckpointDecision.APPROVE.value
    assert result["auto_approved"] is False


async def test_iteration_request_starts_a_second_round_with_feedback():
    system = IterativeCheckpointSystem(poll_interval=0.01)
    task = asyncio.create_task(system.create_iterative_checkpoint(
        "c1", "concept_review", {"concepts": [{"id": "x"}, {"id": "y"}]}))
    await _decide_when_pending(system, system.request_iteration, {"rejected_concepts": ["x"]})

    # second round: the rejected concept is gone, then approve
    while "c1_concept_review_2" not in system.get_pending_checkpoints():
        await asyncio.sleep(0.005)
    second = system.active_checkpoints["c1_concept_review_2"]
    assert [c["id"] for c in second["data"]["concepts"]] == ["y"]
    await system.approve_checkpoint("c1_concept_review_2")

    result = await task
    assert result["iteration"] == 2
    assert result["decision"] == CheckpointDecision.APPROVE.value


async def test_explicit_rejection():
    system = IterativeCheckpointSystem(poll_interval=0.01)
    task = asyncio.create_task(system.create_iterative_checkpoint("c2", "asset_review", {"assets": []}))
    await _decide_when_pending(system, system.reject_checkpoint, {"reason": "off brand"})
    result = await task
    assert result["decision"] == CheckpointDecision.REJECT.value
