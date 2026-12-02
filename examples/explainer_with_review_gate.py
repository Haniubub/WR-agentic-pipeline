"""Run the four-phase pipeline, then put the result through a human review gate.

    python examples/explainer_with_review_gate.py
"""
import asyncio
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agentic_pipeline.orchestrator import MultiAgentOrchestrator  # noqa: E402
from agentic_pipeline.review.checkpoints import (  # noqa: E402
    ApprovalStatus, CheckpointType, HumanCheckpointManager, ReviewerRole)


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    # 1. Discover -> Define -> Develop -> Deliver
    result = await MultiAgentOrchestrator().generate_video({
        "topic": "Spotting phishing emails",
        "video_type": "explainer",
        "platform": "linkedin",
        "audience": "office staff",
    })
    video = result["video"]
    print(f"\nPipeline done: {len(video['scenes'])} scenes, "
          f"consistency {result['metadata']['consistency_score']:.2f}")

    # 2. Final approval needs two approvers (or an admin)
    gate = HumanCheckpointManager()
    gate.register_reviewer("lena", "Lena", ReviewerRole.APPROVER)
    gate.register_reviewer("tom", "Tom", ReviewerRole.APPROVER)
    request = await gate.create_checkpoint(
        CheckpointType.FINAL_APPROVAL, campaign_id="demo", phase="deliver",
        assets=[{"id": "video-1", "type": "video", "data": video}])

    await gate.submit_feedback(request.request_id, "lena", ApprovalStatus.APPROVED, "Clear message")
    await gate.submit_feedback(request.request_id, "tom", ApprovalStatus.APPROVED, "Ship it")

    decision = await gate.wait_for_checkpoint(request.request_id, timeout=5, poll_interval=0.05)
    print(f"Review gate: {decision.status.value} "
          f"({decision.data['decision']['approvals']} approvals)")


if __name__ == "__main__":
    asyncio.run(main())
