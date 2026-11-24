# Six-GPU AI rig plan (Portugal)

**Guidelines, not rules.** This is shopping and installation research for a later build. Nothing here is a commitment to buy, and nothing was purchased while this was written.

Signed: **Rogue Play (Fernandes's)**  
Updated: 24 Nov 2026 (Europe/Lisbon)

---

## Existing system and topology

- **Board / CPU:** MSI MPG X870E Carbon WiFi + Ryzen 9 9950X3D (24 usable CPU lanes).
- **PSU already in the PC:** Seasonic PRIME PX-1600 ATX 3.1 (1 600 W). It already powers the board, CPU, drives, and today's cards, and **stays in that role**. Only a **PX-2200** is on the buy list, as the second unit.
- **Manual:** [MSI MPG X870E Carbon WiFi user guide (PDF)](https://download-2.msi.com/archive/mnu_exe/mb/MPGX870ECARBONWIFI_English.pdf) and [specifications](https://www.msi.com/Motherboard/MPG-X870E-CARBON-WIFI/Specification).
- **Slots (Ryzen 9000):**
  - **PCI_E1** — CPU, PCIe 5.0, up to **x16** if PCI_E2 and **M2_2 are both empty**; drops to **x8** if PCI_E2 or M2_2 is used. Today's "2× 3090 Ti at x8/x4" is this sharing.
  - **PCI_E2** — CPU, PCIe 5.0 **x4 only**. Leave **empty** so the switch uplink stays x16.
  - **PCI_E3** — X870E chipset, PCIe **4.0 x4**. This is the 6th GPU.
  - **M2_1** — CPU PCIe 5.0 x4, independent of the GPU slots. Keep the boot/NVMe SSD here.
  - **M2_2** — must stay **empty**, or PCI_E1 falls back to x8.
  - **M2_3 / M2_4** — chipset. They share the chipset with PCI_E3, USB and SATA. Prefer not to put a busy SSD there if the 6th GPU is loaded.
- **Cards:** 2× EVGA RTX 3090 FTW3 Ultra (300 mm, 2.75-slot, 3× 8-pin, 350 W TGP) + 2× EVGA RTX 3090 Ti FTW3 Ultra Hybrid (289 mm, 360 mm AIO, 1× 12VHPWR, 450 W TDP) + 2 further 3090-class cards (connectors/TDP still unknown; plan for 350 W / 3×8-pin or 450 W / 12VHPWR).
- **Chosen topology:** C-Payne **5× Gen4 switch** uplink from **PCI_E1 at x16** (host adapter in the slot; the switch board itself is external). Five GPUs sit in the switch. The sixth GPU goes in **PCI_E3** on a Gen4 riser. The C-Payne **4× switch does not fit** this plan (it only has four GPU slots; five cards have to live on the switch).

The host adapter is a short card in PCI_E1. Two SlimSAS 8i cables (one x16 uplink, split as two x8) run to the external switch. The five switch slots are spaced at 81.28 mm (quad-width), which is enough for the 2.75-slot FTW3 cards. One x16 Gen4 uplink is 32 GB/s shared five ways, about **6.4 GB/s each (~x3.2)**. Fine for most LLM / ComfyUI work, weaker for heavy multi-GPU P2P. The sixth card gets a dedicated **x4 Gen4 (8 GB/s)** but through the chipset (higher latency, shared with other chipset devices). Put the least bandwidth-sensitive card there.

---

## 1. House power and budget

### What the house can actually do

Owner facts, used as-is:

- **Installation (potência máxima admissível):** **40 A**, **9 200 W** at 230 V.
- **Current service:** **32 A**, **7 360 W**.
- **Planning baseline:** official **6.9 kVA** (30 A / 6 900 W). An upgrade is **optional**.

A full-power six-GPU rig at the wall is about **3.1 kW** (see below). On the current **32 A / 7.36 kW** service that leaves about **4.3 kW** for the rest of the house, which is workable if the rig is on a dedicated circuit. The 40 A instalação is the ceiling **without** an E-REDES increase of potência requisitada. The next official ERSE step above 6.9 kVA is **10.35 kVA (45 A)**, which is **above** the 40 A limit, so that step would need grid paperwork and likely a feeder/breaker change. There is no official ERSE step at 32 A; 6.9 kVA is only the billing baseline, not a claim that the meter is limited to 30 A.

Upgrade is optional. If simultaneous kitchen + heat + rig ever trips the 32 A service, there is still room to use more of the 40 A instalação, but 10.35 kVA is not a free click.

Daily termo de potência (SU / ERSE transitória, Jan 2026, mainland, **no IVA**), for context only:

| Official step | Current | €/day | ≈ €/month (30.4 d) | vs 6.9 kVA |
|---|---|---:|---:|---:|
| 6.9 kVA (baseline) | 30 A | 0.3659 | 11.12 | — |
| 10.35 kVA | 45 A | 0.5397 | 16.41 | +5.29 €/mo, but **45 A exceeds the 40 A instalação** |

Sources: [Eletricistas de Portugal / ERSE](https://eletricistasdeportugal.pt/guias/que-potencia-contratar), [Selectra / SU Eletricidade](https://selectra.pt/energia/empresas/su-eletricidade/tarifas), [ERSE power-term note](https://www.erse.pt/media/xprbf1be/custo-pot%C3%AAncia-contratada_jan2026.pdf). Changes within the 40 A limit go through the comercializador and are typically free; anything above 40 A is an [E-REDES "Alterar potência"](https://www.e-redes.pt/pt-pt/como-posso-aumentar-potencia-da-minha-instalacao) request ([simulator](https://www.e-redes.pt/pt-pt/simulador)).

### Dedicated circuit / C19

Even at 32 A / 40 A, keep the rig off the kitchen ring.

- The new PX-2200 uses a **C19** (16 A) inlet, not a C13 kettle lead. Confirm the existing PX-1600 inlet (often C13 on 1 600 W units, C19 on some 230 V high-wattage models) and match the cords.
- Combined wall draw at full power is ~3.1 kW (~13.5 A). Guidelines:
  - **One dedicated 20 A Type C** circuit, **4 mm²**, one C20 PDU feeding both PSUs, or
  - **Two dedicated 16 A Type C** circuits, **2.5 mm²** minimum (4 mm² preferred), one PSU each.
- Have a qualified electrician sign this off (RTIEBT).

### Continuous DC (full power)

| Item | Typical / full | Notes |
|---|---:|---|
| 2× 3090 FTW3 Ultra | 700 W | 350 W TGP each, 3× 8-pin each |
| 2× 3090 Ti Hybrid | 900 W | 450 W TDP each, 1× 12VHPWR each |
| 2× 3090-class (if 350 W) | 700 W | lower bound |
| 2× 3090-class (if 450 W) | 900 W | upper bound |
| **GPU subtotal** | **2 300–2 500 W** | |
| 9950X3D + board, RAM, NVMe, fans, 2× AIO pumps | 280–400 W | CPU PPT often 170–230 W; use **~350 W** as the system budget |
| C-Payne switch board | ~20–50 W | plus the slot 12 V budget, fed from its EPS |
| **Total continuous DC** | **≈ 2 580–2 900 W** | design point **~2 900 W** |

Wall draw at ~92% PSU efficiency: **≈ 2 800–3 150 W** (about 12–14 A at 230 V), **~3.1 kW** at full power.

Ampere transients can spike above TDP for microseconds. ATX 3.1 is designed for 200% for 100 μs. Split the six cards across two units so one PSU is not asked for every spike. Keep the **one-card-one-PSU** rule (never feed 12 V from both units onto the same card or into the same switch EPS set).

### Optional power limits

The rig is sized for **full power**. Limits are only a heat or house-headroom tool.

| Policy | Example `nvidia-smi -pl` | GPU DC | Wall (approx.) |
|---|---|---:|---:|
| Full power | stock 350 / 450 W | 2 300–2 500 W | 2.9–3.2 kW |
| Mild cap | 350 W on every card | 2 100 W | ~2.7 kW |
| House-friendly | 300 W on every card | 1 800 W | ~2.3 kW |

---

## 2. PSU split (existing PX-1600 + new PX-2200)

The PX-1600 remains the **primary** unit on the motherboard (24-pin, CPU, drives), as it is today. An **Add2PSU** board starts the new PX-2200 with it. The 1600 takes the GPUs that fit its **connectors and wattage with headroom**; the 2200 takes the rest **plus the switch EPS**.

### Connector inventory

| PSU | Role | 12V-2x6 / 12VHPWR | PCIe 6+2 (8-pin) | EPS 8-pin / 4+4 | 24-pin | Continuous |
|---|---|---:|---:|---:|---:|---:|
| PX-1600 (owned) | Primary | 2 | 6 | 3 | 1 | 1 600 W |
| PX-2200 (to buy) | Secondary | 2 native + 2× 2×8-to-12V-2x6 adapters | 4 | 3 | 1 (to Add2PSU, not the board) | 2 200 W |

**Do not mix EPS and PCIe 8-pin cables** — the pinouts differ. The C-Payne 5× board needs **three 8-pin EPS**. The X870E board has **CPU_PWR1 and CPU_PWR2** (two EPS).

### Recommended card split

Putting the two **FTW3 3090s** (6× 8-pin, 700 W) on the PX-1600 uses that unit's 8-pin set exactly and leaves comfortable wattage for the board and CPU. Putting today's **Hybrids** on the 1600 would work on connectors (2× 12VHPWR) but would run 1 250 W on 1 600 W (tighter), and would leave the two FTW3s short of 8-pin cables on the PX-2200 (4 included, 6 needed). The split below avoids that.

| Load | PSU | Cables | Continuous W | Headroom on that PSU |
|---|---|---|---:|---:|
| Motherboard 24-pin, 9950X3D (2× EPS), drives, fans / pumps | **PX-1600 (primary)** | 24-pin + 2× EPS + SATA | ~350 | — |
| 2× 3090 FTW3 Ultra | **PX-1600** | all **6× 6+2** | 700 | — |
| **PX-1600 subtotal** | | 1× 12VHPWR and 1× EPS left unused | **~1 050** | **~550 W (34%)** |
| C-Payne 5× switch | **PX-2200 (secondary)** | all **3× EPS** | ~20–50 | — |
| 2× 3090 Ti Hybrid | **PX-2200** | 2× **native 12V-2x6** | 900 | — |
| 2× new 3090-class | **PX-2200** | 4× 6+2 and/or the two 2×8-to-12V-2x6 adapters | 700–900 | — |
| **PX-2200 subtotal** | | | **~1 630–1 850** | **~350–570 W (16–26%)** |

If both new cards are **12VHPWR**, the PX-2200 adapters cover them and the four 8-pin cables stay spare. If both new cards are **3× 8-pin**, the PX-2200 is **two 8-pin cables short** (4 included, 6 needed). Guidelines in that case: official Seasonic extra 8-pin modular cables if spare ports exist, or swap one new 8-pin 3090 with one FTW3 so each PSU still sees 6× 8-pin on the 1600 and 3× 8-pin plus Hybrids and one 12VHPWR card on the 2200. Revisit once those two cards are known.

### Ground-sharing and Add2PSU

- Add2PSU takes a **Molex from the PX-1600** and the **24-pin of the PX-2200**, so the second unit starts and stops with the motherboard.
- **Grounds must stay common.** They already are, through the Add2PSU 24-pin and through every GPU's PCIe ground back to the motherboard. Do not lift earths. Both IEC inlets keep their earth pins and share the building earth.
- **One card, one PSU.** Never feed 12 V from both units onto the same card, and feed all three switch EPS from the **PX-2200 only**.
- The Add2PSU board is a single point of failure. Use a known board (Digitalkey), not an unbranded copy, and keep both PSUs on RCD-protected, earthed circuits.

---

## 3. Frame / case (6 GPUs, two 360 mm rads, external switch)

The UNYKAch AI Pro 1500 is a strong 4-GPU + dual-360 mm case, but it is **officially 4 GPUs** and is the wrong chassis for this plan.

An open 8-GPU mining-style frame of about 80 × 36 cm is the right shape: six GPU stands, a shelf for the C-Payne board, two ATX PSU bays, and the two Hybrid 360 mm rads bolted or tray-mounted along the long sides (tube length must still reach; these frames have **no official 360 mm radiator mounts** — that part is DIY). This motherboard is standard ATX and is fine.

| Option | Size | Notes | Price (live, 24 Nov 2026) | Seller |
|---|---|---|---|---|
| **Elecbee 8-GPU stackable aluminium frame** | 81 × 37 × 36 cm | 8 GPU stands, 2 PSU mounts, ATX board tray. Radiator trays are DIY. | **€97.10** (was €107.89), shipping extra (a previous Portugal shopping result showed about **+€36**) | [elecbee.com](https://www.elecbee.com/pt/product-detail/mining-frame-8-gpu-aluminum-miner-case-stackable-mining-rig-case_16428) |
| Akyga AKM081 steel 8-GPU frame | 80.5 × 36 × 42 cm | 8 GPU stands, 2 PSU, riser shelf, cards up to 360 mm. EU maker (Poland). No clean in-stock EUR shelf price confirmed. Official: [akyga.com](https://www.akyga.com/products/599-mining-rig-frame-8gpu-akm081.html) | — | — |
| Amazon.es 6/8-GPU steel frame | 60 × 27 × 24 cm | Too short, 95 mm CPU-cooler limit, one short PSU, no 360 mm rad room. Not suitable. | €69.99, in stock | [amazon.es/dp/B09JNJH43D](https://www.amazon.es/dp/B09JNJH43D) |

---

## 4. Cabling (switch + 6th GPU)

| Item | Role | Length | Price | Link |
|---|---|---|---|---|
| C-Payne SlimSAS Gen4 x16 host adapter (redriver) | Sits in **PCI_E1**, turns x16 into two SlimSAS 8i | card | **€80.00** | [c-payne.com host adapter](https://c-payne.com/products/slimsas-pcie-gen4-host-adapter-x16-redriver) |
| 2× C-Payne SlimSAS SFF-8654 8i Gen4 cables | Host → 5× switch (both switch inputs, one x16 uplink) | **75 cm** preferred in an 81 cm frame (45 cm also sold) | **€30.00 each** (€60) | [c-payne.com SlimSAS 8i](https://c-payne.com/products/slimsas-sff-8654-8i-cable-pcie-gen4) |
| LINKUP Extreme4+ PCIe 4.0 x16 riser, left-angled | **PCI_E3 → 6th GPU** in the frame. Electrically the slot is only x4, but a quality Gen4 x16 riser is the right part. 50 cm is a sensible length. | 50 cm | **€155.93**, 1 left on 24 Nov 2026, delivery 30 Nov 2026 (Europe/Lisbon) | [amazon.de B09251C3QS](https://www.amazon.de/-/en/LINKUP-Extreme4-RX6950XT-Shielded-Connector/dp/B09251C3QS) |

Shorter or cheaper Gen4 x16-to-x16 risers (ADT-Link R33SF and similar) exist, but no in-stock EU price was confirmed with this write-up. The five switch GPUs do **not** need risers; they plug into the C-Payne board.

---

## 5. Parts table and total (PX-1600 is not purchased)

Recommended buy list, sticker prices from live pages on 24 Nov 2026 (Europe/Lisbon). Shipping is extra where noted. The existing PX-1600 is **not** in the total.

| Qty | Item | Seller | Live price | Link | Stock / notes |
|---:|---|---|---:|---|---|
| 1 | Elecbee 8-GPU aluminium frame, 81×37×36 cm | Elecbee | €97.10 | [product](https://www.elecbee.com/pt/product-detail/mining-frame-8-gpu-aluminum-miner-case-stackable-mining-rig-case_16428) | In stock; shipping at checkout (allow ~€36) |
| 1 | C-Payne PCIe Gen4 switch 5× x16 (PM40100) | c-payne.com | €1,550.00 | [product](https://c-payne.com/products/pcie-gen4-switch-5x-x16-microchip-switchtec-pm40100) | EU shop; shipping at checkout |
| 1 | C-Payne SlimSAS Gen4 x16 redriver host | c-payne.com | €80.00 | [product](https://c-payne.com/products/slimsas-pcie-gen4-host-adapter-x16-redriver) | Required in PCI_E1 |
| 2 | C-Payne SlimSAS SFF-8654 8i Gen4 cable, 75 cm | c-payne.com | €60.00 | [product](https://c-payne.com/products/slimsas-sff-8654-8i-cable-pcie-gen4) | 45 or 75 cm; pick 75 cm |
| 1 | LINKUP Extreme4+ PCIe 4.0 x16 riser, 50 cm | Amazon.de / LINKUP | €155.93 | [product](https://www.amazon.de/-/en/LINKUP-Extreme4-RX6950XT-Shielded-Connector/dp/B09251C3QS) | 1 left when checked; ships 30 Nov 2026 |
| 1 | Seasonic PRIME PX-2200 ATX 3.1, 2 200 W | PCDiga or Globaldata | €509.90 | [PCDiga](https://www.pcdiga.com/componentes/fontes-alimentacao/fontes-alimentacao/fonte-de-alimentacao-atx-seasonic-prime-px-2200w-2024-atx-3-1-pcie-5-1-80-plus-platinum-full-modular-prime-px-2200-atx30-4711173878414) · [Globaldata](https://www.globaldata.pt/fonte-modular-seasonic-prime-px-2200w-80-platinum-atx3.1/PRIME-PX-2200-ATX3.html) | In stock in Portugal when checked (PCDiga Benfica few units; Globaldata 2: Porto + Sintra). 200–240 V, C19 15 A inlet |
| 1 | Digitalkey Add2PSU sync board | Amazon.de | €9.05 | [product](https://www.amazon.de/-/en/Add2PSU-Adapter-Connect-Supplies-together/dp/B06XNQ2M61) | Page loaded; €9.05 from then-current Amazon.de listings; 4.3/5 (67) |
| — | Seasonic PRIME PX-1600 (already owned) | — | €0 | — | Stays as the primary PSU |
| | **Sticker subtotal (to buy)** | | **€2,461.98** | | |
| | Elecbee shipping (indicative) | | ~€36 | | Confirm at checkout |
| | C-Payne shipping | | TBD | | At checkout |
| | **Indicative total to buy** | | **≈ €2,500–2,600** | | Before radiator trays, extra 8-pin cables if needed, fans, electrician |

**Not in the kit, and not a substitute:** the C-Payne 4× PM40084 ([€1,250](https://c-payne.com/products/pcie-gen4-switch-4x-x16-microchip-switchtec-pm40084)) only has four GPU slots, so it cannot carry the five cards that have to live on the switch.

**Also later / as needed:** official Seasonic extra 8-pin cables if both new cards are 3× 8-pin; DIY 360 mm radiator trays and fans; a C19/C20 PDU or a dedicated 16/20 A circuit (electrician).

---

## Build checklist (guidelines)

1. Confirm **M2_2 empty** and **PCI_E2 empty** so PCI_E1 stays x16. Boot SSD in **M2_1**.
2. Host adapter in PCI_E1, two 75 cm SlimSAS cables to the 5× switch, five GPUs in the switch, sixth GPU on the 50 cm riser from PCI_E3.
3. Keep the **PX-1600** as primary (board, CPU, drives, both FTW3 3090s). Add the **PX-2200** as secondary (both Hybrids, both new 3090-class cards, switch EPS) with Add2PSU.
4. Mount both 360 mm Hybrid radiators on the long sides, pumps below or level with the rads as the AIO allows.
5. Put the rig on a dedicated C19/C20 circuit. The current **32 A / 7.36 kW** service is enough for a ~3.1 kW rig plus a normal house; a move toward the **40 A / 9.2 kW** instalação is optional and does not require the 10.35 kVA official step.
6. Optional: `nvidia-smi -pl` only if you want quieter thermals or more kitchen headroom.

### On buying the next 3090 before the rig

A guideline only: the current board can run two cards well (or a third in the chipset x4 slot). A fourth, fifth or sixth card is waiting on the frame, the switch, the PX-2200 and the radiator mounts. Buying the next 3090 now is reasonable if the price or stock is at risk and there is somewhere safe to store and test it; otherwise waiting for those parts avoids a card that sits unused or is squeezed onto today's x8/x4 setup. It is not a blocker for ordering the PX-2200 and the switch kit.

---

*Research notes by Rogue Play (Fernandes's). No orders were placed. These are guidelines, not rules.*
