# Ice Flower on a Frozen Lake

Procedural Python art & vertical video animation where every ice crack, translucent crystal petal, alpine ridge, aurora curtain, snowflake, star, and ambient chime is generated deterministically in code — **zero AI video models, zero stock assets**.

![Preview contact strip across all 5 acts](assets/preview.jpg)

## Visual Arc (16.5 s)
1. **Act I — Fracture & Bud (`0.0–2.8 s`)**: Radiating dark-ice cracks propagate outward from a glowing crystalline bud using an accelerating wave front (`wave`).
2. **Act II — Hero Bloom (`2.8–6.2 s`)**: Multi-tiered 3D curved translucent ice petals unfold via monotone cubic spline interpolation (`path`) with warm peach-rose refraction and a glassy ice reflection.
3. **Act III — The Lake Wakes Up (`6.2–10.6 s`)**: Perspective pullback reveals dozens of blooming ice flowers stretching across the frozen lake toward pine trees, a glowing cabin, snow-lit alpine peaks, and emerald/violet aurora borealis curtains.
4. **Act IV — Snowflake Galaxy (`10.6–14.2 s`)**: 3,600 frost particles and 110 crisp 6-armed geometric snowflakes lift into a tilted spiral vortex (`flakes`) around soft amber-peach petal embers.
5. **Act V — Heal & Closing Crystal (`14.2–16.5 s`)**: Cracks smoothly refreeze (`frost`) leaving a floating prismatic crystal cluster over twinkling stars.

The bottom panel displays scrolling, syntax-highlighted Python code with the active helper function softly illuminated in sync with each act.

## Rendering (GitHub Actions Recommended)
This repo includes [`.github/workflows/render.yml`](.github/workflows/render.yml) to offload video rendering to GitHub Actions:
- Automatically triggers on pushes modifying `ice_flower.py`, `audio.py`, or `requirements.txt`.
- Supports manual **`workflow_dispatch`** runs with custom `width`, `height`, `fps`, and `duration` (e.g. `1080×1920`).
- Uploads `out/ice_flower.mp4` (H.264 + synthesized stereo AAC ambient soundtrack) and preview PNGs as a downloadable workflow artifact (`ice-flower-video`).

## Local Usage
```bash
pip install -r requirements.txt

# Quick keyframe previews (seconds)
python ice_flower.py --preview-dir out/previews --preview-times 1.1,4.8,8.6,12.1,15.2

# Synthesize original ambient soundtrack
python audio.py --duration 16.5 --out out/ice_flower_audio.wav

# Render full MP4
python ice_flower.py --width 720 --height 1280 --fps 30 --duration 16.5 \
  --audio out/ice_flower_audio.wav --out out/ice_flower.mp4
```

## Files
- `ice_flower.py` — Vectorized NumPy + Pillow procedural scene renderer and FFmpeg pipe
- `audio.py` — Pure NumPy stereo ambient synth (arctic wind, detuned pads, ice cracks, FM glass chimes, shimmer reverb)
- `.github/workflows/render.yml` — Automated MP4 rendering on GitHub Actions
- `requirements.txt` — `numpy`, `pillow`
