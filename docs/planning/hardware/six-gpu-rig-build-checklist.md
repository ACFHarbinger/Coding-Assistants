# Six-GPU rig build checklist

**Guidelines, not rules.** Ordered build steps and a parts cross-check for [`six-gpu-rig-plan.md`](six-gpu-rig-plan.md). This file does not change that plan's numbers, does not place orders, and does not add a wattage, a cable count, or a house-power limit that a cited page did not print.

Issue: [#158](https://github.com/ACFHarbinger/Project-Rogue-Play/issues/158). Parent epic [#157](https://github.com/ACFHarbinger/Project-Rogue-Play/issues/157). Lane 5 of `docs/planning/roadmap-proposals/research-phase-roadmap.md` (proposal, not a rule).

Checked: 24 Nov 2026.

Where a figure below is new, the manufacturer page is named in the same paragraph and again under [Sources](#sources). Arithmetic on the plan's own figures is marked as arithmetic. A row called a **mismatch** is left unresolved on purpose.

---

## 1. Flagged mismatches

Read this section before cabling. The steps in §5 stop on these items.

### F1. PX-1600 unused 12V-2x6 count

The plan's split table says the PX-1600 has "1× 12VHPWR and 1× EPS left unused". The same plan's inventory gives that unit **2** native 12V-2x6 / 12VHPWR cables, and the recommended split uses none of them: the two FTW3 cards take all six 6+2 cables, and the two EPS plugs go to the CPU.

Seasonic's PRIME PX-1600 ATX 3.1 datasheet agrees with the inventory: **2** cables of 12V-2x6 (12+4 pin), **6** PCI-E (8/6), **3** EPS 12 V (8/4), **1** main 24-pin. On the recommended split the unused 12V-2x6 count is **2**, and the unused EPS count is **1**.

The EPS half of the plan's sentence matches. The 12VHPWR half does not. This checklist tallies two unused 12V-2x6 cables and leaves the plan text as printed. Count the cables on the owned unit before relying on either sentence (§5 step 2).

### F2. The board has a PCIe supplemental plug the plan's budget does not assign

The plan powers the X870E with a 24-pin and two EPS plugs (`CPU_PWR1`, `CPU_PWR2`).

The MSI user guide also lists **PCIE_PWR1**, "1x 8-pin PCIe power connector", and the special-features list calls it a supplemental PCIe power connector (manual pp. 19 and 22). The pinout on p. 48 is:

| Pin | Signal | Pin | Signal |
|---|---|---|---|
| 1 | +12V | 2 | +12V |
| 3 | +12V | 4 | SENS1 |
| 5 | Ground | 6 | SENS0 |
| 7 | Ground | 8 | Ground |

`CPU_PWR1` / `CPU_PWR2` on the same page are the other way around: pins 1–4 Ground, pins 5–8 +12V. An EPS cable and a PCIe 8-pin cable are different pinouts. The plan's "do not mix EPS and PCIe 8-pin cables" covers this header.

The recommended split uses all **6** of the PX-1600's PCIe 6+2 cables on the two FTW3 cards, so that tally has no PCIe 8-pin left for `PCIE_PWR1`.

The same manual says to connect the power cables securely (p. 48). The BIOS-flash procedure (p. 73) names only `CPU_PWR1` and `ATX_PWR1`. The guide does not print a wattage for `PCIE_PWR1` and does not say, in the text checked here, that the six-GPU layout must or must not use it. This checklist does not move a GPU cable onto it and does not declare it optional. Stop before the first six-GPU power-on and decide with the board in front of you (§5 step 5).

### F3. The "swap one FTW3" cable sentence does not close

The plan's fallback, if both new cards are 3× 8-pin: move one of them onto the PX-1600 and one FTW3 onto the PX-2200, so the 2200 then has "3× 8-pin plus Hybrids and one 12VHPWR card".

Seasonic's PX-2200 datasheet includes **2** native 12V-2x6 cables, **2** cables of type "2x 8-pins to 12V-2x6", and **4** PCI-E (8/6) cables. The two Hybrids on that unit already take the two native cables. The remaining 16-pin card then uses one "2x 8-pins to 12V-2x6" cable, which is two 8-pin plugs, plus the moved FTW3's three 8-pin plugs. That is **five** 8-pin plugs. The datasheet includes **four** PCI-E cables.

The datasheet does not include a drawing of which modular sockets those 2× 8-pin plugs occupy, so this checklist does not assert that they share the four PCIe sockets. It does record that the swap sentence counts three plugs where the cable names add up to five, against four included PCI-E cables.

These two other sentences in the plan do close on that datasheet:

- Both new cards 16-pin: the two adapter cables cover them, and the four PCI-E cables stay unused.
- Both new cards 3× 8-pin, with no swap: six PCI-E plugs are required and four cables are included, short by two.

A mixed pair (one 3× 8-pin card and one 16-pin card) has no assignment in the plan. Counted the same way, with both native 12V-2x6 cables already on the Hybrids, it is also three plugs plus one adapter's two plugs. Fill that case in on the bench (§5 step 8). Do not add a fifth PCIe cable from a vendor this document does not cite.

### F4. C19 inlet: the plan prints both 16 A and 15 A

The plan's circuit section calls the PX-2200 inlet a "C19 (16 A)" inlet. The parts table calls it a "C19 15 A inlet".

Seasonic's English product page says the PRIME PX-2200 "requires a 200–240 V AC input and uses a C19 15 A power cord." The German 2200 W page prints AC input **200 V – 240 V**, **15 A**, and the Australia/NZ note on both pages calls the cord a **C19 15 A** cord. The PX-2200 datasheet PDF prints "AC Input Range: 200 - 240 Vac only" and does not print an ampere rating or the inlet name.

The parts-table **15 A** matches those Seasonic pages. The circuit-section **16 A** does not appear on them. Checks in §4 use **15 A** as the cord figure Seasonic printed, and they leave both of the plan's labels in place.

The German technical-spec line also says "Festspannung 230 V" (fixed 230 V) while the power table says 200–240 V. Portugal's 230 V sits inside both wordings. That pair is Seasonic's, not a second plan mismatch.

### F5. The continuous-DC total is not the sum of the rows above it

The plan's full-power table:

| Row | Printed |
|---|---:|
| GPU subtotal | 2 300–2 500 W |
| 9950X3D + board, RAM, NVMe, fans, pumps | 280–400 W, and the note says to use **~350 W** |
| C-Payne switch | ~20–50 W |
| **Printed total** | **≈ 2 580–2 900 W**, design point **~2 900 W** |

Adding the three ranges gives **2 600–2 950 W** (2 300+280+20 = 2 600; 2 500+400+50 = 2 950).

2 580 W equals 2 300+280, which leaves the 20 W switch floor out of the lower total. 2 900 W equals 2 500+350+50: the ~350 W system budget from the note, the top of the switch range, and not the 400 W top of the system row.

The PSU-split headroom is consistent with the split's own subtotals, and those subtotals use ~350 W for the system:

- PX-1600: 350+700 = **1 050 W**. 1 600−1 050 = **550 W**, and 550/1 600 = **34%**. Matches the plan.
- PX-2200 upper: 50+900+900 = **1 850 W**. 2 200−1 850 = **350 W**, and 350/2 200 = **16%**. Matches the plan.
- PX-2200 lower, as printed: **~1 630 W**. 2 200−1 630 = **570 W**, and 570/2 200 = **26%**. The headroom matches ~1 630 W. The load rows at their floors are 20+900+700 = **1 620 W**, which is 10 W under the printed ~1 630 W.

No replacement total is written into the plan. Later wall checks say which total they used.

### F6. Full-power wall draw is printed as two ranges, and the 300 W wall figure uses a different adder

Seasonic's English and German product pages both state **92% efficiency at 50% system load** for this PRIME PX ATX 3.1 series. They do not state efficiency at the recommended split's load fraction:

- PX-1600 at the plan's ~1 050 W is 1 050/1 600 = **66%** of rating.
- PX-2200 at ~1 630–1 850 W is 1 630/2 200 = **74%** to 1 850/2 200 = **84%** of rating.

This checklist does not replace 92% with another percentage.

Using the plan's ~92% on the printed DC total of ≈ 2 580–2 900 W:

- 2 580/0.92 = **2 804 W**
- 2 900/0.92 = **3 152 W**

That matches the plan's prose "≈ 2 800–3 150 W" and the rounded "~3.1 kW". At 230 V, 3 100/230 = **13.5 A**, 2 800/230 = **12.2 A**, and 3 150/230 = **13.7 A**, which matches "about 12–14 A" and "~13.5 A".

The optional-limits table then prints full-power wall as **2.9–3.2 kW**. The top of that range, 3.2 kW, sits above the 3 152 W design-point result. The 300 W policy row prints **~2.3 kW**.

Applying one formula — the plan's 92%, the ~350 W system budget the split actually uses, and the switch's 20–50 W — to the three GPU rows:

| Policy | GPU DC in the plan | Wall, this formula | Wall printed in the plan |
|---|---:|---:|---:|
| Full, low GPU bound | 2 300 W | (2 300+350+20)/0.92 = **2 902 W**; with 50 W switch, **2 935 W** | 2.9–3.2 kW |
| Full, design point | 2 500 W GPU + 350 W + 50 W switch = the 2 900 W design point | 2 900/0.92 = **3 152 W** | 2.9–3.2 kW, and the prose ~3.1 kW |
| Mild, 350 W × 6 | 2 100 W | (2 100+350+20)/0.92 = **2 685 W** to (2 100+350+50)/0.92 = **2 717 W** | ~2.7 kW |
| House, 300 W × 6 | 1 800 W | (1 800+350+20)/0.92 = **2 359 W** to (1 800+350+50)/0.92 = **2 391 W** | ~2.3 kW |

The mild-cap "~2.7 kW" lands on this formula. The house-friendly "~2.3 kW" is about 0.1 kW under it. 1 800/0.92 = 1 957 W, so ~2.3 kW includes some non-GPU draw; it does not match the ~350 W budget used everywhere else. The GPU DC column itself is exact: 6×350 = 2 100 W and 6×300 = 1 800 W, and 2×350+2×450+2×350 = 2 300 W, 2×350+2×450+2×450 = 2 500 W.

### F7. The plan's 230 W PPT figure is not on AMD's spec page

AMD's Ryzen 9 9950X3D page lists **Default TDP 170 W** and **Native PCIe lanes (total/usable) 28 / 24**.

The plan's "24 usable CPU lanes" matches the usable count. The plan's "CPU PPT often 170–230 W" starts at the published 170 W TDP. The page checked here does not print a 230 W PPT. The system budget stays the plan's 280–400 W, with ~350 W used in the split. No PPT wattage is added here.

### F8. The EVGA board wattages and the Hybrid connector were not re-read from EVGA

A live fetch of EVGA's FTW3 Ultra spec page (`tw.evga.com`, product id in the URL used by that spec view) returned HTTP 500. No live EVGA page for the FTW3 Ultra Hybrid was retrieved in this pass.

NVIDIA's GeForce RTX 3090 / 3090 Ti page, Founders Edition thermal-power rows:

| Card | Graphics card power | Supplementary power |
|---|---:|---|
| RTX 3090 | 350 W | 2× PCIe 8-pin (adapter to 1× 12-pin included) |
| RTX 3090 Ti | 450 W | 3× PCIe 8-pin cables (adapter in box), or a 450 W or greater PCIe Gen 5 cable |

The same page says those rows are the Founders Edition or reference design, and that add-in-card specifications may vary. The 350 W and 450 W figures match the plan's wattages. The connector column does not match the plan's "3× 8-pin" FTW3 Ultra or the plan's "1× 12VHPWR" Hybrid, and NVIDIA says the Founders Edition row is the wrong place to copy an add-in-card connector from.

The plan's FTW3 figures (350 W TGP, 3× 8-pin, 300 mm, 2.75-slot) and Hybrid figures (450 W TDP, 1× 12VHPWR, 289 mm, 360 mm AIO) stay the plan's figures. Read the connector on each card before assigning a cable (§5 step 1). Seasonic's cables for this build are 12V-2x6, which is the name on Seasonic's pages; the plan also calls the Hybrid plug 12VHPWR. Seat whatever 16-pin cable the card's shroud accepts until the latch locks, with no sharp bend at the connector, which is Seasonic's own installation line for a 12V-2x6 cable.

### F9. Which cards are already in the room

The plan's card line is 2× EVGA RTX 3090 FTW3 Ultra, 2× EVGA RTX 3090 Ti FTW3 Ultra Hybrid, and 2 further 3090-class cards whose connectors and TDP the plan marks unknown.

The roadmap's recorded owner note (section 7, 2026-11-24) is "We have 2 RTX 3090 ti" and that the rig to run them is what is being built in parallel. This checklist keeps the plan's six-card cable math and asks for a physical count before any of those cables are assigned. It does not delete the two FTW3 cards from the plan.

---

## 2. What matched

| Check | Plan | Cited page | Result |
|---|---|---|---|
| PX-1600 cable counts and 1 600 W | 2× 12V-2x6, 6× PCIe 8-pin, 3× EPS, 1× 24-pin, 1 600 W | [Seasonic PX-1600 datasheet](https://seasonic.com/wp-content/uploads/2025/01/ATX3.1-PRIME-PX.pdf) | Match. See F1 for the "1× left unused" sentence. |
| PX-1600 has a Molex cable for the Add2PSU tap | Molex from the PX-1600 | [Seasonic product page](https://seasonic.com/atx3-1-prime-px/), Molex row: 3 connectors, 1 cable | Match on the included cable. The Add2PSU board itself is not a Seasonic part. |
| PX-2200 cable counts, 2 200 W, 200–240 V | 2 native 12V-2x6, 2× 2×8-to-12V-2x6, 4× PCIe, 3× EPS, 1× 24-pin, 2 200 W, 200–240 V | [PX-2200 datasheet](https://seasonic.com/wp-content/uploads/2024/06/ATX-3.1-PRIME-PX-2200.pdf) and the [German 2200 W page](https://seasonic.com/de/atx3-prime-px-2200/) | Match. See F4 for 15 A vs the plan's 16 A label. |
| PX-1600 continuous rating at Portuguese mains | 1 600 W unit stays the primary | Product page power table whose total is 1 600 W: AC **100–240 V**, **15–10 A**, total "**1600 W 115-240Vac, 1300 W 100-240 Vac**" | 230 V is inside the 115–240 V range printed next to 1 600 W. The inlet shape (C13 or C19) is not named on that table. |
| C-Payne 5× switch power and pitch | 3× EPS, five slots, 81.28 mm, two SlimSAS 8i inputs, host adapter in PCI_E1 | [c-payne.com product page](https://c-payne.com/products/pcie-gen4-switch-5x-x16-microchip-switchtec-pm40100): "3 mandatory 8-Pin EPS", "81.28mm (quad width) spaced slots", five PCIe Gen4 x16 outputs, two SlimSAS 8i inputs | Match. Three EPS cables are exactly the PX-2200's EPS count, so that unit has none spare. |
| Ryzen 9000 slot table | PCI_E1 stays x16 only with PCI_E2 and M2_2 empty; PCI_E2 is x4; PCI_E3 is chipset PCIe 4.0 x4; boot drive in M2_1 | MSI user guide p. 21: for Ryzen 9000/7000, one row is PCIe 5.0 x16 with PCI_E2 and M2_2 marked unavailable, and the other row is x8 / x4 / x4. PCI_E3 up to PCIe 4.0 x4 from the chipset (p. 17). M2_1 is from the CPU, up to PCIe 5.0 x4, and is outside that share note. | Match. |
| CPU lanes | 24 usable | [AMD 9950X3D](https://www.amd.com/en/products/processors/desktops/ryzen/9000-series/amd-ryzen-9-9950x3d.html): 28 total / 24 usable | Match. See F7 for PPT. |
| Board form factor | Standard ATX | MSI user guide p. 20: ATX, 9.6 in × 12 in (244 mm × 305 mm) | Match. |
| House amperes and watts | 40 A / 9 200 W, 32 A / 7 360 W, 6.9 kVA = 30 A / 6 900 W, next step 10.35 kVA = 45 A | Arithmetic on the plan's recorded figures, at the plan's 230 V. See §4. | The four lines are internally consistent. Tariff euros were not re-priced. |
| One-card-one-PSU and switch EPS | All three switch EPS from the PX-2200 only; a card takes 12 V from one unit | Cable counts above | The counts can be wired that way. See F2 and F3 before calling the 8-pin side closed. |

---

## 3. Connector tally for the recommended split

Included-cable counts are the Seasonic datasheets in §2. Assignments are the plan's recommended split. Flags point at cells this tally will not quietly "correct".

### PX-1600, primary, on the motherboard

| Included | Assignment in the plan | Plugs used | Left over |
|---|---|---:|---:|
| 24-pin ×1 | `ATX_PWR1` | 1 | 0 |
| EPS 8-pin ×3 | `CPU_PWR1` and `CPU_PWR2` | 2 | 1 |
| PCIe 6+2 ×6 | 2× FTW3 Ultra, 3 each | 6 | 0 |
| 12V-2x6 ×2 | none | 0 | **2** (the plan's split sentence says 1; F1) |
| Molex cable ×1 | Add2PSU tap, as the plan describes | 1 connector of the 3 on that cable | the other Molex plugs stay unused |
| — | `PCIE_PWR1` on the board | **no cable assigned** | F2 |

Continuous load in the plan: ~350 W system + 700 W for the two FTW3 cards = **~1 050 W**, headroom **~550 W** on 1 600 W. Input current at the plan's 92% and 230 V: 1 050/0.92/230 = **5.0 A**. That 92% is the 50% load figure (F6); 1 050 W is 66% of this unit's rating.

### PX-2200, secondary, started by Add2PSU

| Included | Assignment in the plan | Plugs used |
|---|---|---|
| 24-pin ×1 | Add2PSU, not the motherboard | 1 |
| EPS 8-pin ×3 | C-Payne 5× switch, all three sockets, this PSU only | 3 |
| Native 12V-2x6 ×2 | 2× 3090 Ti Hybrid | 2 |
| PCIe 6+2 ×4 | the two new cards, if they are 8-pin | 4 included; 6 required if both cards are 3× 8-pin |
| 2×8-pin to 12V-2x6 ×2 | the two new cards, if they are 16-pin | uses those two cables; the four PCIe cables then stay unused |

Continuous load in the plan: ~20–50 W switch + 900 W Hybrids + 700–900 W for the two new cards = the printed **~1 630–1 850 W** (F5 notes the 1 620 W floor). Headroom on 2 200 W: **~350–570 W**. Input current at 92% and 230 V: 1 850/0.92/230 = **8.7 A** at the upper subtotal, and 1 630/0.92/230 = **7.7 A** at the printed lower subtotal. Both sit under the **15 A** cord figure Seasonic prints (F4).

The two PSU input currents at the upper end add to about **13.7 A** (5.0+8.7), which is the same 3 152 W wall figure as F6. Each unit still has its own inlet. One C19 cord does not feed both.

---

## 4. Portuguese residential limits, as already recorded

These are the plan's recorded figures, checked as arithmetic at the plan's 230 V. This pass did not re-read the ERSE tariff PDF, and it does not add a tariff.

| Recorded line | Arithmetic | Result |
|---|---|---|
| Instalação 40 A, 9 200 W at 230 V | 40×230 = 9 200 | Matches the plan |
| Current service 32 A, 7 360 W | 32×230 = 7 360 | Matches the plan |
| Planning baseline 6.9 kVA, 30 A / 6 900 W | 30×230 = 6 900 | Matches the plan. The plan states this is the billing baseline, and that the meter is not thereby claimed to be limited to 30 A. |
| Next official step in the plan, 10.35 kVA at 45 A | 45×230 = 10 350 | Matches the plan. 45 A is above the recorded 40 A instalação, which is the plan's reason that step is not a free click. |
| Full-power rig ~3.1 kW on the 32 A / 7 360 W service leaves about 4.3 kW | 7 360−3 100 = 4 260 W; 4 260/230 = 18.5 A | Matches the plan's "about 4.3 kW". |
| Same ~3.1 kW against the 40 A / 9 200 W instalação | 9 200−3 100 = 6 100 W; 6 100/230 = 26.5 A | Arithmetic on the plan's recorded 9 200 W. The plan does not print this remainder. |

The rig's own wall estimate is the mismatched pair in F6 (prose ≈ 2 800–3 150 W and ~3.1 kW; optional table 2.9–3.2 kW). Either of those is a small fraction of the recorded 7 360 W service. The plan's reason for a dedicated circuit is the rest of the house on that same 32 A service. The rig's own combined figure at ~3.1 kW is 13.5 A.

Circuit options, copied from the plan, for the electrician (RTIEBT, as the plan already requires):

- One dedicated 20 A Type C circuit, 4 mm², one C20 PDU feeding both PSUs, or
- Two dedicated 16 A Type C circuits, 2.5 mm² minimum (the plan prefers 4 mm²), one PSU each.

The PX-2200 cord check is Seasonic's C19 **15 A**, 200–240 V (F4). The owned PX-1600's inlet is still a look-at-the-unit item: the 1 600 W power table does not name C13 or C19.

---

## 5. Ordered build steps

Tick these in order. A step that names a flag waits until that flag is written down on paper, next to this list. Nothing here is a purchase.

### Step 1. Cards on the bench

- [ ] Write down every card that is physically present. The plan names two FTW3 Ultra 3090s, two FTW3 Ultra Hybrid 3090 Tis, and two further 3090-class cards. The roadmap note names two 3090 Ti (F9).
- [ ] On each card, record the power connector molded on the shroud (count of 8-pin sockets, or one 16-pin socket) and any wattage printed on the card.
- [ ] Leave the two unknown cards un-cabled until that line is filled in. The plan's 350 W / 3× 8-pin and 450 W / 12VHPWR bounds stay bounds. F8: those EVGA figures were not re-read from a live EVGA spec page, and the NVIDIA Founders Edition connector column is a different card.

### Step 2. Count the PSU cables in hand

- [ ] PX-1600: confirm 1× 24-pin, 3× EPS, 6× PCIe 6+2, 2× 12V-2x6, and a Molex cable, which is what the ATX 3.1 datasheet lists. If the unit in the case has a different count, write the count you see and stop. Do not edit the plan's inventory from memory.
- [ ] Tally unused 12V-2x6 on the recommended split as **two** (F1). The plan's sentence says one.
- [ ] PX-2200: confirm 1× 24-pin, 3× EPS, 4× PCIe 6+2, 2× native 12V-2x6, 2× "2x 8-pins to 12V-2x6".
- [ ] If the new cards are a mixed pair, or if you intend the plan's FTW3 swap, do the plug count in F3 on these actual cables before step 8.

### Step 3. Mains, before any six-GPU load

- [ ] Keep the rig off the kitchen ring. The plan asks a qualified electrician to sign the circuit off under RTIEBT.
- [ ] Use one of the two circuit options in §4, as the electrician specifies.
- [ ] Fit the PX-2200 with a C19 cord. The cord figure used for the check is Seasonic's **15 A**, 200–240 V (F4). The plan also prints 16 A for this inlet; that label is the flagged one.
- [ ] Read the PX-1600 inlet on the unit and fit the matching cord. The datasheet table checked here does not name it.
- [ ] Give each PSU its own cord. The combined ~13.5 A figure is the sum of the two units, not a current for one C19 plug (§3).
- [ ] Leave both earth pins fitted. The plan's ground path is the Add2PSU 24-pin plus every GPU's PCIe ground back to the board, and both inlets share the building earth.
- [ ] The recorded service used as the house check is **32 A / 7 360 W**, with the **40 A / 9 200 W** instalação as the ceiling already written in the plan, and **6.9 kVA** as the planning baseline (§4).

### Step 4. Frame, board, slots

- [ ] Mount the ATX board (manual: 244 mm × 305 mm) in the frame the plan names.
- [ ] Boot SSD in **M2_1**.
- [ ] Leave **M2_2** empty.
- [ ] Leave **PCI_E2** empty.
- [ ] After the first POST, confirm PCI_E1 enumerated at x16. The manual's Ryzen 9000 table gives x16 on the row where PCI_E2 and M2_2 are unavailable, and x8 / x4 / x4 on the other row.

### Step 5. PX-1600 onto the board

- [ ] 24-pin to `ATX_PWR1`.
- [ ] One EPS cable to `CPU_PWR1`, one EPS cable to `CPU_PWR2`. Pinout on those headers is Ground on pins 1–4 and +12V on pins 5–8.
- [ ] Leave the third EPS off the C-Payne switch. The switch's three EPS plugs are step 7, from the PX-2200 only.
- [ ] **F2, before any GPU cable is committed:** decide `PCIE_PWR1`. Its pinout is a PCIe 8-pin sense pinout (manual p. 48), so the plug that fits it is a PCIe 6+2, and an EPS plug does not belong there. The recommended split has no PCIe 6+2 left on this unit once both FTW3 cards are connected. Do not pull one of those six off a GPU, and do not feed `PCIE_PWR1` from the PX-2200, until that decision is written down. The first six-GPU power-on waits on this line.

### Step 6. PX-2200 and Add2PSU

- [ ] The PX-2200 24-pin goes to the Add2PSU board, not to `ATX_PWR1`.
- [ ] A Molex plug from the PX-1600 goes to the Add2PSU board, so the second unit starts and stops with the board.
- [ ] Use the Digitalkey Add2PSU the plan names. The plan treats that board as a single point of failure.

### Step 7. Switch and the sixth GPU

- [ ] Three EPS cables from the **PX-2200 only** into the three C-Payne EPS sockets. C-Payne calls all three mandatory.
- [ ] Host adapter in **PCI_E1**. Two SlimSAS 8i cables to the two switch inputs (the plan prefers 75 cm in this frame).
- [ ] Five GPUs in the five switch slots. C-Payne spaces those slots at 81.28 mm.
- [ ] Sixth GPU on the Gen4 riser from **PCI_E3**. The slot is electrically x4. Put the least bandwidth-sensitive card there, as the plan says.
- [ ] The five switch GPUs plug into the switch. They do not each get a riser.

### Step 8. GPU power, one card, one PSU

- [ ] Two FTW3 3090s: three PX-1600 6+2 cables each. No PX-2200 plug on those cards.
- [ ] Two Hybrids: the two native PX-2200 12V-2x6 cables, fully inserted and locked, no sharp bend at the connector (Seasonic's 12V-2x6 installation line). No PX-1600 plug on those cards.
- [ ] Two new cards, PX-2200 only, after step 1 has their connectors:
  - [ ] Both 16-pin: the two 2×8-to-12V-2x6 cables. The four PCIe 6+2 cables stay unused.
  - [ ] Both 3× 8-pin: the four included PCIe cables are two short of six. Stop on the plan's own fork (official Seasonic extra 8-pin cables if spare ports exist, or the swap). The swap is F3 and is not a closed count on the included cables.
  - [ ] One of each, or any other connector: the plan has no row. Do the F3 plug count and stop if it asks for a cable the unit does not include.
- [ ] No card receives 12 V from both PSUs. The switch's EPS set stays on the PX-2200 only.

### Step 9. Hybrid radiators

- [ ] Both 360 mm radiators along the long sides of the frame. The plan says these frames have no official 360 mm mounts, so the trays are the build's own metalwork.
- [ ] Confirm the tubes reach before the trays are committed. The plan's 289 mm card length and 360 mm radiator were not re-read from a live EVGA page (F8); measure the cooler that is on the bench.
- [ ] Pumps at or below radiator height, as that cooler allows.

### Step 10. First power-on

- [ ] Steps 3, 5 (`PCIE_PWR1`), and 8 are ticked.
- [ ] Power on from the dedicated circuit.
- [ ] `nvidia-smi -L` lists the cards that were installed, and no extra board.
- [ ] BIOS shows PCI_E1 at x16 (step 4).

### Step 11. Per-GPU power limits, optional

The plan sizes the rig for full power. A limit is only for heat or for house headroom. The three policies, with the GPU-side arithmetic checked and the wall column left under F6:

| Policy | Setpoint the plan gives | GPU DC | Wall, as printed in the plan |
|---|---|---:|---:|
| Full power | stock 350 W / 450 W | 2 300–2 500 W | 2.9–3.2 kW (prose elsewhere: ≈ 2.8–3.15 kW, ~3.1 kW) |
| Mild cap | 350 W on every card | 2 100 W | ~2.7 kW |
| House-friendly | 300 W on every card | 1 800 W | ~2.3 kW |

- [ ] Skip this step to leave every card at the firmware default. That is the plan's full-power case.
- [ ] For each GPU, before any write: `nvidia-smi -q -d POWER`. Record the power-limit lines that this installed `nvidia-smi` prints (current, default, minimum, maximum — whatever labels that version uses). Those bounds come from the card and the driver. This document does not publish a minimum or a maximum for the FTW3 Ultra, the Hybrid, or the two unknown cards.
- [ ] Apply 350 W or 300 W only when the number sits inside the minimum and maximum just printed for that GPU. If 300 W is below a card's printed minimum, leave that card off the house-friendly row and write down the minimum it reported.
- [ ] Set with `nvidia-smi -pl` and the wattage, which is the command the plan already names. Read `nvidia-smi -q -d POWER` again and confirm the current limit.
- [ ] Reboot and read it once more. A value that returned to the default did not persist. This checklist does not add a startup service to make it persist.
- [ ] Change one card, then read it back, then the next card.

---

## 6. Sources

Plan and roadmap, for the figures this checklist refuses to rewrite:

- `docs/planning/hardware/six-gpu-rig-plan.md` (24 Nov 2026).
- `docs/planning/roadmap-proposals/research-phase-roadmap.md`, section 7, owner hardware note.

Manufacturer pages for figures this checklist adds or uses as the check:

- Seasonic, PRIME PX-1600 ATX 3.1 datasheet (connector quantity and 1 600 W rail): <https://seasonic.com/wp-content/uploads/2025/01/ATX3.1-PRIME-PX.pdf>
- Seasonic, PRIME PX-2200 ATX 3.1 datasheet (connector quantity, 2 200 W, "200 - 240 Vac only"): <https://seasonic.com/wp-content/uploads/2024/06/ATX-3.1-PRIME-PX-2200.pdf>
- Seasonic, PRIME PX ATX 3.1 product page (92% at 50% load; PX-2200 "C19 15 A power cord" and 200–240 V; 1 600 W power table "1600 W 115-240Vac, 1300 W 100-240 Vac"; Molex cable; 12V-2x6 seating): <https://seasonic.com/atx3-1-prime-px/>
- Seasonic, German PRIME PX-2200 page (200–240 V, 15 A, fixed-230 V line, C19 15 A cord, cable quantities): <https://seasonic.com/de/atx3-prime-px-2200/>
- MSI, MPG X870E Carbon WiFi user guide (slot table pp. 17 and 21, supplemental PCIe power p. 22, power connectors pp. 19 and 48, ATX dimensions p. 20, BIOS-flash power note p. 73): <https://download-2.msi.com/archive/mnu_exe/mb/MPGX870ECARBONWIFI_English.pdf>
- AMD, Ryzen 9 9950X3D (Default TDP 170 W; PCIe lanes 28 total / 24 usable): <https://www.amd.com/en/products/processors/desktops/ryzen/9000-series/amd-ryzen-9-9950x3d.html>
- NVIDIA, GeForce RTX 3090 and RTX 3090 Ti (Founders Edition graphics-card power and supplementary connectors; the page limits those rows to the reference design): <https://www.nvidia.com/en-us/geforce/graphics-cards/30-series/rtx-3090-3090ti/>
- C-Payne, PCIe Gen4 switch 5× x16, PM40100 (three mandatory 8-pin EPS, 81.28 mm spacing, five outputs, two SlimSAS 8i inputs): <https://c-payne.com/products/pcie-gen4-switch-5x-x16-microchip-switchtec-pm40100>

Not re-confirmed from a manufacturer page in this pass, and therefore not given a replacement number: live EVGA spec pages for the FTW3 Ultra and the FTW3 Ultra Hybrid (F8); Intel's ATX design-guide excursion wording (the plan mentions 200% for 100 μs; this checklist does not repeat that as a checked figure); ERSE daily tariff euros (left in the plan).
