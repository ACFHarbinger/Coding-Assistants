# Character 3 pale skin against a warm lock

**Date:** 2026-11-20
**Task:** sprint 8 T42. Sabine's AH29-7 lock is warm (thigh box mean 206,140,123; belly 191,127,112). The owner says she is fair. The sheet already says `pale_skin`. Find a setting that makes the skin pale and keeps the jacket red, the crop top white, and the vials purple and green. Seeds 7, 23 and 101. One change at a time. Smile, `--retries 0`. Judge by eye. Do not change the lock image.

**Result: nothing works, the lock itself must be paler.** `character-3.json` is unchanged.

## How the colour is locked in

`color_init` encodes the lock into the sample latent (`color_init_scale` 1.0 keeps that latent sharp). `color_match` then shifts the finished image toward the lock. A tag change has to fight both. Means below are the same boxes on the render scaled to the lock's 864×1152. Thigh `(200, 900, 330, 1000)`, belly `(400, 560, 520, 640)`, jacket `(228, 370, 268, 470)`, crop top `(410, 498, 500, 510)`, purple vial `(308, 728, 332, 768)`, green vial `(348, 732, 370, 775)`. Saturation is `(max-min)/max` on the thigh.

Lock: thigh 206.2, 139.8, 123.0 (sat 0.40); belly 190.7, 127.3, 112.2; jacket 140.0, 29.7, 56.4; crop top 199.2, 163.7, 159.8; purple 93.2, 48.6, 111.0; green 63.1, 82.3, 51.0.

## One change at a time

Baseline is T41's smile renders (`pale_skin`, default denoise 0.35, both colour stages on): `temp/renders/character_sheet/gemini/t41_c3/`.

| setting | seed | thigh | sat | belly | green vial by eye |
| --- | --- | --- | --- | --- | --- |
| baseline `pale_skin` | 7 | 214.8, 146.1, 128.2 | 0.40 | 201.0, 132.5, 115.9 | green, purple beside it |
| baseline | 23 | 208.7, 142.4, 124.6 | 0.40 | 199.0, 133.6, 116.7 | same |
| baseline | 101 | 208.5, 142.0, 122.0 | 0.42 | 199.6, 135.5, 117.4 | same |
| `white_skin` in the identity slot | 7 | 214.8, 146.1, 127.8 | 0.41 | 201.0, 132.1, 115.1 | same as baseline |
| `white_skin` | 23 | 208.3, 142.4, 124.5 | 0.40 | 198.8, 133.3, 116.7 | same |
| `white_skin` | 101 | 208.5, 142.3, 122.5 | 0.41 | 199.6, 135.5, 117.5 | same |
| `color_match` off | 7 | 204.6, 141.0, 121.3 | 0.41 | 191.7, 128.4, 110.0 | green holds; skin stays the lock's peach |
| `color_match` off | 23 | 203.5, 146.9, 123.5 | 0.39 | 194.1, 138.1, 116.0 | same |
| `color_match` off | 101 | 202.5, 147.6, 121.5 | 0.40 | 193.9, 140.9, 116.7 | same |
| `color_init_scale` 0.0625 | 7 | 230.3, 158.4, 135.6 | 0.41 | 215.1, 144.1, 124.6 | brighter peach; report SMEARED; green goes dark |
| `color_init_scale` 0.0625 | 23 | 222.3, 152.3, 129.7 | 0.42 | 212.2, 144.1, 124.4 | same |
| `color_init_scale` 0.0625 | 101 | 225.9, 153.0, 128.0 | 0.43 | 216.9, 148.7, 129.4 | green box falls to 25, 54, 9 |
| `denoise` 0.8 | 7 | 214.5, 147.2, 127.3 | 0.41 | 191.6, 127.7, 111.6 | green vial turns pink; heart pasties turn blue |
| `denoise` 0.8 | 23 | 196.5, 139.3, 122.0 | 0.38 | 180.8, 123.1, 107.1 | green box 62, 29, 103 |
| `denoise` 0.8 | 101 | 201.2, 141.8, 123.7 | 0.39 | 199.4, 143.1, 125.8 | green box 87, 27, 100 |
| `color_init` off | 7 | 162.5, 109.3, 101.6 | 0.38 | 145.2, 94.7, 87.2 | whole picture goes sepia; hair turns grey |
| `color_init` off | 23 | 161.7, 115.7, 101.4 | 0.37 | 156.7, 108.5, 93.9 | same |
| `color_init` off | 101 | 173.9, 121.8, 103.8 | 0.40 | 156.1, 106.5, 89.7 | same |

Jacket stays red on the single-change rows except the sepia `color_init` off pass, where the red is dull. The crop top stays a light grey-white. None of these thigh crops read as pale.

## Follow-ups after each single change stayed warm

The workflow text says to run `color_init_scale` 0.0625 at denoise 0.8, and to use denoise 1.0 when `color_init` is off. Those pairs, and one extra pair with `color_match` off, still leave a warm thigh. Dropping both colour stages at denoise 1.0 is the pass that finally pales the skin, and it loses the green vial.

| setting | seed | thigh | sat | green vial by eye |
| --- | --- | --- | --- | --- |
| `denoise` 0.8 and `color_match` off | 7 | 215.5, 159.0, 138.7 | 0.36 | still peach; heart pasties turn blue |
| same | 23 | 205.6, 170.1, 148.2 | 0.28 | lighter peach, still warm |
| same | 101 | 211.0, 173.7, 149.6 | 0.29 | same |
| `color_init` off and `denoise` 1.0 | 7 | 200.4, 144.8, 124.1 | 0.38 | pink cast; both vials go purple; hearts turn blue |
| same | 23 | 191.6, 142.0, 124.3 | 0.35 | same |
| same | 101 | 200.9, 147.3, 131.8 | 0.34 | green box 103, 47, 26 |
| both colour stages off, `denoise` 1.0 | 7 | 202.0, 180.9, 179.6 | 0.11 | skin goes pale; both vials are purple |
| same | 23 | 215.1, 209.3, 202.5 | 0.06 | thigh is near white; both vials are purple |
| same | 101 | 216.1, 208.8, 202.5 | 0.06 | thigh is near white; the second vial is brown |

The report marks that last row smeared, recoloured and desaturated on all three seeds. The jacket stays red. The pale skin is real. The green vial is gone. That pair was left out of the sheet.

Crops: `temp/renders/character_sheet/t42/preview/{base,white,cmoff,scale,dn08,initoff,dn08cm,initdn1,nolock}_s{7,23,101}_{thigh,belly}.jpg`. Renders: `temp/renders/character_sheet/t42/{white_skin,cm_off,scale006,dn08,init_off,dn08_cm_off,initoff_dn1,nolockcolour}/`.
