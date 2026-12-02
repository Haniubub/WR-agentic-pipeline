# main_backend/agents/validation_loop.py
"""
Validation and Feedback Loop System
Implements continuous improvement through validation and feedback
"""

import logging
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
import asyncio
from datetime import datetime, timedelta
import json
import hashlib
from collections import defaultdict
import numpy as np

logger = logging.getLogger(__name__)

class ValidationStage(Enum):
    """Stages of validation"""
    TECHNICAL = "technical"
    BRAND = "brand"
    PLATFORM = "platform"
    LEGAL = "legal"
    PERFORMANCE = "performance"
    HUMAN = "human"

class ValidationStatus(Enum):
    """Validation result status"""
    PASSED = "passed"
    FAILED = "failed"
    WARNING = "warning"
    PENDING = "pending"
    SKIPPED = "skipped"

class FeedbackType(Enum):
    """Types of feedback"""
    AUTOMATED = "automated"
    HUMAN = "human"
    AI = "ai"
    PERFORMANCE = "performance"

class ImprovementPriority(Enum):
    """Priority levels for improvements"""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

@dataclass
class ValidationRule:
    """Single validation rule"""
    rule_id: str
    name: str
    description: str
    stage: ValidationStage
    check_function: str
    parameters: Dict[str, Any]
    severity: str = "error"
    auto_fix: bool = False

@dataclass
class ValidationResult:
    """Result of a validation check"""
    rule_id: str
    status: ValidationStatus
    message: str
    details: Optional[Dict[str, Any]] = None
    suggestions: List[str] = field(default_factory=list)
    auto_fixed: bool = False
    timestamp: datetime = field(default_factory=datetime.utcnow)

@dataclass
class FeedbackItem:
    """Feedback from validation or review"""
    feedback_id: str
    source: FeedbackType
    category: str
    message: str
    priority: ImprovementPriority
    actionable: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)

@dataclass
class ImprovementSuggestion:
    """Suggested improvement based on feedback"""
    suggestion_id: str
    title: str
    description: str
    priority: ImprovementPriority
    estimated_impact: float  # 0-1 score
    implementation_steps: List[str]
    resources_needed: List[str]
    estimated_time_hours: float

class ValidationLoop:
    """
    Comprehensive validation and feedback loop system
    """
    
    # Standard validation rules
    VALIDATION_RULES = {
        "technical": [
            ValidationRule(
                rule_id="tech_001",
                name="Resolution Check",
                description="Verify asset resolution meets requirements",
                stage=ValidationStage.TECHNICAL,
                check_function="check_resolution",
                parameters={"min_width": 1080, "min_height": 1080}
            ),
            ValidationRule(
                rule_id="tech_002",
                name="File Size Check",
                description="Ensure file size is within limits",
                stage=ValidationStage.TECHNICAL,
                check_function="check_file_size",
                parameters={"max_size_mb": 50}
            ),
            ValidationRule(
                rule_id="tech_003",
                name="Format Validation",
                description="Verify file format is supported",
                stage=ValidationStage.TECHNICAL,
                check_function="check_format",
                parameters={"allowed_formats": ["jpg", "png", "mp4", "webm"]}
            ),
            ValidationRule(
                rule_id="tech_004",
                name="Color Space Check",
                description="Ensure correct color space",
                stage=ValidationStage.TECHNICAL,
                check_function="check_color_space",
                parameters={"required": "sRGB"}
            )
        ],
        "brand": [
            ValidationRule(
                rule_id="brand_001",
                name="Logo Presence",
                description="Verify brand logo is present",
                stage=ValidationStage.BRAND,
                check_function="check_logo_presence",
                parameters={"required": True}
            ),
            ValidationRule(
                rule_id="brand_002",
                name="Brand Colors",
                description="Check brand color compliance",
                stage=ValidationStage.BRAND,
                check_function="check_brand_colors",
                parameters={"tolerance": 0.1}
            ),
            ValidationRule(
                rule_id="brand_003",
                name="Typography Check",
                description="Verify approved fonts are used",
                stage=ValidationStage.BRAND,
                check_function="check_typography",
                parameters={}
            ),
            ValidationRule(
                rule_id="brand_004",
                name="Tone Consistency",
                description="Ensure messaging aligns with brand voice",
                stage=ValidationStage.BRAND,
                check_function="check_tone",
                parameters={"tone": "professional"}
            )
        ],
        "platform": [
            ValidationRule(
                rule_id="plat_001",
                name="Aspect Ratio",
                description="Check platform-specific aspect ratio",
                stage=ValidationStage.PLATFORM,
                check_function="check_aspect_ratio",
                parameters={}
            ),
            ValidationRule(
                rule_id="plat_002",
                name="Text Coverage",
                description="Verify text coverage for ad platforms",
                stage=ValidationStage.PLATFORM,
                check_function="check_text_coverage",
                parameters={"max_coverage": 0.20}
            ),
            ValidationRule(
                rule_id="plat_003",
                name="Safe Zones",
                description="Ensure important elements are in safe zones",
                stage=ValidationStage.PLATFORM,
                check_function="check_safe_zones",
                parameters={}
            )
        ],
        "legal": [
            ValidationRule(
                rule_id="legal_001",
                name="Copyright Check",
                description="Verify no copyright violations",
                stage=ValidationStage.LEGAL,
                check_function="check_copyright",
                parameters={}
            ),
            ValidationRule(
                rule_id="legal_002",
                name="Disclaimer Presence",
                description="Check required disclaimers",
                stage=ValidationStage.LEGAL,
                check_function="check_disclaimers",
                parameters={}
            ),
            ValidationRule(
                rule_id="legal_003",
                name="Age Appropriate",
                description="Ensure content is age appropriate",
                stage=ValidationStage.LEGAL,
                check_function="check_age_appropriate",
                parameters={"target_age": "13+"}
            )
        ]
    }
    
    # Performance benchmarks
    PERFORMANCE_BENCHMARKS = {
        "engagement_rate": {
            "poor": 0.01,
            "average": 0.02,
            "good": 0.035,
            "excellent": 0.05
        },
        "click_through_rate": {
            "poor": 0.005,
            "average": 0.01,
            "good": 0.02,
            "excellent": 0.035
        },
        "conversion_rate": {
            "poor": 0.005,
            "average": 0.015,
            "good": 0.03,
            "excellent": 0.05
        },
        "view_completion_rate": {
            "poor": 0.15,
            "average": 0.30,
            "good": 0.50,
            "excellent": 0.70
        }
    }
    
    def __init__(self):
        """Initialize validation loop"""
        self.validation_history: Dict[str, List[ValidationResult]] = defaultdict(list)
        self.feedback_store: Dict[str, List[FeedbackItem]] = defaultdict(list)
        self.improvement_queue: asyncio.Queue = asyncio.Queue()
        self.learning_model = self.initialize_learning_model()
        
        logger.info("Validation loop initialized")
    
    def initialize_learning_model(self) -> Dict[str, Any]:
        """Initialize machine learning model for pattern recognition"""
        
        return {
            "patterns": defaultdict(list),
            "success_factors": defaultdict(float),
            "failure_patterns": defaultdict(int),
            "improvement_effectiveness": defaultdict(float)
        }
    
    async def validate_asset(
        self,
        asset: Dict[str, Any],
        stages: Optional[List[ValidationStage]] = None,
        auto_fix: bool = True
    ) -> Dict[str, Any]:
        """
        Validate an asset through specified stages
        """
        
        asset_id = asset.get("id", hashlib.md5(str(asset).encode()).hexdigest())
        
        # Determine validation stages
        if stages is None:
            stages = list(ValidationStage)
        
        results = {
            "asset_id": asset_id,
            "timestamp": datetime.utcnow().isoformat(),
            "stages": {},
            "overall_status": ValidationStatus.PASSED,
            "fixes_applied": [],
            "recommendations": []
        }
        
        # Run validation for each stage
        for stage in stages:
            stage_results = await self.validate_stage(asset, stage, auto_fix)
            results["stages"][stage.value] = stage_results
            
            # Update overall status
            if any(r.status == ValidationStatus.FAILED for r in stage_results["results"]):
                results["overall_status"] = ValidationStatus.FAILED
            elif any(r.status == ValidationStatus.WARNING for r in stage_results["results"]):
                if results["overall_status"] != ValidationStatus.FAILED:
                    results["overall_status"] = ValidationStatus.WARNING
            
            # Collect fixes and recommendations
            results["fixes_applied"].extend(stage_results.get("fixes_applied", []))
            results["recommendations"].extend(stage_results.get("recommendations", []))
        
        # Store validation history
        self.validation_history[asset_id].extend(
            [r for stage in results["stages"].values() for r in stage["results"]]
        )
        
        # Generate improvement suggestions
        suggestions = await self.generate_improvement_suggestions(results)
        results["improvement_suggestions"] = suggestions
        
        # Update learning model
        await self.update_learning_model(asset, results)
        
        return results
    
    async def validate_stage(
        self,
        asset: Dict[str, Any],
        stage: ValidationStage,
        auto_fix: bool = True
    ) -> Dict[str, Any]:
        """
        Validate a specific stage
        """
        
        stage_results = {
            "stage": stage.value,
            "results": [],
            "fixes_applied": [],
            "recommendations": []
        }
        
        # Get rules for this stage
        rules = self.VALIDATION_RULES.get(stage.value, [])
        
        for rule in rules:
            # Execute validation
            result = await self.execute_validation_rule(asset, rule)
            stage_results["results"].append(result)
            
            # Apply auto-fix if available and enabled
            if result.status == ValidationStatus.FAILED and rule.auto_fix and auto_fix:
                fixed_asset, fix_details = await self.apply_auto_fix(asset, rule, result)
                if fixed_asset:
                    asset.update(fixed_asset)
                    stage_results["fixes_applied"].append(fix_details)
                    result.auto_fixed = True
                    result.status = ValidationStatus.WARNING
            
            # Add recommendations
            if result.suggestions:
                stage_results["recommendations"].extend(result.suggestions)
        
        return stage_results
    
    async def execute_validation_rule(
        self,
        asset: Dict[str, Any],
        rule: ValidationRule
    ) -> ValidationResult:
        """
        Execute a single validation rule
        """
        
        try:
            # Get validation function
            check_function = getattr(self, rule.check_function, None)
            
            if not check_function:
                return ValidationResult(
                    rule_id=rule.rule_id,
                    status=ValidationStatus.SKIPPED,
                    message=f"Validation function {rule.check_function} not found"
                )
            
            # Execute check
            passed, message, details = await check_function(asset, rule.parameters)
            
            # Generate suggestions if failed
            suggestions = []
            if not passed:
                suggestions = await self.generate_fix_suggestions(asset, rule, details)
            
            return ValidationResult(
                rule_id=rule.rule_id,
                status=ValidationStatus.PASSED if passed else ValidationStatus.FAILED,
                message=message,
                details=details,
                suggestions=suggestions
            )
            
        except Exception as e:
            logger.error(f"Validation rule {rule.rule_id} failed: {e}")
            return ValidationResult(
                rule_id=rule.rule_id,
                status=ValidationStatus.FAILED,
                message=f"Validation error: {str(e)}"
            )
    
    # Validation check functions
    async def check_resolution(
        self,
        asset: Dict[str, Any],
        parameters: Dict[str, Any]
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """Check asset resolution"""
        
        min_width = parameters.get("min_width", 1080)
        min_height = parameters.get("min_height", 1080)
        
        width = asset.get("specs", {}).get("width", 0)
        height = asset.get("specs", {}).get("height", 0)
        
        if width >= min_width and height >= min_height:
            return True, f"Resolution {width}x{height} meets requirements", {"width": width, "height": height}
        else:
            return False, f"Resolution {width}x{height} below minimum {min_width}x{min_height}", {
                "current": {"width": width, "height": height},
                "required": {"width": min_width, "height": min_height}
            }
    
    async def check_file_size(
        self,
        asset: Dict[str, Any],
        parameters: Dict[str, Any]
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """Check file size"""
        
        max_size_mb = parameters.get("max_size_mb", 50)
        file_size_mb = asset.get("specs", {}).get("file_size_mb", 0)
        
        if file_size_mb <= max_size_mb:
            return True, f"File size {file_size_mb}MB within limit", {"size_mb": file_size_mb}
        else:
            return False, f"File size {file_size_mb}MB exceeds {max_size_mb}MB limit", {
                "current_mb": file_size_mb,
                "limit_mb": max_size_mb
            }
    
    async def check_format(
        self,
        asset: Dict[str, Any],
        parameters: Dict[str, Any]
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """Check file format"""
        
        allowed_formats = parameters.get("allowed_formats", [])
        asset_format = asset.get("specs", {}).get("format", "").lower()
        
        if asset_format in allowed_formats:
            return True, f"Format {asset_format} is supported", {"format": asset_format}
        else:
            return False, f"Format {asset_format} not in allowed formats", {
                "current": asset_format,
                "allowed": allowed_formats
            }
    
    async def check_color_space(
        self,
        asset: Dict[str, Any],
        parameters: Dict[str, Any]
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """Check color space"""
        
        required = parameters.get("required", "sRGB")
        current = asset.get("metadata", {}).get("color_space", "unknown")
        
        if current == required:
            return True, f"Color space {current} is correct", {"color_space": current}
        else:
            return False, f"Color space {current} should be {required}", {
                "current": current,
                "required": required
            }
    
    async def check_logo_presence(
        self,
        asset: Dict[str, Any],
        parameters: Dict[str, Any]
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """Check if logo is present"""
        
        # Simplified check - in production would use image recognition
        has_logo = asset.get("metadata", {}).get("has_logo", False)
        
        if has_logo:
            return True, "Brand logo detected", {"has_logo": True}
        else:
            return False, "Brand logo not found", {"has_logo": False}
    
    async def check_brand_colors(
        self,
        asset: Dict[str, Any],
        parameters: Dict[str, Any]
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """Check brand color compliance"""
        
        # Simplified check
        uses_brand_colors = asset.get("metadata", {}).get("uses_brand_colors", True)
        
        if uses_brand_colors:
            return True, "Brand colors are compliant", {"compliant": True}
        else:
            return False, "Brand colors not properly used", {"compliant": False}
    
    async def check_typography(
        self,
        asset: Dict[str, Any],
        parameters: Dict[str, Any]
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """Check typography compliance"""
        
        # Simplified check
        fonts_used = asset.get("metadata", {}).get("fonts", [])
        approved_fonts = ["Arial", "Helvetica", "Roboto"]
        
        unapproved = [f for f in fonts_used if f not in approved_fonts]
        
        if not unapproved:
            return True, "Typography is compliant", {"fonts": fonts_used}
        else:
            return False, f"Unapproved fonts used: {unapproved}", {
                "unapproved": unapproved,
                "approved": approved_fonts
            }
    
    async def check_tone(
        self,
        asset: Dict[str, Any],
        parameters: Dict[str, Any]
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """Check tone consistency"""
        
        required_tone = parameters.get("tone", "professional")
        detected_tone = asset.get("metadata", {}).get("tone", "unknown")
        
        if detected_tone == required_tone:
            return True, f"Tone is {required_tone}", {"tone": detected_tone}
        else:
            return False, f"Tone {detected_tone} doesn't match {required_tone}", {
                "detected": detected_tone,
                "required": required_tone
            }
    
    async def check_aspect_ratio(
        self,
        asset: Dict[str, Any],
        parameters: Dict[str, Any]
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """Check aspect ratio"""
        
        platform = asset.get("platform", "instagram")
        width = asset.get("specs", {}).get("width", 1080)
        height = asset.get("specs", {}).get("height", 1080)
        
        ratio = width / height if height > 0 else 0
        
        # Platform-specific ratios
        expected_ratios = {
            "instagram_feed": 1.0,
            "instagram_story": 0.5625,
            "youtube": 1.7778,
            "tiktok": 0.5625
        }
        
        expected = expected_ratios.get(platform, 1.0)
        tolerance = 0.05
        
        if abs(ratio - expected) <= tolerance:
            return True, f"Aspect ratio {ratio:.2f} is correct", {"ratio": ratio}
        else:
            return False, f"Aspect ratio {ratio:.2f} should be {expected:.2f}", {
                "current": ratio,
                "expected": expected
            }
    
    async def check_text_coverage(
        self,
        asset: Dict[str, Any],
        parameters: Dict[str, Any]
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """Check text coverage for ad platforms"""
        
        max_coverage = parameters.get("max_coverage", 0.20)
        text_coverage = asset.get("metadata", {}).get("text_coverage", 0)
        
        if text_coverage <= max_coverage:
            return True, f"Text coverage {text_coverage:.1%} within limit", {"coverage": text_coverage}
        else:
            return False, f"Text coverage {text_coverage:.1%} exceeds {max_coverage:.0%} limit", {
                "current": text_coverage,
                "limit": max_coverage
            }
    
    async def check_safe_zones(
        self,
        asset: Dict[str, Any],
        parameters: Dict[str, Any]
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """Check if important elements are in safe zones"""
        
        # Simplified check
        respects_safe_zones = asset.get("metadata", {}).get("respects_safe_zones", True)
        
        if respects_safe_zones:
            return True, "Important elements are in safe zones", {"safe": True}
        else:
            return False, "Important elements outside safe zones", {"safe": False}
    
    async def check_copyright(
        self,
        asset: Dict[str, Any],
        parameters: Dict[str, Any]
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """Check for copyright violations"""
        
        # Simplified check
        has_copyright_issues = asset.get("metadata", {}).get("copyright_issues", False)
        
        if not has_copyright_issues:
            return True, "No copyright issues detected", {"clear": True}
        else:
            return False, "Potential copyright issues found", {"clear": False}
    
    async def check_disclaimers(
        self,
        asset: Dict[str, Any],
        parameters: Dict[str, Any]
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """Check required disclaimers"""
        
        required_disclaimers = ["Terms apply", "See website for details"]
        present_disclaimers = asset.get("metadata", {}).get("disclaimers", [])
        
        missing = [d for d in required_disclaimers if d not in present_disclaimers]
        
        if not missing:
            return True, "All required disclaimers present", {"disclaimers": present_disclaimers}
        else:
            return False, f"Missing disclaimers: {missing}", {
                "missing": missing,
                "required": required_disclaimers
            }
    
    async def check_age_appropriate(
        self,
        asset: Dict[str, Any],
        parameters: Dict[str, Any]
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """Check if content is age appropriate"""
        
        target_age = parameters.get("target_age", "13+")
        content_rating = asset.get("metadata", {}).get("content_rating", "G")
        
        appropriate = content_rating in ["G", "PG", "PG-13"]
        
        if appropriate:
            return True, f"Content is appropriate for {target_age}", {"rating": content_rating}
        else:
            return False, f"Content rating {content_rating} may not be appropriate for {target_age}", {
                "rating": content_rating,
                "target": target_age
            }
    
    async def generate_fix_suggestions(
        self,
        asset: Dict[str, Any],
        rule: ValidationRule,
        details: Dict[str, Any]
    ) -> List[str]:
        """Generate suggestions for fixing validation issues"""
        
        suggestions = []
        
        if rule.check_function == "check_resolution":
            suggestions.append(f"Resize image to at least {details['required']['width']}x{details['required']['height']}")
            suggestions.append("Use higher resolution source material")
        
        elif rule.check_function == "check_file_size":
            suggestions.append(f"Compress file to under {details['limit_mb']}MB")
            suggestions.append("Reduce quality settings or dimensions")
        
        elif rule.check_function == "check_text_coverage":
            suggestions.append("Reduce text overlay area")
            suggestions.append("Use more concise messaging")
            suggestions.append("Move text to description/caption")
        
        return suggestions
    
    async def apply_auto_fix(
        self,
        asset: Dict[str, Any],
        rule: ValidationRule,
        result: ValidationResult
    ) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any]]:
        """Apply automatic fix for validation issue"""
        
        fix_details = {
            "rule_id": rule.rule_id,
            "fix_type": "auto",
            "timestamp": datetime.utcnow().isoformat()
        }
        
        # Implement auto-fixes for specific rules
        if rule.check_function == "check_file_size":
            # Simulate file compression
            asset["specs"]["file_size_mb"] = rule.parameters["max_size_mb"] * 0.9
            fix_details["action"] = "Compressed file"
            return asset, fix_details
        
        return None, {}
    
    async def collect_feedback(
        self,
        asset_id: str,
        source: FeedbackType,
        feedback_data: Dict[str, Any]
    ) -> FeedbackItem:
        """Collect feedback from various sources"""
        
        feedback = FeedbackItem(
            feedback_id=hashlib.md5(f"{asset_id}_{datetime.utcnow()}".encode()).hexdigest()[:12],
            source=source,
            category=feedback_data.get("category", "general"),
            message=feedback_data.get("message", ""),
            priority=ImprovementPriority(feedback_data.get("priority", "medium")),
            actionable=feedback_data.get("actionable", True),
            metadata=feedback_data.get("metadata", {})
        )
        
        self.feedback_store[asset_id].append(feedback)
        
        # Process feedback for insights
        await self.process_feedback(feedback)
        
        return feedback
    
    async def process_feedback(self, feedback: FeedbackItem) -> None:
        """Process feedback for insights and improvements"""
        
        # Update learning model with feedback patterns
        if feedback.source == FeedbackType.PERFORMANCE:
            metric = feedback.metadata.get("metric")
            value = feedback.metadata.get("value")
            
            if metric and value:
                self.learning_model["success_factors"][metric] = (
                    self.learning_model["success_factors"][metric] * 0.9 + value * 0.1
                )
        
        # Identify recurring issues
        if feedback.priority in [ImprovementPriority.CRITICAL, ImprovementPriority.HIGH]:
            self.learning_model["failure_patterns"][feedback.category] += 1
    
    async def generate_improvement_suggestions(
        self,
        validation_results: Dict[str, Any]
    ) -> List[ImprovementSuggestion]:
        """Generate improvement suggestions based on validation results"""
        
        suggestions = []
        
        # Analyze failed validations
        for stage_results in validation_results["stages"].values():
            for result in stage_results["results"]:
                if result.status == ValidationStatus.FAILED:
                    suggestion = await self.create_improvement_suggestion(result)
                    if suggestion:
                        suggestions.append(suggestion)
        
        # Prioritize suggestions
        suggestions.sort(key=lambda x: (
            x.priority.value,
            -x.estimated_impact
        ))
        
        return suggestions[:5]  # Return top 5 suggestions
    
    async def create_improvement_suggestion(
        self,
        validation_result: ValidationResult
    ) -> Optional[ImprovementSuggestion]:
        """Create improvement suggestion from validation result"""
        
        # Map validation failures to improvements
        improvement_map = {
            "tech_001": {
                "title": "Improve Asset Resolution",
                "steps": ["Use higher resolution source", "Apply AI upscaling", "Re-generate at higher resolution"],
                "impact": 0.8,
                "time": 1.0
            },
            "brand_001": {
                "title": "Add Brand Logo",
                "steps": ["Place logo in corner", "Ensure proper sizing", "Check visibility"],
                "impact": 0.9,
                "time": 0.5
            },
            "plat_002": {
                "title": "Reduce Text Coverage",
                "steps": ["Simplify text overlay", "Move text to safe zones", "Use more visuals"],
                "impact": 0.7,
                "time": 2.0
            }
        }
        
        if validation_result.rule_id in improvement_map:
            improvement = improvement_map[validation_result.rule_id]
            
            return ImprovementSuggestion(
                suggestion_id=hashlib.md5(
                    f"{validation_result.rule_id}_{datetime.utcnow()}".encode()
                ).hexdigest()[:12],
                title=improvement["title"],
                description=validation_result.message,
                priority=ImprovementPriority.HIGH,
                estimated_impact=improvement["impact"],
                implementation_steps=improvement["steps"],
                resources_needed=["Designer", "Asset Editor"],
                estimated_time_hours=improvement["time"]
            )
        
        return None
    
    async def update_learning_model(
        self,
        asset: Dict[str, Any],
        validation_results: Dict[str, Any]
    ) -> None:
        """Update learning model with validation results"""
        
        # Track patterns
        pattern = {
            "asset_type": asset.get("type"),
            "platform": asset.get("platform"),
            "overall_status": validation_results["overall_status"].value,
            "failed_rules": [
                r.rule_id for stage in validation_results["stages"].values()
                for r in stage["results"] if r.status == ValidationStatus.FAILED
            ]
        }
        
        pattern_key = f"{pattern['asset_type']}_{pattern['platform']}"
        self.learning_model["patterns"][pattern_key].append(pattern)
        
        # Analyze for common failure patterns
        if len(self.learning_model["patterns"][pattern_key]) >= 10:
            await self.analyze_patterns(pattern_key)
    
    async def analyze_patterns(self, pattern_key: str) -> None:
        """Analyze patterns for insights"""
        
        patterns = self.learning_model["patterns"][pattern_key]
        
        # Find most common failures
        failure_counts = defaultdict(int)
        for pattern in patterns:
            for rule_id in pattern["failed_rules"]:
                failure_counts[rule_id] += 1
        
        # Log insights
        if failure_counts:
            most_common = max(failure_counts, key=failure_counts.get)
            frequency = failure_counts[most_common] / len(patterns)
            
            if frequency > 0.5:
                logger.warning(
                    f"Pattern detected: {pattern_key} frequently fails {most_common} "
                    f"({frequency:.1%} of validations)"
                )
    
    async def get_performance_feedback(
        self,
        asset_id: str,
        metrics: Dict[str, float]
    ) -> List[FeedbackItem]:
        """Generate feedback based on performance metrics"""
        
        feedback_items = []
        
        for metric, value in metrics.items():
            if metric in self.PERFORMANCE_BENCHMARKS:
                benchmarks = self.PERFORMANCE_BENCHMARKS[metric]
                
                # Determine performance level
                if value < benchmarks["poor"]:
                    level = "poor"
                    priority = ImprovementPriority.CRITICAL
                elif value < benchmarks["average"]:
                    level = "below_average"
                    priority = ImprovementPriority.HIGH
                elif value < benchmarks["good"]:
                    level = "average"
                    priority = ImprovementPriority.MEDIUM
                elif value < benchmarks["excellent"]:
                    level = "good"
                    priority = ImprovementPriority.LOW
                else:
                    level = "excellent"
                    priority = ImprovementPriority.LOW
                
                feedback = await self.collect_feedback(
                    asset_id=asset_id,
                    source=FeedbackType.PERFORMANCE,
                    feedback_data={
                        "category": "performance",
                        "message": f"{metric} is {level} ({value:.3f})",
                        "priority": priority.value,
                        "metadata": {
                            "metric": metric,
                            "value": value,
                            "level": level,
                            "benchmark": benchmarks
                        }
                    }
                )
                
                feedback_items.append(feedback)
        
        return feedback_items
    
    async def generate_validation_report(
        self,
        asset_id: str
    ) -> Dict[str, Any]:
        """Generate comprehensive validation report"""
        
        history = self.validation_history.get(asset_id, [])
        feedback = self.feedback_store.get(asset_id, [])
        
        report = {
            "asset_id": asset_id,
            "generated_at": datetime.utcnow().isoformat(),
            "validation_summary": {
                "total_checks": len(history),
                "passed": sum(1 for r in history if r.status == ValidationStatus.PASSED),
                "failed": sum(1 for r in history if r.status == ValidationStatus.FAILED),
                "warnings": sum(1 for r in history if r.status == ValidationStatus.WARNING),
                "auto_fixed": sum(1 for r in history if r.auto_fixed)
            },
            "feedback_summary": {
                "total_feedback": len(feedback),
                "by_source": defaultdict(int),
                "by_priority": defaultdict(int)
            },
            "top_issues": [],
            "recommendations": []
        }
        
        # Analyze feedback
        for item in feedback:
            report["feedback_summary"]["by_source"][item.source.value] += 1
            report["feedback_summary"]["by_priority"][item.priority.value] += 1
        
        # Identify top issues
        issue_counts = defaultdict(int)
        for result in history:
            if result.status == ValidationStatus.FAILED:
                issue_counts[result.rule_id] += 1
        
        report["top_issues"] = [
            {"rule_id": rule_id, "occurrences": count}
            for rule_id, count in sorted(issue_counts.items(), key=lambda x: -x[1])[:5]
        ]
        
        # Generate recommendations
        if report["validation_summary"]["failed"] > report["validation_summary"]["passed"]:
            report["recommendations"].append("Consider reviewing asset creation process")
        
        if report["feedback_summary"]["by_priority"].get("critical", 0) > 0:
            report["recommendations"].append("Address critical issues immediately")
        
        return report


# Singleton instance
validation_loop = ValidationLoop()