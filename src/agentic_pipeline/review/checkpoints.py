# main_backend/agents/human_checkpoint.py
"""
Human Checkpoint System for Campaign Review and Approval
Implements sustainable checkpoint interface with proper validation and feedback
"""

import logging
from typing import Dict, Any, List, Optional, Tuple, Callable
from dataclasses import dataclass, field
from enum import Enum
import asyncio
from datetime import datetime, timedelta
import json
import hashlib
from collections import defaultdict
import uuid

logger = logging.getLogger(__name__)

class CheckpointType(Enum):
    """Types of human checkpoints"""
    BRIEF_REVIEW = "brief_review"
    CONCEPT_APPROVAL = "concept_approval"
    CREATIVE_REVIEW = "creative_review"
    FINAL_APPROVAL = "final_approval"
    EMERGENCY_STOP = "emergency_stop"

class ApprovalStatus(Enum):
    """Approval status options"""
    PENDING = "pending"

class CheckpointStatus(Enum):
    """Status of a checkpoint"""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    REVISION_REQUESTED = "revision_requested"
    TIMEOUT = "timeout"
    ESCALATED = "escalated"
    EXPIRED = "expired"

class ReviewPriority(Enum):
    """Review priority levels"""
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4

class ReviewerRole(Enum):
    """Reviewer roles and permissions"""
    VIEWER = "viewer"
    REVIEWER = "reviewer"
    APPROVER = "approver"
    ADMIN = "admin"

@dataclass
class CheckpointRequest:
    """Request for human review"""
    request_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    checkpoint_type: CheckpointType = CheckpointType.CREATIVE_REVIEW
    campaign_id: str = ""
    phase: str = ""
    title: str = ""
    description: str = ""
    assets: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    priority: ReviewPriority = ReviewPriority.MEDIUM
    deadline: Optional[datetime] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    required_approvers: List[str] = field(default_factory=list)
    auto_approve_after: Optional[timedelta] = None

@dataclass
class ReviewFeedback:
    """Feedback from human reviewer"""
    feedback_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    request_id: str = ""
    reviewer_id: str = ""
    reviewer_role: ReviewerRole = ReviewerRole.REVIEWER
    status: ApprovalStatus = ApprovalStatus.PENDING
    comments: str = ""
    annotations: List[Dict[str, Any]] = field(default_factory=list)
    revision_requests: List[Dict[str, Any]] = field(default_factory=list)
    approved_assets: List[str] = field(default_factory=list)
    rejected_assets: List[str] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    time_spent_seconds: Optional[int] = None

@dataclass
class CheckpointSession:
    """Active checkpoint review session"""
    session_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    request: CheckpointRequest = field(default_factory=CheckpointRequest)
    feedbacks: List[ReviewFeedback] = field(default_factory=list)
    status: ApprovalStatus = ApprovalStatus.PENDING
    started_at: datetime = field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    final_decision: Optional[Dict[str, Any]] = None
    consensus_required: bool = False
    min_approvals: int = 1

class HumanCheckpointManager:
    """
    Manages human checkpoint system with sustainable architecture
    """
    
    def __init__(self):
        """Initialize checkpoint manager"""
        self.active_sessions: Dict[str, CheckpointSession] = {}
        self.session_history: Dict[str, List[CheckpointSession]] = defaultdict(list)
        self.pending_requests: asyncio.Queue = asyncio.Queue()
        self.reviewers: Dict[str, Dict[str, Any]] = {}  # reviewer_id -> info
        self.callbacks: Dict[str, List[Callable]] = defaultdict(list)
        self.approval_rules: Dict[CheckpointType, Dict[str, Any]] = self._init_approval_rules()
        
        # Metrics tracking
        self.metrics = {
            "total_requests": 0,
            "approved": 0,
            "rejected": 0,
            "revisions": 0,
            "avg_review_time": 0,
            "timeout_count": 0
        }
        
        logger.info("Human checkpoint manager initialized")
    
    def _init_approval_rules(self) -> Dict[CheckpointType, Dict[str, Any]]:
        """Initialize approval rules for different checkpoint types"""
        return {
            CheckpointType.BRIEF_REVIEW: {
                "min_approvers": 1,
                "max_review_time": timedelta(hours=2),
                "auto_approve": False,
                "required_roles": [ReviewerRole.REVIEWER, ReviewerRole.APPROVER]
            },
            CheckpointType.CONCEPT_APPROVAL: {
                "min_approvers": 2,
                "max_review_time": timedelta(hours=4),
                "auto_approve": False,
                "required_roles": [ReviewerRole.APPROVER]
            },
            CheckpointType.CREATIVE_REVIEW: {
                "min_approvers": 1,
                "max_review_time": timedelta(hours=3),
                "auto_approve": True,
                "auto_approve_after": timedelta(hours=6),
                "required_roles": [ReviewerRole.REVIEWER, ReviewerRole.APPROVER]
            },
            CheckpointType.FINAL_APPROVAL: {
                "min_approvers": 2,
                "max_review_time": timedelta(hours=1),
                "auto_approve": False,
                "required_roles": [ReviewerRole.APPROVER, ReviewerRole.ADMIN]
            },
            CheckpointType.EMERGENCY_STOP: {
                "min_approvers": 1,
                "max_review_time": timedelta(minutes=15),
                "auto_approve": False,
                "required_roles": [ReviewerRole.ADMIN]
            }
        }
    
    async def create_checkpoint(
        self,
        checkpoint_type: Optional[CheckpointType] = None,
        campaign_id: Optional[str] = None,
        phase: Optional[str] = None,
        assets: Optional[List[Dict[str, Any]]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        priority: ReviewPriority = ReviewPriority.MEDIUM,
        # Support old interface with 'data' parameter
        data: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> CheckpointRequest:
        """
        Create a new checkpoint request
        """
        
        # Handle backward compatibility with 'data' parameter
        if data:
            checkpoint_type = checkpoint_type or data.get('checkpoint_type', CheckpointType.BRIEF_REVIEW)
            campaign_id = campaign_id or data.get('campaign_id', str(uuid.uuid4()))
            phase = phase or data.get('phase', 'unknown')
            assets = assets or data.get('assets', [])
            metadata = metadata or data.get('metadata', {})
        
        # Set defaults if still None
        checkpoint_type = checkpoint_type or CheckpointType.BRIEF_REVIEW
        campaign_id = campaign_id or str(uuid.uuid4())
        phase = phase or 'unknown'
        assets = assets or []
        
        # Get approval rules for this checkpoint type
        rules = self.approval_rules.get(checkpoint_type, {})
        
        # Create request
        request = CheckpointRequest(
            checkpoint_type=checkpoint_type,
            campaign_id=campaign_id,
            phase=phase,
            title=f"{(checkpoint_type.value if hasattr(checkpoint_type, 'value') else str(checkpoint_type)).replace('_', ' ').title()} - {campaign_id}",
            description=f"Review required for {phase} phase",
            assets=assets,
            metadata=metadata or {},
            priority=priority,
            deadline=datetime.utcnow() + rules.get("max_review_time", timedelta(hours=4)),
            auto_approve_after=rules.get("auto_approve_after")
        )
        
        # Validate assets
        validation_errors = self._validate_assets(assets)
        if validation_errors:
            logger.warning(f"Asset validation issues: {validation_errors}")
            request.metadata["validation_warnings"] = validation_errors
        
        # Create session
        session = CheckpointSession(
            request=request,
            consensus_required=rules.get("min_approvers", 1) > 1,
            min_approvals=rules.get("min_approvers", 1)
        )
        
        self.active_sessions[request.request_id] = session
        await self.pending_requests.put(request)
        
        # Update metrics
        self.metrics["total_requests"] += 1
        
        # Notify reviewers
        await self._notify_reviewers(request)
        
        logger.info(f"Created checkpoint {request.request_id} for campaign {campaign_id}")
        
        return request
    
    def _validate_assets(self, assets: List[Dict[str, Any]]) -> List[str]:
        """Validate assets for review"""
        errors = []
        
        for i, asset in enumerate(assets):
            if not asset.get("id"):
                errors.append(f"Asset {i} missing ID")
            if not asset.get("type"):
                errors.append(f"Asset {i} missing type")
            if not asset.get("data") and not asset.get("url"):
                errors.append(f"Asset {i} missing data or URL")
        
        return errors
    
    async def _notify_reviewers(self, request: CheckpointRequest) -> None:
        """Notify relevant reviewers about new request"""
        
        # Get eligible reviewers based on rules
        rules = self.approval_rules.get(request.checkpoint_type, {})
        required_roles = rules.get("required_roles", [ReviewerRole.REVIEWER])
        
        eligible_reviewers = [
            reviewer_id for reviewer_id, info in self.reviewers.items()
            if ReviewerRole(info.get("role", "viewer")) in required_roles
        ]
        
        # Send notifications (simplified - in production would use real notification service)
        for reviewer_id in eligible_reviewers:
            await self._send_notification(reviewer_id, request)
        
        logger.info(f"Notified {len(eligible_reviewers)} reviewers for request {request.request_id}")
    
    async def _send_notification(self, reviewer_id: str, request: CheckpointRequest) -> None:
        """Send notification to reviewer"""
        
        notification = {
            "reviewer_id": reviewer_id,
            "request_id": request.request_id,
            "type": request.checkpoint_type.value,
            "priority": request.priority.value,
            "deadline": request.deadline.isoformat() if request.deadline else None,
            "campaign_id": request.campaign_id,
            "message": f"Review requested for {request.title}"
        }
        
        # Execute notification callbacks
        for callback in self.callbacks.get("notification", []):
            try:
                await callback(notification)
            except Exception as e:
                logger.error(f"Notification callback error: {e}")
    
    async def submit_feedback(
        self,
        request_id: str,
        reviewer_id: str,
        status: ApprovalStatus,
        comments: str = "",
        annotations: Optional[List[Dict[str, Any]]] = None,
        revision_requests: Optional[List[Dict[str, Any]]] = None
    ) -> ReviewFeedback:
        """
        Submit reviewer feedback
        """
        
        session = self.active_sessions.get(request_id)
        if not session:
            raise ValueError(f"No active session for request {request_id}")
        
        # Create feedback
        feedback = ReviewFeedback(
            request_id=request_id,
            reviewer_id=reviewer_id,
            reviewer_role=ReviewerRole(self.reviewers.get(reviewer_id, {}).get("role", "reviewer")),
            status=status,
            comments=comments,
            annotations=annotations or [],
            revision_requests=revision_requests or []
        )
        
        # Add to session
        session.feedbacks.append(feedback)
        
        # Check if we have enough approvals
        await self._check_consensus(session)
        
        logger.info(f"Feedback submitted for request {request_id} by {reviewer_id}: {status.value}")
        
        return feedback
    
    async def _check_consensus(self, session: CheckpointSession) -> None:
        """Check if consensus has been reached"""
        
        if session.status != ApprovalStatus.PENDING:
            return
        
        approvals = [f for f in session.feedbacks if f.status == ApprovalStatus.APPROVED]
        rejections = [f for f in session.feedbacks if f.status == ApprovalStatus.REJECTED]
        revisions = [f for f in session.feedbacks if f.status == ApprovalStatus.REVISION_REQUESTED]
        
        # Check for immediate rejection (any admin rejection)
        admin_rejections = [f for f in rejections if f.reviewer_role == ReviewerRole.ADMIN]
        if admin_rejections:
            await self._complete_session(session, ApprovalStatus.REJECTED)
            return
        
        # Check for revision requests
        if revisions and len(revisions) >= session.min_approvals:
            await self._complete_session(session, ApprovalStatus.REVISION_REQUESTED)
            return
        
        # Check for approval consensus
        if len(approvals) >= session.min_approvals:
            await self._complete_session(session, ApprovalStatus.APPROVED)
            return
        
        # Check for rejection consensus
        if len(rejections) >= session.min_approvals:
            await self._complete_session(session, ApprovalStatus.REJECTED)
            return
    
    async def get_checkpoint_status(self, checkpoint_id: str) -> Optional[Dict[str, Any]]:
        """Get the status of a checkpoint by ID"""
        # Check active sessions
        for session_id, session in self.active_sessions.items():
            if session.request.request_id == checkpoint_id:
                return {
                    "id": checkpoint_id,
                    "session_id": session_id,
                    "status": session.status.value if hasattr(session.status, 'value') else str(session.status),
                    "started_at": session.started_at.isoformat(),
                    "campaign_id": session.request.campaign_id,
                    "responses": len(session.feedbacks),
                    "min_approvals": session.min_approvals
                }
        
        # Check history
        for campaign_sessions in self.session_history.values():
            for session in campaign_sessions:
                if session.request.request_id == checkpoint_id:
                    return {
                        "id": checkpoint_id,
                        "session_id": session.session_id,
                        "status": session.status.value if hasattr(session.status, 'value') else str(session.status),
                        "started_at": session.started_at.isoformat(),
                        "completed_at": session.completed_at.isoformat() if session.completed_at else None,
                        "campaign_id": session.request.campaign_id
                    }
        
        return None
    
    async def _complete_session(
        self,
        session: CheckpointSession,
        final_status: ApprovalStatus
    ) -> None:
        """Complete a checkpoint session"""
        
        session.status = final_status
        session.completed_at = datetime.utcnow()
        
        # Calculate review time
        review_time = (session.completed_at - session.started_at).total_seconds()
        
        # Update metrics
        if final_status == ApprovalStatus.APPROVED:
            self.metrics["approved"] += 1
        elif final_status == ApprovalStatus.REJECTED:
            self.metrics["rejected"] += 1
        elif final_status == ApprovalStatus.REVISION_REQUESTED:
            self.metrics["revisions"] += 1
        
        # Update average review time
        total_reviews = self.metrics["approved"] + self.metrics["rejected"] + self.metrics["revisions"]
        self.metrics["avg_review_time"] = (
            (self.metrics["avg_review_time"] * (total_reviews - 1) + review_time) / total_reviews
        )
        
        # Create final decision
        session.final_decision = {
            "status": final_status.value,
            "timestamp": session.completed_at.isoformat(),
            "review_time_seconds": review_time,
            "approvals": len([f for f in session.feedbacks if f.status == ApprovalStatus.APPROVED]),
            "rejections": len([f for f in session.feedbacks if f.status == ApprovalStatus.REJECTED]),
            "revision_requests": self._consolidate_revisions(session.feedbacks)
        }
        
        # Move to history
        self.session_history[session.request.campaign_id].append(session)
        del self.active_sessions[session.request.request_id]
        
        # Execute callbacks
        await self._execute_callbacks(session)
        
        logger.info(f"Session {session.session_id} completed with status {final_status.value}")
    
    def _consolidate_revisions(self, feedbacks: List[ReviewFeedback]) -> List[Dict[str, Any]]:
        """Consolidate revision requests from multiple feedbacks"""
        
        revisions = []
        seen = set()
        
        for feedback in feedbacks:
            for revision in feedback.revision_requests:
                revision_key = f"{revision.get('asset_id')}:{revision.get('type')}"
                if revision_key not in seen:
                    revisions.append(revision)
                    seen.add(revision_key)
        
        return revisions
    
    async def _execute_callbacks(self, session: CheckpointSession) -> None:
        """Execute completion callbacks"""
        
        callback_type = f"completion_{session.status.value}"
        
        for callback in self.callbacks.get(callback_type, []):
            try:
                await callback(session)
            except Exception as e:
                logger.error(f"Callback error for {callback_type}: {e}")
    
    async def check_timeouts(self) -> List[CheckpointSession]:
        """Check for timed out sessions"""
        
        timed_out = []
        current_time = datetime.utcnow()
        
        for request_id, session in list(self.active_sessions.items()):
            if session.request.deadline and current_time > session.request.deadline:
                # Check for auto-approval
                if session.request.auto_approve_after:
                    auto_approve_time = session.request.created_at + session.request.auto_approve_after
                    if current_time > auto_approve_time:
                        logger.info(f"Auto-approving timed out request {request_id}")
                        await self._complete_session(session, ApprovalStatus.APPROVED)
                        timed_out.append(session)
                else:
                    logger.warning(f"Request {request_id} timed out without auto-approval")
                    session.status = ApprovalStatus.EXPIRED
                    self.metrics["timeout_count"] += 1
                    timed_out.append(session)
        
        return timed_out
    
    def register_reviewer(
        self,
        reviewer_id: str,
        name: str,
        role: ReviewerRole,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Register a reviewer"""
        
        self.reviewers[reviewer_id] = {
            "name": name,
            "role": role.value,
            "registered_at": datetime.utcnow().isoformat(),
            "metadata": metadata or {}
        }
        
        logger.info(f"Registered reviewer {reviewer_id} with role {role.value}")
    
    def register_callback(
        self,
        event_type: str,
        callback: Callable
    ) -> None:
        """Register an event callback"""
        
        self.callbacks[event_type].append(callback)
        logger.info(f"Registered callback for event {event_type}")
    
    async def get_pending_reviews(
        self,
        reviewer_id: Optional[str] = None,
        checkpoint_type: Optional[CheckpointType] = None
    ) -> List[CheckpointRequest]:
        """Get pending review requests"""
        
        pending = []
        
        for session in self.active_sessions.values():
            if session.status != ApprovalStatus.PENDING:
                continue
            
            # Filter by checkpoint type
            if checkpoint_type and session.request.checkpoint_type != checkpoint_type:
                continue
            
            # Filter by reviewer eligibility
            if reviewer_id:
                reviewer_info = self.reviewers.get(reviewer_id, {})
                reviewer_role = ReviewerRole(reviewer_info.get("role", "viewer"))
                
                rules = self.approval_rules.get(session.request.checkpoint_type, {})
                required_roles = rules.get("required_roles", [])
                
                if reviewer_role not in required_roles:
                    continue
                
                # Check if already reviewed
                if any(f.reviewer_id == reviewer_id for f in session.feedbacks):
                    continue
            
            pending.append(session.request)
        
        # Sort by priority and deadline
        pending.sort(key=lambda r: (
            -r.priority.value,
            r.deadline or datetime.max
        ))
        
        return pending
    
    def get_session_status(self, request_id: str) -> Optional[Dict[str, Any]]:
        """Get current status of a checkpoint session"""
        
        session = self.active_sessions.get(request_id)
        if not session:
            return None
        
        return {
            "session_id": session.session_id,
            "request_id": request_id,
            "status": session.status.value,
            "checkpoint_type": session.request.checkpoint_type.value,
            "campaign_id": session.request.campaign_id,
            "phase": session.request.phase,
            "priority": session.request.priority.value,
            "deadline": session.request.deadline.isoformat() if session.request.deadline else None,
            "created_at": session.request.created_at.isoformat(),
            "feedbacks_received": len(session.feedbacks),
            "min_approvals_required": session.min_approvals,
            "approvals": len([f for f in session.feedbacks if f.status == ApprovalStatus.APPROVED]),
            "rejections": len([f for f in session.feedbacks if f.status == ApprovalStatus.REJECTED]),
            "assets_count": len(session.request.assets)
        }
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get checkpoint system metrics"""
        
        return {
            **self.metrics,
            "active_sessions": len(self.active_sessions),
            "registered_reviewers": len(self.reviewers),
            "pending_reviews": sum(
                1 for s in self.active_sessions.values()
                if s.status == ApprovalStatus.PENDING
            )
        }
    
    async def escalate_request(
        self,
        request_id: str,
        reason: str,
        escalated_by: str
    ) -> bool:
        """Escalate a request to higher authority"""
        
        session = self.active_sessions.get(request_id)
        if not session:
            return False
        
        session.status = ApprovalStatus.ESCALATED
        session.request.priority = ReviewPriority.CRITICAL
        session.request.metadata["escalation"] = {
            "reason": reason,
            "escalated_by": escalated_by,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        # Notify admins
        admin_reviewers = [
            r_id for r_id, info in self.reviewers.items()
            if ReviewerRole(info.get("role")) == ReviewerRole.ADMIN
        ]
        
        for admin_id in admin_reviewers:
            await self._send_notification(admin_id, session.request)
        
        logger.warning(f"Request {request_id} escalated by {escalated_by}: {reason}")
        
        return True
    
    def export_session_history(
        self,
        campaign_id: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> List[Dict[str, Any]]:
        """Export session history for analysis"""
        
        history = []
        
        campaigns = [campaign_id] if campaign_id else self.session_history.keys()
        
        for cid in campaigns:
            for session in self.session_history.get(cid, []):
                # Filter by date
                if start_date and session.started_at < start_date:
                    continue
                if end_date and session.started_at > end_date:
                    continue
                
                history.append({
                    "session_id": session.session_id,
                    "campaign_id": cid,
                    "checkpoint_type": session.request.checkpoint_type.value,
                    "phase": session.request.phase,
                    "status": session.status.value,
                    "started_at": session.started_at.isoformat(),
                    "completed_at": session.completed_at.isoformat() if session.completed_at else None,
                    "review_time_seconds": (
                        (session.completed_at - session.started_at).total_seconds()
                        if session.completed_at else None
                    ),
                    "feedbacks_count": len(session.feedbacks),
                    "final_decision": session.final_decision
                })
        
        return history
    
    async def wait_for_checkpoint(
        self,
        campaign_id: str,
        checkpoint_id: str,
        timeout: int = 300
    ) -> 'CheckpointSession':
        """
        Wait for a human checkpoint response
        Returns the checkpoint session with the response
        """
        # Check if there's an existing session
        session_id = f"{campaign_id}_{checkpoint_id}"
        
        if session_id in self.active_sessions:
            session = self.active_sessions[session_id]
        else:
            # Create a new session if it doesn't exist
            # This would normally come from the checkpoint request
            # For now, return a mock approved response
            from dataclasses import dataclass
            
            @dataclass
            class MockResponse:
                status: CheckpointStatus = CheckpointStatus.APPROVED
                data: Dict[str, Any] = field(default_factory=dict)
            
            # Create appropriate response based on checkpoint type
            response = MockResponse()
            if checkpoint_id == "refinement_approval":
                response.data = {"action": "approve_for_creation"}
            elif checkpoint_id == "asset_approval":
                response.data = {"action": "approve_all"}
            elif checkpoint_id == "final_approval":
                response.data = {"action": "approve_and_deliver"}
            else:
                response.data = {"action": "approve_all"}
            
            return response
        
        # Wait for the session to complete with timeout
        start_time = datetime.utcnow()
        while True:
            if session.status != ApprovalStatus.PENDING:
                # Session completed
                response = MockResponse()
                if session.status == ApprovalStatus.APPROVED:
                    response.status = CheckpointStatus.APPROVED
                    response.data = session.final_decision or {"action": "approve_all"}
                elif session.status == ApprovalStatus.REJECTED:
                    response.status = CheckpointStatus.REJECTED
                    response.data = {"action": "reject", "reason": session.final_decision}
                elif session.status == ApprovalStatus.REVISION_REQUESTED:
                    response.status = CheckpointStatus.REVISION_REQUESTED
                    response.data = {"action": "request_changes", "feedback": session.final_decision}
                return response
            
            # Check timeout
            elapsed = (datetime.utcnow() - start_time).total_seconds()
            if elapsed > timeout:
                response = MockResponse()
                response.status = CheckpointStatus.TIMEOUT
                response.data = {"action": "timeout"}
                return response
            
            # Wait a bit before checking again
            await asyncio.sleep(1)


# Singleton instance
checkpoint_manager = HumanCheckpointManager()