"""Replay Fancut's outfit candidate selection using synthetic annotations."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.services.frame_struct_annotation import (  # noqa: E402
    build_outfit_switch_groups_from_annotations,
)


def shot(source, timestamp, outfit, colour, *, score, occlusion=0.1):
    """Describe one candidate at a matching raised-hand motion peak."""
    return {
        "source": source,
        "frame_annotations": [
            {
                "timestamp": timestamp,
                "filter_score": score,
                "human_skeleton": {
                    "valid": True,
                    "keypoint_score_avg": 0.92,
                    "human_roi_ratio": 0.42,
                    "occlusion_ratio": occlusion,
                    "skeleton_vector": [1.0, 0.5, 0.25],
                },
                "outfit_feature": {
                    "outfit_signature": outfit,
                    "main_color_hsv": colour,
                },
                "motion_peak": {
                    "is_motion_peak": True,
                    "peak_type": "raise_hand",
                    "motion_amplitude": 0.9,
                },
            }
        ],
    }


def main():
    candidates = [
        shot("stage-a.mp4", 1.4, "red jacket", [0, 0.8, 0.8], score=90),
        shot("stage-b.mp4", 2.2, "blue jacket", [220, 0.8, 0.8], score=85),
        shot(
            "stage-c.mp4", 3.1, "green jacket", [120, 0.8, 0.8],
            score=95, occlusion=0.6,
        ),
    ]
    groups = build_outfit_switch_groups_from_annotations(candidates)
    print(json.dumps({
        "input": "synthetic frame annotations",
        "candidate_count": len(candidates),
        "groups": [
            {
                "action": group["action_name"],
                "pose_similarity_proxy": group["posture_similarity_proxy"],
                "outfit_difference_proxy": group["outfit_diff_proxy"],
                "switch_candidate_score": group["switch_candidate_score"],
                "selected": [
                    {
                        "source": clip["source"],
                        "anchor_seconds": clip["frame_annotation"]["timestamp"],
                        "outfit": clip["outfit_signature"],
                    }
                    for clip in group["clips"]
                ],
            }
            for group in groups
        ],
    }, indent=2))


if __name__ == "__main__":
    main()
