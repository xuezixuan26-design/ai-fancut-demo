from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.services.transition_asset_catalog import (
    get_transition_asset,
    list_transition_assets,
    transition_asset_path,
)
from app.services.transition_skill_catalog import get_transition_skill, list_transition_skills

router = APIRouter(tags=["transitions"])


@router.get("/transitions/assets")
def transition_assets():
    return {"items": list_transition_assets()}


@router.get("/transitions/skills")
def transition_skills():
    return {"items": list_transition_skills()}


@router.get("/transitions/skills/{skill_id}")
def transition_skill(skill_id: str):
    try:
        return get_transition_skill(skill_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/transitions/assets/{asset_id}")
def transition_asset(asset_id: str):
    try:
        return get_transition_asset(asset_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/transitions/assets/{asset_id}/video")
def transition_asset_video(asset_id: str):
    try:
        asset = get_transition_asset(asset_id)
        path = transition_asset_path(asset_id)
        if not path.exists():
            raise FileNotFoundError(f"Transition asset file not found: {asset['file']}")
        return FileResponse(
            path,
            media_type="video/mp4",
            filename=str(asset["file"]),
            headers={"Cache-Control": "no-store, max-age=0"},
        )
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
