"""Keep the original service import paths connected to the same production classes."""

from amidst.q1q5 import service_agent_q5, service_agent_track
from amidst.q1q5.agents import camera_handoff, evidence, fallback, person_tracking


def test_legacy_service_imports():
    assert service_agent_track.ServiceTrackDecider is person_tracking.ServiceTrackDecider
    assert service_agent_q5.ServiceAgentController is camera_handoff.ServiceAgentController
    assert service_agent_q5.ServiceAgentFactory is camera_handoff.ServiceAgentFactory
    assert service_agent_q5.crop_jpeg is evidence.crop_jpeg
    assert service_agent_q5.fallback_code is fallback.fallback_code
