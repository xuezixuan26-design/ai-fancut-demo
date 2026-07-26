from __future__ import annotations

from html import escape
from pathlib import Path
from typing import Any

from app.models.schemas import ProjectState
from app.services.aspect_ratio import output_size
from app.utils.file_utils import project_asset_dir, project_dir
from app.utils.json_utils import write_json


API_BASE = "http://127.0.0.1:8000"


def export_visual_layers_project(state: ProjectState) -> dict[str, Any]:
    """Export a HyperFrames-ready composition from the current fancut timeline."""
    timeline = state.timeline or {}
    items = timeline.get("timeline", []) or []
    if not items:
        raise ValueError("Timeline not generated")

    export_dir = project_dir(state.project_id) / "hyperframes"
    export_dir.mkdir(parents=True, exist_ok=True)
    manifest = _manifest(state, timeline, items)

    html_path = export_dir / "index.html"
    manifest_path = export_dir / "manifest.json"
    adapter_manifest_path = export_dir / "hyperframes_adapter_manifest.json"
    design_path = export_dir / "DESIGN.md"
    readme_path = export_dir / "README_HYPERFRAMES.md"

    write_json(manifest_path, manifest)
    write_json(adapter_manifest_path, _adapter_manifest(state, manifest))
    html_path.write_text(_html(state, timeline, items, manifest), encoding="utf-8")
    design_path.write_text(_design_doc(timeline), encoding="utf-8")
    readme_path.write_text(_readme(state.project_id), encoding="utf-8")

    return {
        "schema": "ai-fancut.hyperframes-render-adapter.v1",
        "project_id": state.project_id,
        "adapter": "HyperFrames Render Adapter v1",
        "html_file": str(html_path),
        "manifest_file": str(manifest_path),
        "adapter_manifest_file": str(adapter_manifest_path),
        "design_file": str(design_path),
        "readme_file": str(readme_path),
        "preview_url": f"/api/hyperframes/preview/{state.project_id}",
        "manifest_url": f"/api/hyperframes/manifest/{state.project_id}",
        "features": [
            "hyperframes_composition_contract",
            "gsap_registered_timeline",
            "finite_light_effects",
            "beat_synced_flash_layers",
            "split_screen_overlay",
            "before_after_wipe",
            "intro_outro_cards",
            "clip_info_panels",
            "render_cli_commands",
        ],
        "usage": {
            "preview_in_app": f"{API_BASE}/api/hyperframes/preview/{state.project_id}",
            "project_dir": str(project_dir(state.project_id) / "hyperframes"),
            "commands": [
                "npx hyperframes lint",
                "npx hyperframes inspect --samples 12",
                "npx hyperframes preview --port 3017",
                "npx hyperframes render --quality standard --output renders/fancut_hyperframes.mp4",
            ],
        },
    }


def _manifest(state: ProjectState, timeline: dict[str, Any], items: list[dict[str, Any]]) -> dict[str, Any]:
    width, height = output_size(timeline.get("aspect_ratio") or state.aspect_ratio)
    duration = _timeline_duration(timeline, items)
    families = []
    for item in items:
        family = _source_family(item)
        if family and family not in families:
            families.append(family)
    beats = timeline.get("beats") or {}
    strong_beats = beats.get("strong_beats") or [item.get("output_start") for item in items if item.get("beat_hit")]
    template_id = str((timeline.get("template_profile") or {}).get("template_id") or "")
    is_contrast = template_id == "contrast_special"
    manifest = {
        "project_id": state.project_id,
        "width": width,
        "height": height,
        "aspect_ratio": timeline.get("aspect_ratio") or state.aspect_ratio,
        "duration": duration,
        "style": timeline.get("style") or timeline.get("title") or "AI Fancut",
        "title": timeline.get("title") or "AI Fancut",
        "template_id": template_id,
        "source_families": families,
        "clip_count": len(items),
        "strong_beats": [round(float(beat), 3) for beat in strong_beats if _is_number(beat)][:64],
        "visual_layers": {
            "subtitle": False,
            "light_effects": True,
            "split_screen": len(families) >= 2 and not is_contrast,
            "before_after_wipe": len(families) >= 2 and not is_contrast,
            "info_panels": not is_contrast,
            "intro_outro": not is_contrast,
            "gsap_timeline": True,
            "three_lottie_reserved": True,
        },
        "render_contract": {
            "root_composition": "ai-fancut-hyperframes",
            "html_is_source": True,
            "requires_backend_asset_server": API_BASE,
            "no_infinite_animation": True,
            "registered_timeline": "window.__timelines['ai-fancut-hyperframes']",
        },
    }
    if is_contrast:
        bridge_item = next((item for item in items if item.get("transition") == "zoom_spin_flash"), {})
        bridge_instruction = bridge_item.get("transition_instruction") or {}
        bridge_match = (bridge_item.get("contrast_edit") or {}).get("bridge_match") or timeline.get("contrast_bridge_match") or {}
        manifest["contrast_special"] = {
            "knowledge_version": "contrast-special.part2.v1",
            "composition_mode": "two_part_single_bridge",
            "setup_role": "first_upload_setup",
            "reveal_role": "second_upload_reveal",
            "bridge": {
                "type": "zoom_spin_flash",
                "time": float(bridge_item.get("output_start") or 0),
                "duration": float(bridge_instruction.get("duration") or 0.63),
                "match": bridge_match,
            },
            "feature_pipeline": {
                "hard_filter": "structured_labels",
                "pair_ranking": "contrast_matcher",
                "endpoint_rule": "setup_tail_to_reveal_head",
                "pending_features": bridge_match.get("pending_features", []),
            },
            "hyperframes_policy": {
                "setup_internal": "hard_cut",
                "reveal_internal": "hard_cut",
                "main_transition_count": 1,
                "captions": False,
                "info_panels": False,
                "intro_outro_cards": False,
                "audio_track": "separate",
            },
        }
    return manifest


def _adapter_manifest(state: ProjectState, manifest: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema": "ai-fancut.hyperframes-render-adapter-manifest.v1",
        "project_id": state.project_id,
        "composition": "index.html",
        "design": "DESIGN.md",
        "width": manifest["width"],
        "height": manifest["height"],
        "duration": manifest["duration"],
        "asset_server": API_BASE,
        "validation": {
            "lint": "npx hyperframes lint",
            "inspect": "npx hyperframes inspect --samples 12",
            "preview": "npx hyperframes preview --port 3017",
            "render": "npx hyperframes render --quality standard --output renders/fancut_hyperframes.mp4",
        },
        "integration_plan": [
            "Use ffmpeg renderer for the base edit.",
            "Use HyperFrames Adapter v1 for visual overlays, intro/outro, split and light layers.",
            "After HyperFrames render succeeds, optionally composite the rendered overlay/final video back into the main output pipeline.",
        ],
    }


def _html(state: ProjectState, timeline: dict[str, Any], items: list[dict[str, Any]], manifest: dict[str, Any]) -> str:
    if manifest.get("template_id") == "contrast_special":
        return _contrast_html(state, timeline, items, manifest)
    width = int(manifest["width"])
    height = int(manifest["height"])
    duration = float(manifest.get("duration") or 0)
    title = escape(str(timeline.get("title") or "AI Fancut"))
    style = escape(str(timeline.get("style") or timeline.get("color_grade") or "visual edit"))
    clips = "\n".join(_clip_section(state, item, index) for index, item in enumerate(items))
    flashes = "\n".join(_flash_layer(item, index) for index, item in enumerate(items) if item.get("beat_hit") or item.get("transition") != "hard_cut")
    panels = "\n".join(_info_panel(item, index) for index, item in enumerate(items[:10]))
    transitions = "\n".join(_transition_plate(item, index) for index, item in enumerate(items[1:12], start=1))
    split_enabled = "true" if (manifest.get("visual_layers") or {}).get("split_screen") else "false"
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{title}</title>
  <script src="https://cdn.jsdelivr.net/npm/gsap@3.12.5/dist/gsap.min.js"></script>
  <style>
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: #050709;
      color: #f7fbff;
      font-family: Inter, "Microsoft YaHei", system-ui, sans-serif;
    }}
    [data-composition-id="ai-fancut-hyperframes"] {{
      position: relative;
      width: {width}px;
      height: {height}px;
      overflow: hidden;
      background: #050709;
      isolation: isolate;
    }}
    .clip {{
      position: absolute;
      inset: 0;
      overflow: hidden;
      background: #050709;
      opacity: 0;
    }}
    .clip {{
      width: 100%;
      height: 100%;
      object-fit: cover;
      transform-origin: 50% 42%;
      filter: contrast(1.08) saturate(1.03) brightness(1.02);
    }}
    .clip.contain {{ object-fit: contain; background: #050709; }}
    .setup {{ filter: contrast(1.02) saturate(.9) brightness(.96); }}
    .reveal {{ filter: contrast(1.16) saturate(1.1) brightness(1.04); }}
    .climax {{ filter: contrast(1.2) saturate(1.12) brightness(1.05); }}
    .light-sweep, .beat-flash, .transition-plate, .split-wipe, .intro-card, .outro-card, .info-panel {{
      position: absolute;
      pointer-events: none;
      z-index: 20;
    }}
    .light-sweep {{
      inset: -18%;
      opacity: 0;
      mix-blend-mode: screen;
      background:
        radial-gradient(circle at 20% 18%, rgba(235, 255, 255, .42), rgba(235, 255, 255, 0) 18%),
        linear-gradient(112deg, rgba(255,255,255,0) 0%, rgba(255,255,255,.22) 44%, rgba(255,255,255,0) 59%);
    }}
    .beat-flash {{
      inset: 0;
      opacity: 0;
      background: rgba(255,255,255,.72);
      mix-blend-mode: screen;
    }}
    .transition-plate {{
      inset: 0;
      opacity: 0;
      background: linear-gradient(100deg, rgba(255,255,255,0) 0%, rgba(255,255,255,.86) 48%, rgba(255,255,255,0) 58%);
      mix-blend-mode: screen;
    }}
    .split-wipe {{
      inset: 0;
      opacity: 0;
      z-index: 18;
      background: linear-gradient(90deg, rgba(0,0,0,.35) 0 48.8%, rgba(255,255,255,.78) 49.4% 50.2%, rgba(255,255,255,.08) 50.8% 100%);
      mix-blend-mode: overlay;
    }}
    .intro-card, .outro-card {{
      inset: 0;
      z-index: 40;
      display: grid;
      place-items: center;
      padding: 96px;
      background: radial-gradient(circle at 50% 44%, rgba(255,255,255,.14), rgba(5,7,9,.94) 68%);
    }}
    .intro-card b, .outro-card b {{
      max-width: 86%;
      text-align: center;
      font-size: 72px;
      line-height: .95;
      letter-spacing: 0;
      text-transform: uppercase;
    }}
    .intro-card small, .outro-card small {{
      display: block;
      margin-top: 18px;
      color: rgba(247,251,255,.72);
      font-size: 22px;
      font-weight: 500;
      text-transform: none;
    }}
    .info-panel {{
      right: 44px;
      bottom: 44px;
      z-index: 32;
      width: min(360px, 42%);
      border: 1px solid rgba(247,251,255,.22);
      border-radius: 8px;
      padding: 16px;
      background: rgba(5, 7, 9, .58);
      backdrop-filter: blur(18px);
      opacity: 0;
    }}
    .info-panel b {{ display: block; font-size: 18px; line-height: 1.2; }}
    .info-panel span {{ display: block; margin-top: 8px; color: rgba(247,251,255,.7); font-size: 15px; }}
    .adapter-mark {{
      position: absolute;
      left: 28px;
      top: 24px;
      z-index: 34;
      color: rgba(247,251,255,.62);
      font-size: 15px;
      letter-spacing: .08em;
      text-transform: uppercase;
    }}
  </style>
</head>
<body>
  <div data-composition-id="ai-fancut-hyperframes" data-width="{width}" data-height="{height}" data-duration="{duration:.3f}">
{clips}
    <div class="split-wipe" data-enabled="{split_enabled}"></div>
    <div class="light-sweep"></div>
{flashes}
{transitions}
{panels}
    <div class="adapter-mark">HyperFrames Adapter v1</div>
    <div class="intro-card"><b>{title}<small>{style}</small></b></div>
    <div class="outro-card"><b>Memory Lock<small>{duration:.1f}s / {escape(str(manifest.get("aspect_ratio")))}</small></b></div>
  </div>
  <script>
    window.__timelines = window.__timelines || {{}};
    const duration = {duration:.3f};
    const clips = Array.from(document.querySelectorAll("video.clip"));
    clips.forEach((video) => {{
      video.muted = true;
      video.playsInline = true;
      video.preload = "metadata";
    }});

    function buildGsapTimeline() {{
      const tl = gsap.timeline({{ paused: true }});
      tl.from(".intro-card b", {{ y: 46, opacity: 0, scale: .96, duration: .68, ease: "power3.out" }}, .16);
      tl.to(".intro-card", {{ opacity: 0, scale: 1.04, duration: .42, ease: "power2.inOut" }}, 1.46);
      tl.from(".adapter-mark", {{ y: -16, opacity: 0, duration: .4, ease: "power2.out" }}, .22);
      clips.forEach((clip) => {{
        const start = Number(clip.dataset.start || 0);
        const dur = Number(clip.dataset.duration || 1);
        tl.fromTo(clip, {{ opacity: 0, scale: 1.012 }}, {{ opacity: 1, scale: 1, duration: Math.min(.22, dur * .2), ease: "power2.out" }}, start);
        tl.to(clip, {{ opacity: 0, duration: Math.min(.18, dur * .2), ease: "power2.in" }}, start + Math.max(.02, dur - .18));
        tl.from(clip, {{ scale: .99, xPercent: -.8, duration: dur, ease: "sine.inOut" }}, start);
        tl.to(clip, {{ scale: 1.055, xPercent: .8, duration: dur, ease: "sine.inOut" }}, start);
      }});
      document.querySelectorAll(".beat-flash").forEach((flash) => {{
        const at = Number(flash.dataset.at || 0);
        tl.fromTo(flash, {{ opacity: 0 }}, {{ opacity: .72, duration: .045, ease: "power4.out" }}, at);
        tl.to(flash, {{ opacity: 0, duration: .16, ease: "power2.out" }}, at + .045);
      }});
      document.querySelectorAll(".transition-plate").forEach((plate) => {{
        const at = Number(plate.dataset.at || 0);
        tl.fromTo(plate, {{ opacity: 0, xPercent: -110 }}, {{ opacity: .8, xPercent: 0, duration: .18, ease: "power3.out" }}, at);
        tl.to(plate, {{ opacity: 0, xPercent: 110, duration: .2, ease: "power3.in" }}, at + .18);
      }});
      document.querySelectorAll(".info-panel").forEach((panel) => {{
        const at = Number(panel.dataset.at || 0);
        tl.fromTo(panel, {{ opacity: 0, y: 18 }}, {{ opacity: 1, y: 0, duration: .34, ease: "power2.out" }}, at);
        tl.to(panel, {{ opacity: 0, y: -8, duration: .28, ease: "power2.in" }}, at + .95);
      }});
      const lightRepeats = Math.max(0, Math.ceil(duration / 2.8) - 1);
      tl.fromTo(".light-sweep", {{ opacity: 0, xPercent: -10 }}, {{ opacity: .72, xPercent: 9, duration: 1.4, repeat: lightRepeats, yoyo: true, ease: "sine.inOut" }}, .9);
      if ({split_enabled}) {{
        tl.fromTo(".split-wipe", {{ opacity: 0, xPercent: -8 }}, {{ opacity: .56, xPercent: 8, duration: .68, ease: "power2.inOut" }}, Math.max(2.0, duration * .32));
        tl.to(".split-wipe", {{ opacity: 0, duration: .45, ease: "sine.inOut" }}, Math.max(2.9, duration * .42));
      }}
      tl.fromTo(".outro-card", {{ opacity: 0, scale: 1.04 }}, {{ opacity: 1, scale: 1, duration: .58, ease: "power2.out" }}, Math.max(0, duration - 1.1));
      tl.to(".outro-card b", {{ opacity: 0, y: -18, duration: .34, ease: "power2.in" }}, Math.max(0, duration - .36));
      return tl;
    }}

    function startDirectPreview() {{
      const intro = document.querySelector(".intro-card");
      const outro = document.querySelector(".outro-card");
      const light = document.querySelector(".light-sweep");
      const flashes = Array.from(document.querySelectorAll(".beat-flash"));
      const plates = Array.from(document.querySelectorAll(".transition-plate"));
      const panels = Array.from(document.querySelectorAll(".info-panel"));
      let active = null;
      const startedAt = performance.now();

      function setOpacity(el, value) {{
        if (el) el.style.opacity = String(value);
      }}

      function tick(now) {{
        const t = ((now - startedAt) / 1000) % Math.max(duration, .1);
        setOpacity(intro, t < 1.55 ? 1 : 0);
        setOpacity(outro, t > duration - 1.1 ? 1 : 0);
        setOpacity(light, t > .9 && t < duration - .6 ? .42 + Math.sin(t * 2.1) * .18 : 0);

        flashes.forEach((flash) => {{
          const at = Number(flash.dataset.at || 0);
          setOpacity(flash, t >= at && t < at + .12 ? .62 * (1 - ((t - at) / .12)) : 0);
        }});
        plates.forEach((plate) => {{
          const at = Number(plate.dataset.at || 0);
          const on = t >= at && t < at + .38;
          setOpacity(plate, on ? .58 : 0);
          if (on) plate.style.transform = `translateX(${{-90 + ((t - at) / .38) * 180}}%)`;
        }});
        panels.forEach((panel) => {{
          const at = Number(panel.dataset.at || 0);
          setOpacity(panel, t >= at && t < at + 1.0 ? 1 : 0);
        }});

        let current = null;
        clips.forEach((clip) => {{
          const start = Number(clip.dataset.start || 0);
          const dur = Number(clip.dataset.duration || 1);
          const local = t - start;
          const on = local >= 0 && local < dur;
          clip.style.opacity = on ? "1" : "0";
          clip.style.zIndex = on ? "10" : "0";
          clip.style.transform = on ? `scale(${{1 + Math.min(local / Math.max(dur, .1), 1) * .045}}) translateX(${{(-.8 + local / Math.max(dur, .1) * 1.6).toFixed(3)}}%)` : "";
          if (on) current = clip;
        }});

        if (current && current !== active) {{
          if (active) active.pause();
          active = current;
          const mediaStart = Number(active.dataset.mediaStart || 0);
          try {{ active.currentTime = mediaStart; }} catch (_) {{}}
          active.play().catch(() => {{}});
        }}
        requestAnimationFrame(tick);
      }}
      requestAnimationFrame(tick);
    }}

    if (window.gsap && window.gsap.timeline) {{
      window.__timelines["ai-fancut-hyperframes"] = buildGsapTimeline();
    }} else {{
      window.__timelines["ai-fancut-hyperframes"] = {{ duration: () => duration }};
    }}
    startDirectPreview();
  </script>
</body>
</html>
"""


def _contrast_html(state: ProjectState, timeline: dict[str, Any], items: list[dict[str, Any]], manifest: dict[str, Any]) -> str:
    width = int(manifest["width"])
    height = int(manifest["height"])
    duration = float(manifest.get("duration") or 0)
    contrast = manifest.get("contrast_special") or {}
    bridge = contrast.get("bridge") or {}
    bridge_time = float(bridge.get("time") or 0)
    bridge_duration = float(bridge.get("duration") or 0.63)
    bridge_match = bridge.get("match") or {}
    transition_score = float(bridge_match.get("transition_score") or 0)
    clips = "\n".join(_contrast_clip_section(state, item, index) for index, item in enumerate(items))
    bridge_index = next((index for index, item in enumerate(items) if item.get("transition") == "zoom_spin_flash"), -1)
    audio = ""
    if state.bgm:
        bgm = escape(str(state.bgm))
        audio = f'''    <audio
      id="bgm-track"
      data-start="0"
      data-duration="{duration:.3f}"
      data-track-index="3"
      data-volume="1"
      src="{API_BASE}/api/hyperframes/asset/{state.project_id}/{bgm}"
      crossorigin="anonymous"
    ></audio>'''
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Contrast Special</title>
  <script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
  <style>
    * {{ box-sizing: border-box; }}
    html, body {{ margin: 0; width: 100%; height: 100%; overflow: hidden; background-color: #07080a; }}
    [data-composition-id="ai-fancut-hyperframes"] {{
      position: relative;
      width: {width}px;
      height: {height}px;
      overflow: hidden;
      isolation: isolate;
      background-color: #07080a;
    }}
    .contrast-clip {{
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      object-fit: cover;
      transform-origin: 50% 44%;
      background-color: #07080a;
      opacity: 1;
    }}
    .contrast-clip.contain {{ object-fit: contain; }}
    .contrast-clip.setup-a {{ filter: saturate(.90) contrast(.95) brightness(.98) sepia(.04); }}
    .contrast-clip.reveal-b {{ filter: saturate(1.12) contrast(1.18) brightness(1.03); }}
    .bridge-flash,
    .bridge-ring {{
      position: absolute;
      inset: 0;
      pointer-events: none;
      opacity: 0;
    }}
    .bridge-flash {{
      z-index: 20;
      background-color: #f4f7fb;
      mix-blend-mode: screen;
      transform-origin: 50% 50%;
    }}
    .bridge-ring {{
      z-index: 21;
      inset: 9%;
      border: 8px solid rgba(244, 247, 251, .78);
      box-shadow: 0 0 64px rgba(233, 56, 79, .52), inset 0 0 52px rgba(244, 247, 251, .34);
      transform-origin: 50% 50%;
    }}
  </style>
</head>
<body>
  <div
    data-composition-id="ai-fancut-hyperframes"
    data-start="0"
    data-duration="{duration:.3f}"
    data-track-index="0"
    data-width="{width}"
    data-height="{height}"
    data-template="contrast_special"
    data-knowledge-version="contrast-special.part2.v1"
  >
{clips}
    <div
      class="bridge-flash"
      data-start="{max(0.0, bridge_time - 0.08):.3f}"
      data-duration="{bridge_duration:.3f}"
      data-track-index="1"
      data-layout-ignore
    ></div>
    <div
      class="bridge-ring"
      data-start="{max(0.0, bridge_time - 0.08):.3f}"
      data-duration="{bridge_duration:.3f}"
      data-track-index="2"
      data-transition-score="{transition_score:.4f}"
      data-layout-ignore
    ></div>
{audio}
  </div>
  <script>
    window.__timelines = window.__timelines || {{}};
    const duration = {duration:.3f};
    const bridgeTime = {bridge_time:.3f};
    const bridgeDuration = {bridge_duration:.3f};
    const bridgeIndex = {bridge_index};
    const clips = Array.from(document.querySelectorAll("video.contrast-clip"));
    const tl = gsap.timeline({{ paused: true }});

    clips.forEach((clip, index) => {{
      const start = Number(clip.dataset.start || 0);
      const clipDuration = Number(clip.dataset.duration || 1);
      if (index === bridgeIndex) {{
        tl.from(clip, {{ opacity: 0, duration: .10, ease: "expo.out" }}, start + .02);
      }} else {{
        const fromScale = clip.dataset.sourceRole === "first_upload_setup" ? .985 : 1.035;
        const fromY = clip.dataset.sourceRole === "first_upload_setup" ? 8 : -6;
        tl.from(clip, {{
          opacity: 0,
          scale: fromScale,
          y: fromY,
          duration: Math.min(.28, clipDuration * .3),
          ease: index % 3 === 0 ? "power3.out" : index % 3 === 1 ? "sine.out" : "expo.out"
        }}, start + .08);
      }}
    }});

    const outgoing = bridgeIndex > 0 ? clips[bridgeIndex - 1] : null;
    const incoming = bridgeIndex >= 0 ? clips[bridgeIndex] : null;
    if (outgoing && incoming) {{
      tl.to(outgoing, {{
        scale: 1.24,
        rotation: 5,
        filter: "blur(5px) brightness(1.45)",
        duration: .24,
        ease: "power4.in"
      }}, Math.max(0, bridgeTime - .22));
      tl.from(incoming, {{
        scale: 1.22,
        rotation: -5,
        filter: "blur(7px) brightness(1.6)",
        duration: .32,
        ease: "expo.out"
      }}, bridgeTime);
    }}
    tl.fromTo(".bridge-flash", {{ opacity: 0, scale: .82 }}, {{ opacity: .96, scale: 1.08, duration: .12, ease: "power4.out" }}, Math.max(0, bridgeTime - .06));
    tl.to(".bridge-flash", {{ opacity: 0, scale: 1.34, duration: Math.max(.18, bridgeDuration - .12), ease: "power2.out" }}, bridgeTime + .06);
    tl.fromTo(".bridge-ring", {{ opacity: 0, scale: .24, rotation: -18 }}, {{ opacity: .78, scale: 1.06, rotation: 7, duration: .18, ease: "expo.out" }}, Math.max(0, bridgeTime - .04));
    tl.to(".bridge-ring", {{ opacity: 0, scale: 1.42, rotation: 16, duration: Math.max(.18, bridgeDuration - .18), ease: "power3.out" }}, bridgeTime + .14);

    const finalClip = clips[clips.length - 1];
    if (finalClip) {{
      tl.to(finalClip, {{ opacity: 0, scale: 1.025, duration: .32, ease: "sine.in" }}, Math.max(0, duration - .32));
    }}
    window.__timelines["ai-fancut-hyperframes"] = tl;
  </script>
</body>
</html>
"""


def _contrast_clip_section(state: ProjectState, item: dict[str, Any], index: int) -> str:
    start = float(item.get("output_start") or 0)
    end = float(item.get("output_end") or start + 1)
    duration = max(0.1, end - start)
    source = escape(str(item.get("source") or ""))
    media_start = max(0.0, float(item.get("start") or 0))
    source_role = str(item.get("source_role") or "")
    role_class = "setup-a" if source_role.startswith("first_upload") else "reveal-b"
    fit_class = "contain" if item.get("subject_fit_mode") == "contain" else "cover"
    src = f"{API_BASE}/api/hyperframes/asset/{state.project_id}/{source}"
    return f'''    <video
      id="contrast-clip-{index + 1:03d}"
      class="contrast-clip {role_class} {fit_class}"
      data-start="{start:.3f}"
      data-duration="{duration:.3f}"
      data-track-index="0"
      data-media-start="{media_start:.3f}"
      data-source-role="{escape(source_role)}"
      src="{src}"
      muted
      playsinline
      crossorigin="anonymous"
    ></video>'''


def _clip_section(state: ProjectState, item: dict[str, Any], index: int) -> str:
    start = float(item.get("output_start") or 0)
    end = float(item.get("output_end") or start + 1)
    duration = max(0.1, end - start)
    source = escape(str(item.get("source") or ""))
    media_start = max(0.0, float(item.get("start") or 0))
    role = str(item.get("role") or "clip")
    role_class = _role_class(item, index)
    fit_class = "contain" if item.get("subject_fit_mode") == "contain" else "cover"
    src = f"{API_BASE}/api/hyperframes/asset/{state.project_id}/{source}"
    return f"""    <video
      id="clip-{index + 1:03d}"
      class="clip {role_class} {fit_class}"
      data-start="{start:.3f}"
      data-duration="{duration:.3f}"
      data-track-index="0"
      data-media-start="{media_start:.3f}"
      data-role="{escape(role)}"
      src="{src}"
      muted
      playsinline
      crossorigin="anonymous"
    ></video>"""


def _flash_layer(item: dict[str, Any], index: int) -> str:
    at = float(item.get("output_start") or 0)
    return f'    <div class="beat-flash" data-at="{at:.3f}" data-flash-id="beat-{index + 1:03d}"></div>'


def _transition_plate(item: dict[str, Any], index: int) -> str:
    at = max(0.0, float(item.get("output_start") or 0) - 0.12)
    transition = escape(str(item.get("transition") or "hard_cut"))
    return f'    <div class="transition-plate" data-at="{at:.3f}" data-transition="{transition}"></div>'


def _info_panel(item: dict[str, Any], index: int) -> str:
    at = float(item.get("output_start") or 0) + 0.12
    role = escape(str(item.get("role") or "clip"))
    effect = escape(str(item.get("effect") or "visual"))
    transition = escape(str(item.get("transition") or "hard_cut"))
    return f"""    <aside class="info-panel" data-at="{at:.3f}">
      <b>{role}</b><span>{effect} / {transition}</span>
    </aside>"""


def _role_class(item: dict[str, Any], index: int) -> str:
    role = str(item.get("role") or "")
    section = str(item.get("music_section") or "")
    if "climax" in role or section == "drop":
        return "climax"
    if "reveal" in role or index > 4:
        return "reveal"
    return "setup"


def _timeline_duration(timeline: dict[str, Any], items: list[dict[str, Any]]) -> float:
    if timeline.get("target_duration"):
        return round(float(timeline["target_duration"]), 3)
    if not items:
        return 0.0
    return round(max(float(item.get("output_end") or 0) for item in items), 3)


def _source_family(item: dict[str, Any]) -> str:
    if item.get("source_family"):
        return str(item["source_family"])
    source = str(item.get("source") or "")
    return source.split("_", 1)[1] if "_" in source else source


def _is_number(value: Any) -> bool:
    try:
        float(value)
        return True
    except (TypeError, ValueError):
        return False


def _design_doc(timeline: dict[str, Any]) -> str:
    template_id = str((timeline.get("template_profile") or {}).get("template_id") or "")
    if template_id == "contrast_special":
        return """# HyperFrames Visual Identity

## Style Prompt
An identity-preserving contrast edit that moves from restrained private or archival footage into a sharp adult stage reveal. The footage remains full-frame and dominant. The only decorative event is one overexposed zoom-spin bridge at the A-to-B turn; there are no captions, labels, intro cards, or repeated transition motifs.

## Colors
- Canvas: #07080a
- Setup warmth: #d9c2a7
- Reveal white: #f4f7fb
- Stage accent: #e9384f

## Typography
- No visible text is rendered in the contrast composition.

## Motion
- Setup clips enter with restrained micro-push movement.
- Reveal clips enter with firmer scale energy.
- The A-to-B bridge is the only main transition and lasts 0.58-0.68 seconds.
- The bridge owns the outgoing motion; clips do not fade before it.
- The final reveal clip may fade at the end.

## What NOT to Do
- No subtitles, metadata panels, intro cards, or outro cards.
- No extra crossfades, wipes, light sweeps, or repeated flashes.
- No manual video play, pause, or seek calls.
- No random or infinite animation.
- Do not flatten the setup/reveal color difference.
"""
    return f"""# HyperFrames Visual Identity

## Style Prompt
High-contrast idol edit overlay system for short-form video. The base footage stays dominant; visual layers add cold clean light, restrained white flashes, split-wipe comparison energy, and compact editorial metadata panels. No subtitles.

## Colors
- Canvas black: #050709
- Clean white: #f7fbff
- Ice rim light: #dff9ff
- Soft coral accent: #ff6f61
- Panel glass: rgba(5, 7, 9, .58)

## Typography
- Microsoft YaHei, system-ui, sans-serif
- Large cards use uppercase, compact panels use 15-18px labels.

## Motion
- GSAP timeline is the source of motion truth.
- Beat flashes are 0.045s peak plus 0.16s decay.
- Light sweeps are finite repeats based on duration, never infinite.
- Scene exits are handled by transition plates, not early clip fade-outs.

## What NOT to Do
- No captions or lyric subtitles.
- No infinite animation loops.
- No decorative text blocks that cover faces.
- No heavy warm/yellow full-screen filter.
- No random animation or Date.now timing.

## Source Timeline
- Title: {timeline.get("title") or "AI Fancut"}
- Style: {timeline.get("style") or timeline.get("color_grade") or "visual edit"}
"""


def _readme(project_id: str) -> str:
    return f"""# HyperFrames Render Adapter v1

This folder is generated from the AI Fancut timeline.

## What It Does
- Converts timeline clips into a HyperFrames-compatible `index.html`.
- Adds GSAP-controlled visual layers: light sweeps, beat flashes, split wipe, intro/outro, and info panels.
- Keeps subtitles disabled.
- Uses `{API_BASE}` as the local asset server for raw video clips.

## How To Use
1. Keep the backend running:
   `cd C:\\Users\\Lenovo\\Desktop\\jianji\\ai-fancut-demo\\backend`
   `.venv\\Scripts\\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000`

2. Open the in-app preview:
   `{API_BASE}/api/hyperframes/preview/{project_id}`

3. From this folder, run HyperFrames checks:
   `npx hyperframes lint`
   `npx hyperframes inspect --samples 12`

4. Preview in HyperFrames Studio:
   `npx hyperframes preview --port 3017`
   Then open `http://localhost:3017/#project/hyperframes`

5. Render:
   `npx hyperframes render --quality standard --output renders/fancut_hyperframes.mp4`

## Current v1 Scope
This is a render adapter, not yet the main renderer. The ffmpeg renderer still produces the base edit. HyperFrames v1 is for visual layer rendering and experimentation. A later v2 can composite a transparent WebM overlay back onto the ffmpeg output.
"""


def visual_export_path(project_id: str) -> Path:
    return project_dir(project_id) / "hyperframes" / "index.html"


def visual_manifest_path(project_id: str) -> Path:
    return project_dir(project_id) / "hyperframes" / "manifest.json"


def visual_asset_path(project_id: str, filename: str) -> Path:
    safe_name = Path(filename).name
    raw_path = project_asset_dir("raw_videos", project_id) / safe_name
    if raw_path.exists():
        return raw_path
    return project_asset_dir("bgm", project_id) / safe_name
