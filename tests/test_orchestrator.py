from agentic_pipeline.orchestrator import DiamondPhase, MultiAgentOrchestrator


async def test_pipeline_runs_all_four_phases():
    result = await MultiAgentOrchestrator().generate_video(
        {"topic": "Phishing awareness for small teams", "platform": "linkedin"})

    assert result["success"] is True
    assert result["metadata"]["phases_completed"] == 4
    assert {"timeline", "scenes", "audio_tracks"} <= set(result["video"])


async def test_history_follows_the_double_diamond_order():
    orchestrator = MultiAgentOrchestrator()
    await orchestrator.generate_video({"topic": "Password hygiene"})

    # The orchestrator agent plans the workflow first; the content agents then
    # run strictly in Double Diamond order.
    phases = [r.phase for r in orchestrator.results_history if r.agent_name != "Orchestrator"]
    order = [DiamondPhase.DISCOVER, DiamondPhase.DEFINE, DiamondPhase.DEVELOP, DiamondPhase.DELIVER]
    assert [order.index(p) for p in phases] == sorted(order.index(p) for p in phases)


async def test_consistency_score_is_a_probability():
    result = await MultiAgentOrchestrator().generate_video({"topic": "MFA rollout"})
    assert 0.0 <= result["metadata"]["consistency_score"] <= 1.0
