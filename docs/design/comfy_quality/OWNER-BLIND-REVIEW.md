# RP-32 owner blind-review template

The owner and any humans he invites choose the criteria and record their judgments. Agents prepare the pack and check its technical integrity only. No agent supplies scores, preferences, rankings, thresholds or image-quality approval. RP-31's proposed rubric and promotion gates are not active requirements.

Copy the blank sections below into the human review pack. Leave all criteria and response fields empty until a human fills them in. Keep the private identity mapping outside that pack until the humans finish reviewing. Generated packs belong under `game/build/art_samples/<agent>/`; this document is the reusable template.

## 1. Owner setup — fill before viewing pairs

| Field | Human entry |
| --- | --- |
| Review session ID | |
| Pack revision | |
| Owner / invited human reviewers | |
| Date | |
| Purpose of this comparison | |
| Viewing instructions / display size | |
| How I want to record my response | |
| When I want identities revealed | |
| Other instructions | |

### My criteria

Add or remove rows as needed. No preset weights, quality dimensions, score scales or acceptance bars are supplied.

| Criterion ID | My criterion | What I want to examine | My response format, if any |
| --- | --- | --- | --- |
| C1 | | | |
| C2 | | | |
| C3 | | | |
| C4 | | | |
| C5 | | | |

## 2. Pair-sheet format — preparer contract for Mistral

Each pair has an opaque random pair ID and two neutral labels, **A** and **B**. Randomise the side assignment independently of variant, seed, agent and input ordering. The private mapping must reproduce the assignment; do not publish the mapping, its shuffle seed, or a link to either in the review pack. Do not put the baseline systematically on one side.

Display the full A and B frames in equal 360×576 cells, preserving aspect ratio with identical letterbox treatment. No stretch, crop-to-fill, exposure adjustment or sharpening. This is a review display size, not a new generation resolution. Retain anonymous full-resolution copies for inspection.

Below the full frames, show corresponding face and both hand crops labelled only by pair ID, side and region. Show crops at native 1:1 pixel scale, without enlarging small crops to fill a box. Pad to equal panel sizes; record crop coordinates in a neutral public crop index. If a region cannot be located, label it `region unavailable` and keep the full-frame link; do not substitute another image or silently omit the pair. Anatomical left/right or image-left/image-right must be specified consistently. Any extra regions must be shown symmetrically on A and B.

Suggested public layout:

```text
Pair <opaque ID>                       Pack <opaque revision>
                 A                    B
             full frame           full frame
             face crop            face crop
             left-hand crop       left-hand crop
             right-hand crop      right-hand crop
             full-size link        full-size link
Notes: <blank human field>
```

Use anonymous relative links such as `images/<opaque-ID>-A.png`. Public image filenames, document titles, captions, alt text, tooltips, download names and browser URLs must not name variants or their settings. Do not link to original generation paths. Re-encode review copies without embedded workflow/prompt metadata; leave source images and private provenance unchanged. Check that decoded pixels in full-resolution copies still match their sources.

The public pack contains only sheets, anonymous images/crops, neutral pack/crop indexes, this blank review form and human responses. Keep prompts, graphs, generation manifests, timing/VRAM data, settings, source hashes, filenames and mappings in a separate private directory that is not included in the public archive or served by the public viewer. Do not make the mapping merely a hidden tab or collapsed section.

The private index records pair ID, side, original path and hash, output-copy hash, variant, seed, prompt/graph/reference identifiers, crop coordinates and randomisation information. It is for traceability and later human-requested reveal, not for display during blind review. The normal developer checkout is not an access-control boundary: participants who inspect private files or recognise a previous image can become unblinded.

## 3. Human pair record — duplicate for each pair

| Field | Human entry |
| --- | --- |
| Pack revision / pair ID | |
| Reviewer / date | |
| My observations for A | |
| My observations for B | |
| My comparison or response | |
| My reasons | |
| Anything I could not judge | |
| Additional notes | |
| Did I recognise an image or learn its identity? If so, when/how? | |

| My criterion ID | A — my notes/response | B — my notes/response | Additional comparison notes |
| --- | --- | --- | --- |
| | | | |
| | | | |
| | | | |
| | | | |
| | | | |

## 4. Human recording sheet — one row per reviewer and pair

| Pack revision | Pair ID | Reviewer | Date | Human response (owner-defined format) | Notes / pair-record link | Recognition or identity exposure | Completed before reveal? |
| --- | --- | --- | --- | --- | --- | --- | --- |
| | | | | | | | |
| | | | | | | | |
| | | | | | | | |

Keep different humans' responses separate. Agents may transcribe human entries verbatim with attribution, but must not fill missing responses, calculate an unsolicited ranking or turn blank fields into failures. Preserve original responses when corrections are requested.

## 5. Reveal log — fill only when the human requests reveal

| Field | Human entry / attributed administrative record |
| --- | --- |
| Reveal requested by / when | |
| Pack revision and pairs revealed | |
| Pre-reveal responses saved at | |
| Mapping revision used | |
| Human post-reveal notes | |
| Human next action, if any | |

Keep post-reveal comments separate from the original blind responses. No automatic promotion follows a completed form.

## 6. Technical leak-audit checklist — agent may fill this section only

This checks whether the presentation exposes variant identities; it is not an image-quality review. Use `checked`, `finding`, or `not checked` with evidence. Do not claim a pack is blind based only on builder source or a filename scan.

| Check | Status | Evidence / location |
| --- | --- | --- |
| Exact public pack revision and files inventoried; private mapping stored separately | | |
| Pair IDs and A/B assignments do not encode source order, seed or variant | | |
| Every intended output has an accounted-for pair entry; missing/failed jobs disclosed privately | | |
| Public filenames, relative paths, URLs, download names and archive members are neutral | | |
| Visible labels, captions, alt text, tooltips and document titles contain no variant identity | | |
| PNG/JPEG metadata and public HTML/JSON/comments contain no prompt, workflow, source path, setting or private mapping | | |
| Viewer/network resources do not load private manifests or mappings | | |
| Full-frame cells have equal display size, preserved aspect and identical padding | | |
| Native crops have symmetric labels/scales; unavailable regions are explicit | | |
| Full-resolution review copies preserve source decoded pixels; metadata stripped only on copies | | |
| Human forms have blank criteria and judgments; no agent preference or approval is inserted | | |
| Actual rendered sheets and linked full-size images opened and inspected for identity leaks | | |

Record any technical finding with the affected file, disclosure mechanism and a concrete fix. After a repair, audit the newly numbered pack revision; human responses from an exposed revision must retain that exposure note. Recognisable visual content is an inherent limitation of this protocol, not something to alter or conceal by editing the art.
