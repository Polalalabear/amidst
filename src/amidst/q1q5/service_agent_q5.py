"""Compatibility imports for the camera handoff API."""

from amidst.q1q5.agents.camera_handoff import (
    AGENT_PARAMETER_NAMES, OWN_BOX_MIN_IOU, PROMPT_REF, TRACE_SCHEMA,
    ServiceAgentController, ServiceAgentFactory, pinned_frame_reader, r004_scene_context,
)
from amidst.q1q5.agents.evidence import annotate, body_sha256, colors_of, crop_jpeg, iou
from amidst.q1q5.agents.fallback import fallback_code

__all__ = [
    "AGENT_PARAMETER_NAMES", "OWN_BOX_MIN_IOU", "PROMPT_REF", "TRACE_SCHEMA",
    "ServiceAgentController", "ServiceAgentFactory", "pinned_frame_reader", "r004_scene_context",
    "annotate", "body_sha256", "colors_of", "crop_jpeg", "iou", "fallback_code",
]
