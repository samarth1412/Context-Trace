# Reproducible demo videos

## Atlas returns in 30 seconds

[Walkthrough](atlas-walkthrough.mp4) · [Captions](atlas-walkthrough.vtt) ·
[Recording script](../../../scripts/record_walkthrough.py)

The [link preview](../contexttrace-preview.png) renders the homepage at 1200×630.
The silent clip shows six five-second views. It captures the local product
page and dashboard in Chrome, then renders the actual comparison results
from the SDK. The data comes from the synthetic returns policy.

From the repository root with Chrome installed, run

```bash
python -m pip install ./packages/contexttrace playwright imageio-ffmpeg
python scripts/build_link_preview.py
python scripts/record_walkthrough.py
python scripts/build_trial_kit.py
python scripts/check_showcase.py
```

## ContextTrace in 32 seconds

[![Watch the ContextTrace product film](contexttrace-poster.png)](https://github.com/user-attachments/assets/304681e1-2e00-45cb-afd0-0c27c6400cce)

[Watch the film](https://github.com/user-attachments/assets/304681e1-2e00-45cb-afd0-0c27c6400cce)
· [Captions](../../../media/contexttrace-demo/captions.vtt)
· [Editable Remotion source](../../../media/contexttrace-demo)

32 seconds, 1080p, with an original ambient soundtrack. The illustrated fictional
runbook case shows a contradicted answer, a corrected trace, and a passing
regression check. The video is hosted as a GitHub attachment; only its poster
and editable source are tracked in Git. This is not a recording of a shipped GUI.

## Animated terminal walkthroughs

These two silent animated terminal demos are generated from scripted frames and ship with WebVTT captions. Each is 1280×720, 13.6 seconds, loops continuously, and uses the same public fictional cases as the investigation runner.

| Demo | Video | Captions | Story |
| --- | --- | --- | --- |
| Stale source to regression | [GIF](stale-source-to-regression.gif) | [WebVTT](stale-source-to-regression.vtt) | Supported answer → stale source → canonical repair |
| Citation failure to CI | [GIF](citation-failure-to-ci.gif) | [WebVTT](citation-failure-to-ci.vtt) | Supported claim → wrong citation → six-case gate |

Rebuild them after installing the development dependencies:

```bash
python -m pip install -r docs/assets/demos/requirements.txt
python scripts/build_growth_assets.py
```

The GIF format makes the clips playable in GitHub, package documentation, and social posts without an external host. Captions contain the complete narration for accessibility and adaptation.
