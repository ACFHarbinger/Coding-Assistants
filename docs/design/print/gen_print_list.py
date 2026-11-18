# Generates print-list.md and print-list.html (then: google-chrome --headless --print-to-pdf=print-list.pdf print-list.html).
# Card data is copied from docs/prototypes/PAPER-PROTOTYPE-CARDS.md; update both together.
import html
S = [  # name, cost, effect, copies, starting copies
 ("Strike",1,"Deal 6 damage to one enemy.",3,2),
 ("Block",1,"Gain 5 block.",3,2),
 ("Draw",0,"Draw 2 cards.",1,1),
 ("Energy",0,"Gain 1 energy this turn.",1,0),
 ("Weak",1,"Apply 1 Weak to one enemy (it deals 25% less for 2 of its turns).",1,1),
 ("Feint",1,"Deal 4 damage. Draw 1.",1,1),
 ("Parry",1,"Gain 4 block. If you took no hit last enemy phase, gain 2 more block.",1,0),
 ("Advance",2,None,1,0),
 ("Withdraw",1,"Gain 6 block. Discard 1 card.",1,1),
 ("Focus",1,"Your next attack this turn deals +3.",1,0),
 ("Pressure",2,"Deal 4 damage to all enemies.",1,0),
 ("Recover",1,"Heal 4. Exhaust (remove from this fight).",1,0),
]
ADV = {"P-A": "Deal 9 damage. +1 Allure.", "P-B": "Deal 9 damage."}
A = [("Tempt",1,"Deal 5. +2 Allure.",1),("Tease",0,"+1 Allure. Draw 1.",1),("Hold Back",1,"Gain 6 block. −1 Allure (min 0).",0),
 ("Escalate",2,"Deal 4. +3 Allure. If Allure ≥ 7, deal 4 more.",0),("Soften",1,"Apply 1 Weak. +1 Allure.",0),
 ("Break Point",1,"If Allure ≥ 7, deal 12. Otherwise deal 5 and +2 Allure.",0),
 ("Afterglow",0,"If Climax/Break fired this fight, heal 6 and draw 1. Otherwise +1 Allure.",0),
 ("Mutual Gaze",2,"+2 Allure. Enemy loses 3 block. If in Abandon, also deal 6.",0)]
B = [("Weave Strike",1,"Deal 5. Flip.","Deal 8.",1),("Weave Guard",1,"Gain 7 block.","Gain 4 block. Deal 3.",1),
 ("Pivot",0,"Flip. Draw 1.","Flip. Gain 1 energy.",0),("Measured Cut",2,"Deal 10. Gain 3 block.","Deal 14.",0),
 ("Lunge",1,"Deal 4. Flip.","Deal 6 to all enemies.",0),("Anchor",1,"Gain 5 block. If in Composure, retain this.","Deal 5. Flip to Composure.",0),
 ("Tempo",1,"Draw 2. Discard 1.","Draw 1. +1 energy next turn.",0),("Cross",2,"Deal 6. Flip. Gain 4 block.","Deal 11. Flip.",0)]
E = [("Sparring Partner",22,"Attack 6 → Attack 8 → Block 5"),("Street Duelist",28,"Attack 7 → Apply Weak → Attack 10"),
 ("Twin Blades (one unit)",34,"Attack 5×2 → Block 8 → Attack 12"),("Rival Adept (elite)","45–50, provisional","Attack 9 → Block 10 + Attack 6 → Charge (telegraph) → Attack 16")]
def deck(p):
    rows=[]
    for n,c,e,k,s in S: rows.append((n,c,e or ADV[p],None,p,"shared",k,s))
    if p=="P-A":
        for n,c,e,s in A: rows.append((n,c,e,None,p,"hook",1,s))
    else:
        for n,c,e1,e2,s in B: rows.append((n,c,e1,e2,p,"hook",1,s))
    return rows
D = {"P-A":deck("P-A"),"P-B":deck("P-B")}
tot = {p:sum(r[6] for r in D[p]) for p in D}; st={p:sum(r[7] for r in D[p]) for p in D}
# markdown
md=["# Paper prototype print list (P-A Allure, P-B Stance)","",
"Generated 2026-10-13 by `gen_print_list.py` from `docs/prototypes/PAPER-PROTOTYPE-CARDS.md` (Q20 locked 2026-10-13).",
"Print `print-list.pdf` (A4, 63 × 88 mm boxes, cut on the lines). One box is one physical card.","",
f"Totals: P-A {tot['P-A']} cards ({st['P-A']} in the starting deck), P-B {tot['P-B']} cards ({st['P-B']} starting), plus 4 enemy cards shared by both.",
"Both prototypes have 20 distinct cards; Strike and Block have 3 copies each, so each deck has 24 physical cards.","",
"Paper notes: P-B's Advance has no stance effect (flavour only, per the card doc). Start P-B in Composure (Q17 default).",""]
for p,title in (("P-A","P-A Allure"),("P-B","P-B Stance")):
    md += [f"## {title} ({tot[p]} cards, {st[p]} starting)","","| Name | Cost | Effect | Set | Copies | Starting |","| --- | --- | --- | --- | --- | --- |"]
    for n,c,e,e2,_,kind,k,s in D[p]:
        eff = e if not e2 else f"Composure: {e} / Abandon: {e2}"
        md.append(f"| {n} | {c} | {eff} | {kind} | {k} | {s} |")
    md.append("")
md += ["## Enemies (4, shared)","","| Name | HP | Intent cycle (repeat) |","| --- | --- | --- |"]+[f"| {n} | {h} | {i} |" for n,h,i in E]+["",
"Rival Adept's solo HP is 45–50, provisional until playtesting. The encounter file currently uses 45.","",
"Block clears at the start of the owning side's next turn (rules-v0 Q21).",""]
open("print-list.md","w").write("\n".join(md))
# html cut sheet
def card(n,c,e,e2,p,kind,star):
    eff = f'<div class="f"><b>Composure</b> {html.escape(e)}</div><div class="f ab"><b>Abandon</b> {html.escape(e2)}</div>' if e2 else f'<div class="f">{html.escape(e)}</div>'
    return f'<div class="card {p}"><div class="top"><span class="cost">{c}</span><span class="name">{html.escape(n)}</span></div><div class="body">{eff}</div><div class="foot">{p} · {kind}{" · ★ start" if star else ""}</div></div>'
cards=[]
for p in ("P-A","P-B"):
    for n,c,e,e2,_,kind,k,s in D[p]:
        for i in range(k): cards.append(card(n,c,e,e2,p,kind,i<s))
for n,h,i in E:
    cards.append(f'<div class="card EN"><div class="top"><span class="cost">{h}</span><span class="name">{html.escape(n)}</span></div><div class="body"><div class="f">HP {h}</div><div class="f">{html.escape(i)}</div></div><div class="foot">Enemy · both decks</div></div>')
pages=[cards[i:i+9] for i in range(0,len(cards),9)]
css="""@page{size:A4;margin:8mm}body{margin:0;font-family:DejaVu Sans,Arial,sans-serif}
.page{display:grid;grid-template-columns:repeat(3,63mm);grid-auto-rows:88mm;gap:0;justify-content:center;page-break-after:always}
.card{box-sizing:border-box;border:0.4mm dashed #444;padding:3mm;display:flex;flex-direction:column}
.top{display:flex;align-items:center;gap:2mm;border-bottom:0.3mm solid #999;padding-bottom:1.5mm}
.cost{display:inline-block;min-width:7mm;height:7mm;border-radius:50%;border:0.5mm solid #000;text-align:center;line-height:7mm;font-weight:bold;font-size:4mm}
.name{font-weight:bold;font-size:4mm}.body{flex:1;font-size:3.3mm;line-height:1.35;padding-top:2mm}.f{margin-bottom:2mm}
.ab{border-top:0.3mm dotted #999;padding-top:1.5mm}.foot{font-size:2.6mm;color:#333;border-top:0.3mm solid #999;padding-top:1mm}
.P-A .top{background:#fde8ef}.P-B .top{background:#e6effc}.EN .top{background:#eee}
.cover{page-break-after:always;font-size:3.6mm;padding:6mm}table{border-collapse:collapse;font-size:3mm}td,th{border:0.2mm solid #999;padding:0.8mm 1.5mm}"""
cover = f"<div class='cover'><h2>Rogue Play paper prototypes: print list</h2><p>P-A Allure: {tot['P-A']} cards ({st['P-A']} starting ★). P-B Stance: {tot['P-B']} cards ({st['P-B']} starting ★). 4 enemy cards shared. Total {len(cards)} boxes on {len(pages)} pages, 63 × 88 mm. Cut on the dashed lines.</p><p>Shared primitives locked 2026-10-13 (Q20). P-B's Advance has no stance effect on paper. Start P-B in Composure (Q17 default). P-A meter: 0–10, bands 0–3 Composure, 4–6 Neutral, 7–10 Abandon; at 10, Climax/Break (enemy skips next intent, meter drops to 5). Rival Adept's solo HP is 45–50, provisional until playtesting. The encounter file currently uses 45.</p></div>"
open("print-list.html","w").write(f"<!doctype html><html><head><meta charset='utf-8'><style>{css}</style></head><body>{cover}"+"".join(f"<div class='page'>{''.join(pg)}</div>" for pg in pages)+"</body></html>")
print(tot, st, len(cards), len(pages))
