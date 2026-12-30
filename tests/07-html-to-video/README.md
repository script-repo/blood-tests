# Test 07: HTML/CSS Motion to Video (`bloodmotion` vs Remotion)

Renders an identical 10-second, 1920×1080, 30 fps (300 frames) H.264 MP4 composition featuring a dark gradient backdrop, typography, 4 animated metric bars, a rotating inline SVG geometric emblem, and a progress bar.

## Implementations
- **bloodmotion 0.5.0** ([bikinmotion/bloodmotion](https://github.com/bikinmotion/bloodmotion), Apache-2.0): standalone HTML/CSS/SVG renderer with no browser. Renders `comp/index.html` via `bloodmotion render comp/ -o out.mp4 -f 30 --no-cache -q standard --quiet`.
- **Remotion 4.0.552** ([remotion.dev](https://www.remotion.dev/)): React + headless Chromium (Playwright Chrome for Testing). Renders `remotion/index.jsx` via `remotion render --codec=h264`.
  - _License note:_ Remotion is free for individuals and small teams (commercial license required for larger companies). Not vendored in this repo.

## Verification & Visual Parity
- Both outputs are validated with `ffprobe` for exact resolution (1920×1080), frame count (300), duration (10.000 s), and codec (H.264).
- Frame at `t = 5.0 s` is extracted from both MP4s and compared via `ffmpeg` SSIM/PSNR.
- Downscaled 960×540 comparison frames are committed in `samples/`:
  - `samples/frame_5s_bloodmotion.png`
  - `samples/frame_5s_remotion.png`

## Running
```bash
bash tests/07-html-to-video/run.sh
```
