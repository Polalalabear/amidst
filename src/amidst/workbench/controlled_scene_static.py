"""Exact public asset inventory for the shared Workbench v2 WSGI entry points."""

from pathlib import Path

V2_FILES = (
    "index.html", "admin.html",
    "admin.css", "core-screens.css", "event-menu.css", "monitor-room.css",
    "nl-spotlight.css", "simple-view.css", "style.css", "tokens.css", "track-map.css", "ui.css",
    "admin-overview-model.mjs", "admin-ui.mjs", "admin.mjs", "admin.model.mjs",
    "agent-switch-model.mjs", "api.mjs", "app.mjs", "cam-stamp.mjs", "clock.mjs",
    "core-media.mjs", "core-screens-view.mjs", "core-search-track-model.mjs",
    "core-search-wall-view.mjs", "core-tracking-view.mjs", "cover-shader.mjs",
    "demo.mjs", "event-menu.mjs", "event-names.mjs", "float-window-model.mjs",
    "gap-state-model.mjs", "grid-view.mjs", "inspector.mjs", "layout.mjs",
    "live-entry.mjs", "live-llm-model.mjs", "monitor-room-model.mjs", "monitor-room-view.mjs",
    "nl-spotlight-model.mjs", "nl-spotlight-view.mjs", "place-names.mjs",
    "plan-layers.mjs", "plan-view.mjs", "player-grid.mjs", "q2-box-redraw.mjs",
    "q5-steps-model.mjs", "query.mjs", "scene3d-model.mjs", "scene3d-view.mjs",
    "search-dialog-model.mjs", "search-dialog-view.mjs", "search-phase-model.mjs",
    "search-phase-view.mjs", "shell-view.mjs", "simple-view.mjs", "speed-meter.mjs",
    "store.mjs", "timeline-model.mjs", "timeline-view.mjs", "tokens.mjs", "topdown-model.mjs",
    "track-map-data.mjs", "track-map-model.mjs", "track-map-render.mjs", "track-map-view.mjs",
    "tracking-source.mjs", "ui-model.mjs", "ui-present.mjs", "ui-review-panel.mjs",
    "ui-scene3d-panel.mjs", "ui-shell.mjs", "ui-target-box.mjs", "ui-zoom-model.mjs",
    "uncertainty.mjs",
    "demo-steps.controlled.json",
    "fixtures/track-map/synthetic.json",
    "fixtures/synced_frames_3cams.json", "fixtures/synced_frames_4cams.json",
    "fixtures/synced_frames_8cams.json", "fixtures/synced_frames_11cams.json",
    "fixtures/synced_frames_integrity_error.json",
    "fonts/IBMPlexSans-Regular.woff2", "fonts/IBMPlexSansCondensed-SemiBold.woff2",
    "fonts/IBMPlexMono-Regular.woff2", "fonts/NotoSansTC-Regular.woff2",
    "fonts/OFL-IBMPlex.txt", "fonts/OFL-NotoSansTC.txt",
)

# Keep the released Q adapter's static-response scope within the same inventory.
Q_STATIC_FILES = frozenset({
    "query-alias-model.mjs", "q-playback.mjs", "q-api.mjs", "q-validate.mjs",
    "q-time.mjs", "q-tokens.mjs", "q1-wall-model.mjs", "q1-wall-view.mjs",
    "q3-bar-model.mjs", "q3-bar-view.mjs", "provenance-bar.mjs", "q2-session-model.mjs",
    "q2-view.mjs", "q2-timeline-model.mjs", "q2-timeline-view.mjs", "q4-evidence-view.mjs",
    "q5-log-model.mjs", "q5-log-view.mjs", "review/review-model.mjs",
    "review/review-view.mjs", "review/fixtures/expectations.synthetic.json",
    *(f"fixtures/{name}.json" for name in (
        "q-bootstrap", "q1-ready", "q1-partial", "q1-no-match", "q1-out-of-range",
        "q3-parsed", "q3-clarification", "q3-unsupported", "q3-failed", "q2-rule",
        "q2-agent", "q2-no-support",
    )),
})
Q_STATIC_PATHS = frozenset(f"/workbench-v2/{name}" for name in Q_STATIC_FILES)
STATIC_FILES = {
    "/workbench-v2/": "frontend/workbench-v2/index.html",
    **{f"/workbench-v2/{name}": f"frontend/workbench-v2/{name}" for name in V2_FILES},
}


def read_static(repo: Path, path: str) -> bytes:
    from amidst.workbench.controlled_scene_data import read_regular

    return read_regular(repo, STATIC_FILES[path])
