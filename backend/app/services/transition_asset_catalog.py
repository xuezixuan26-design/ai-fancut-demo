from __future__ import annotations

from pathlib import Path
from typing import Any

from app.config import settings


TRANSITION_ASSET_CATALOG: dict[str, dict[str, Any]] = {
    "idol_punk_transition_2s": {
        "asset_id": "idol_punk_transition_2s",
        "name": "HyperFrames idol punk impact transition",
        "source": "hyperframes",
        "file": "idol_punk_transition_2s.mp4",
        "duration": 2.0,
        "resolution": [1080, 1920],
        "scene_fit": [
            "contrast_reveal",
            "stage_impact",
            "demo_interstitial",
            "before_after_bridge",
        ],
        "trigger_conditions": [
            "user_requests_stage_impact",
            "source_a_to_source_b_contrast",
            "bridge_duration_can_accept_2s_asset_or_trim",
        ],
        "effect_params": {
            "palette": ["lacquer_black", "oxblood_red", "silver_white"],
            "flash_count": 1,
            "contains_text": True,
            "motion": ["compression", "rotation", "flash_peak", "fade_to_black"],
        },
        "forbidden": [
            "soft_romantic_mood",
            "no_text_overlay_required",
            "bridge_must_be_under_0_8s_without_trimming",
            "continuous_flash_sensitive_request",
        ],
        "fallback": ["flash_black", "snap_zoom", "hard_cut"],
        "harness_metrics": [
            "asset_exists",
            "duration_matches_catalog",
            "single_flash_peak",
            "ends_on_clean_black_frame",
        ],
    }
}


def transition_asset_dir() -> Path:
    path = settings.storage_dir / "transition_assets"
    path.mkdir(parents=True, exist_ok=True)
    return path


def list_transition_assets() -> list[dict[str, Any]]:
    assets: list[dict[str, Any]] = []
    for item in TRANSITION_ASSET_CATALOG.values():
        path = transition_asset_path(item["asset_id"])
        assets.append(
            {
                **item,
                "available": path.exists(),
                "path": str(path),
                "video_url": f"/api/transitions/assets/{item['asset_id']}/video",
            }
        )
    return assets


def get_transition_asset(asset_id: str) -> dict[str, Any]:
    try:
        item = TRANSITION_ASSET_CATALOG[asset_id]
    except KeyError as exc:
        raise FileNotFoundError(f"Unknown transition asset: {asset_id}") from exc
    path = transition_asset_path(asset_id)
    return {
        **item,
        "available": path.exists(),
        "path": str(path),
        "video_url": f"/api/transitions/assets/{asset_id}/video",
    }


def transition_asset_path(asset_id: str) -> Path:
    item = TRANSITION_ASSET_CATALOG.get(asset_id)
    if not item:
        raise FileNotFoundError(f"Unknown transition asset: {asset_id}")
    return transition_asset_dir() / str(item["file"])
