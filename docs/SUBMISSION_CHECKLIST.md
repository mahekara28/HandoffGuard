# Submission handoff

1. Open the public project page and play the MP4 before submitting.
2. Sign in to Kaggle as Mahek and open the competition's Writeups tab.
3. Create a new writeup; copy `KAGGLE_WRITEUP.md` (under 1,500 words).
4. Choose the Gemini 4 Sprints track. Add the repository, public video, and project links in the attachment fields as well as the text.
5. The saved Kaggle draft links the public MP4 in both its description and Project Links. The optional media gallery only embeds YouTube; the video is hosted on GitHub Pages.
6. Save, inspect the preview, then press Submit before the deadline. A draft does not count.

The public project is a hosted walkthrough, not a live inference service. Do not describe the GCP architecture or an offline test as a live cloud/Gemini run.

## Stable public video URL

https://mahekara28.github.io/HandoffGuard/assets/handoffguard-demo.mp4

Replace `docs/assets/handoffguard-demo.mp4` and push to `main` to publish a new cut at the same URL. The Pages workflow deploys it automatically. Browser/CDN caches may retain an older cut briefly; refresh after deployment. Source commits preserve each submitted cut.

The default renderer omits subtitles. Use `python scripts/render_submission.py --captions` only when a captioned edition is wanted.
