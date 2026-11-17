# photo_match

Measured photo-to-model loop. Replaces "looks similar" with numbers.

1. Fit the camera to the photo (eye, target, true vertical fov). Save as `camera.json`.
2. Trace each visible part of the photo as a polygon in photo pixels (use gridded crops). Save `trace.json` (`order` = back to front, so only visible parts are scored). Store photos and traces on A:, never in git.
3. Map each trace name to the generator part names (`partmap.json`).
4. `python photo_match.py iou camera.json ops.json trace.json partmap.json photo.png overlay.png` prints IoU per part and writes an overlay (green = photo trace, red = model).
5. Change the generator dimensions and re-run until each major part reaches IoU >= 0.85. Use `Camera.on_plane_z / on_plane_y` to back-project a pixel onto a known plane (floor contact, tabletop). Grazing rays are ill-conditioned: prefer forward projection to check a guess.
6. Surface check: `patch_stats(photo_rgb, mask)` and the same on the model render give mean RGB, std, high-pass contrast and texture pitch. Compare them.

Test: `python tools/photo_match/test_photo_match.py`. See `docs/PHOTO_MATCH.md`.
