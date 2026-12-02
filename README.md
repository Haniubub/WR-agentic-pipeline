# agentic-pipeline

**A four-phase multi-agent content pipeline with human-in-the-loop review gates.**

This code is extracted from a larger private system I built in 2025 for generating marketing and video content with cooperating agents. This repository contains the orchestration and review layers. The generation backends (LLMs, image and video models, research tools) are not included: the agents here produce structured plans – scripts, scene lists, asset specs, timelines – and take real backends as injected dependencies, e.g. `ResearchAgent(rag_system=...)` or `ScriptWriterAgent(prompt_engine=...)`.

No external dependencies, Python 3.10+.

## What's inside

| Module | What it does |
|---|---|
| `orchestrator.py` | Runs the agents through the Double Diamond: **Discover** (plan the workflow, research), **Define** (script), **Develop** (visuals, audio, overlays), **Deliver** (timeline, scenes, render settings). Each agent scores its consistency with earlier results; a script below 0.8 is re-run with consistency hints. |
| `review/checkpoints.py` | Typed human checkpoints – brief review, concept approval, creative review, final approval, emergency stop – each with its own rules: quorum, allowed reviewer roles, deadline, optional auto-approval. Escalation to admins, revision requests consolidated across reviewers, completion callbacks, metrics. |
| `review/iterative.py` | Review rounds: a human approves, rejects or asks for another iteration. The feedback is applied before the next round (for example, rejected concepts are removed), up to a per-type iteration limit. Works in memory or with Redis and WebSocket notifications. |
| `review/validation.py` | Automated checks before a human sees an asset: technical (resolution, file size, format, colour space), brand (logo, colours, typography, tone), platform (aspect ratio, text coverage, safe zones) and legal (copyright, disclaimers, age rating), with fix suggestions and a feedback record. |

## Hardened during extraction

The review layer decides what gets published, so it has to fail closed. While extracting it I found and fixed these problems in my original code:

- **Votes were impossible.** `ApprovalStatus` only defined `PENDING`, so every vote crashed.
- **Anyone could vote.** Unregistered reviewer ids were accepted as reviewers. Now only registered reviewers with a role allowed for the checkpoint type may vote; viewers never; escalated requests only admins.
- **One person could fill a two-person quorum** by voting twice. Now each reviewer has one vote, and a new vote replaces the old one.
- **Silence meant approval.** An iterative checkpoint without a human decision was auto-approved, and waiting on an unknown checkpoint returned a mock approval. Now a missing decision is a rejection (configurable), an unknown checkpoint raises, and an undecided one returns `TIMEOUT`.
- **Decisions only arrived through Redis.** Without Redis, a human approval never reached the waiting checkpoint. It now works in memory too.

Each fix is covered by a test. The 12 new tests all fail against the original code, which is preserved unchanged in the first commit.

## Quick start

```bash
pip install -e ".[dev]"
pytest                                          # 17 tests
python examples/explainer_with_review_gate.py   # pipeline + two-person final approval
```

## Example

```python
from agentic_pipeline.orchestrator import MultiAgentOrchestrator
from agentic_pipeline.review.checkpoints import (
    ApprovalStatus, CheckpointType, HumanCheckpointManager, ReviewerRole)

result = await MultiAgentOrchestrator().generate_video(
    {"topic": "Spotting phishing emails", "platform": "linkedin"})

gate = HumanCheckpointManager()
gate.register_reviewer("lena", "Lena", ReviewerRole.APPROVER)
gate.register_reviewer("tom", "Tom", ReviewerRole.APPROVER)

request = await gate.create_checkpoint(CheckpointType.FINAL_APPROVAL, campaign_id="demo",
                                       assets=[{"id": "video-1", "type": "video", "data": result["video"]}])
await gate.submit_feedback(request.request_id, "lena", ApprovalStatus.APPROVED)
await gate.submit_feedback(request.request_id, "tom", ApprovalStatus.APPROVED)

decision = await gate.wait_for_checkpoint(request.request_id, timeout=300)
print(decision.status)   # CheckpointStatus.APPROVED
```

## Project structure

```
src/agentic_pipeline/
  orchestrator.py        Double Diamond multi-agent orchestrator
  review/
    checkpoints.py       human checkpoints with roles, quorum and escalation
    iterative.py         iterative review rounds with feedback
    validation.py        automated asset validation
examples/                runnable end-to-end example
tests/                   pytest
```

## License

All rights reserved, see [LICENSE](LICENSE).
