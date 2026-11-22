# End still for measured-cut (brief only)

Decision 29 keeps plain local image-to-video as the standard route. First/last-frame is an optional later step, and the clip schema requires `source.end_still` to be a file that already exists before a sheet may use route `first_last_frame`. This page says how that still could be made. It does not make one.

## What would change

Start from the locked still `game/art/concepts/cards/measured_cut-locked.jpg` (register row 51). Do not edit that file.

The end frame of beat `blade-ready` is the same woman, the same costume, and the same room. The only pose change is a small one: her right wrist has tilted a little further along the line the hand already points, and the small pocket dagger is still shorter than her open hand. Her right elbow stays where it is. Her free left hand stays open, still, and separate from the skirt. The camera does not move.

Take 1 showed why the delta has to stay that small. A 4-second pull-and-extend turned the dagger into a long reach and swept the right arm across the body, and the left hand merged into the skirt. An end still that already shows a long reach or a new arm position would lock that failure in. A large pose change belongs in a second clip, not in this end frame.

## Which tool

Paint it in Krita from a copy of the locked JPEG. The lock is a conversation concept, not a ComfyUI render, so a paint-over is the path that keeps the pixels the owner already accepted. Change only the right wrist and the dagger's position along its existing line. Leave the face, hair, costume, left hand, and room untouched.

A local ComfyUI img2img from that same JPEG is a second option, at a low denoise, on the stills graph, and only if the owner asks for it. Review the result against the lock before it is named `source.end_still`. Do not use a hosted image service, and do not use the Wan video graph to invent the end frame. Wan is the clip route, not the still route.

## How it stays on-model

Save the copy beside the lock under a new name. Leave it unregistered and unlocked until the owner accepts it. Before anyone sets `source.end_still`:

- One woman, the same costume and the same room.
- One pocket dagger, still shorter than her open hand, still on the same side of her body.
- Left hand empty and separate from the skirt.
- No second held object and no camera move.
- The stills drift, smear, recolour, and desat report against the locked JPEG. The end still should sit close to the lock. The difference is the wrist tilt only. Thresholds.md scores a first/last-frame take's last sampled frame against this approved end still, so a drifted end still becomes the wrong target.

Register row 51 has no content-tier word. The T0 sentence on that row is the pipeline recipe for `card.measured_cut.art.json`. Decision 27 says this still may be linked. Kimi and Mistral own that reading for any new row.

When the file exists and the owner has accepted it, a sheet can set route `first_last_frame` and `source.end_still` to the new path. Until then the measured-cut sheet stays `local_i2v`.
