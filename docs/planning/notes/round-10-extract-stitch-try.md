# Try Extract and Stitch in the desk

Status: for the owner. The backends, job kinds and routes (#198, #199, #202) and the two screens (#200, #201) are merged. The screens were written against the contract first, so some buttons may still show a stub message; Round 11 wires the rest. Restart the control server and the dashboard before trying.

Try this loop with a real episode, once, and tell me where it breaks:
1. Open `#/extract`, pick a video, set a start and end, press Extract Range (try Frame Interval, then Smart Extract).
2. Take a snapshot and a muted GIF of the range.
3. Select a few kept frames, press Send to stitcher.
4. On `#/stitch` try one layout mode and one panorama with ASP, then OpenCV.
5. Check the result opens in Review and appears in the catalog.

```ask
[
 {"id": "extract-works", "type": "single", "prompt": "Extract screen: did the extract, snapshot and GIF work from the desk?", "options": ["Yes, all of it", "Some of it", "No, mostly stubs or errors"], "other": true},
 {"id": "stitch-works", "type": "single", "prompt": "Stitch screen: did the layouts and the ASP/OpenCV panorama produce files?", "options": ["Yes, all of it", "Some of it", "No, mostly stubs or errors"], "other": true},
 {"id": "pan-quality", "type": "scale", "prompt": "Panorama result quality (ASP)", "min": 0, "max": 4, "low_label": "unusable", "high_label": "keeper", "required": false},
 {"id": "pan-quality-cv", "type": "scale", "prompt": "Panorama result quality (OpenCV)", "min": 0, "max": 4, "low_label": "unusable", "high_label": "keeper", "required": false},
 {"id": "xs-notes", "type": "text", "prompt": "What broke, felt wrong, or is missing from the Image-Toolkit version you use?", "required": false}
]
```
