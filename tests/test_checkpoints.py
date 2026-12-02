import pytest

from agentic_pipeline.review.checkpoints import (
    ApprovalStatus, CheckpointStatus, CheckpointType, HumanCheckpointManager, ReviewerRole)


def _manager():
    m = HumanCheckpointManager()
    m.register_reviewer("alice", "Alice", ReviewerRole.APPROVER)
    m.register_reviewer("bob", "Bob", ReviewerRole.APPROVER)
    m.register_reviewer("vera", "Vera", ReviewerRole.VIEWER)
    m.register_reviewer("root", "Root", ReviewerRole.ADMIN)
    return m


async def _concept(m):
    # CONCEPT_APPROVAL needs two approvers
    return await m.create_checkpoint(CheckpointType.CONCEPT_APPROVAL, campaign_id="c1", phase="define")


async def test_two_approvals_complete_a_concept_review():
    m = _manager()
    req = await _concept(m)
    await m.submit_feedback(req.request_id, "alice", ApprovalStatus.APPROVED)
    await m.submit_feedback(req.request_id, "bob", ApprovalStatus.APPROVED)

    response = await m.wait_for_checkpoint(req.request_id, timeout=1, poll_interval=0.01)
    assert response.status == CheckpointStatus.APPROVED
    assert response.data["decision"]["approvals"] == 2


async def test_one_reviewer_cannot_reach_the_quorum_alone():
    m = _manager()
    req = await _concept(m)
    await m.submit_feedback(req.request_id, "alice", ApprovalStatus.APPROVED)
    await m.submit_feedback(req.request_id, "alice", ApprovalStatus.APPROVED)

    response = await m.wait_for_checkpoint(req.request_id, timeout=0.05, poll_interval=0.01)
    assert response.status == CheckpointStatus.TIMEOUT


async def test_unregistered_reviewer_is_refused():
    m = _manager()
    req = await _concept(m)
    with pytest.raises(PermissionError):
        await m.submit_feedback(req.request_id, "mallory", ApprovalStatus.APPROVED)


async def test_viewer_role_cannot_vote():
    m = _manager()
    req = await _concept(m)
    with pytest.raises(PermissionError):
        await m.submit_feedback(req.request_id, "vera", ApprovalStatus.APPROVED)


async def test_admin_rejection_stops_the_request_immediately():
    m = _manager()
    req = await _concept(m)
    await m.submit_feedback(req.request_id, "alice", ApprovalStatus.APPROVED)
    await m.submit_feedback(req.request_id, "root", ApprovalStatus.REJECTED)

    response = await m.wait_for_checkpoint(req.request_id, timeout=1, poll_interval=0.01)
    assert response.status == CheckpointStatus.REJECTED


async def test_escalated_request_can_only_be_decided_by_an_admin():
    m = _manager()
    req = await _concept(m)
    await m.escalate_request(req.request_id, "legal question", "alice")
    with pytest.raises(PermissionError):
        await m.submit_feedback(req.request_id, "bob", ApprovalStatus.APPROVED)
    await m.submit_feedback(req.request_id, "root", ApprovalStatus.REJECTED)
    response = await m.wait_for_checkpoint(req.request_id, timeout=1, poll_interval=0.01)
    assert response.status == CheckpointStatus.REJECTED


async def test_unknown_request_fails_closed():
    m = _manager()
    with pytest.raises(KeyError):
        await m.wait_for_checkpoint("does-not-exist", timeout=0.05, poll_interval=0.01)


async def test_pending_is_not_a_vote():
    m = _manager()
    req = await _concept(m)
    with pytest.raises(ValueError):
        await m.submit_feedback(req.request_id, "alice", ApprovalStatus.PENDING)
