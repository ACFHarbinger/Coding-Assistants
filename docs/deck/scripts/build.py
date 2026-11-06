"""Build editable anime-only presentations and matching speaker notes."""
from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from content import DECKS, SOURCES
OUT=Path(__file__).resolve().parents[1]
BG='111827'; PANEL='202B40'; FG='EDF3FF'; TEAL='65D8D0'; PINK='EC91BB'; GOLD='F5CA76'
def shape(s,x,y,w,h,color=PANEL,kind=MSO_SHAPE.RECTANGLE):
 a=s.shapes.add_shape(kind,Inches(x),Inches(y),Inches(w),Inches(h));a.fill.solid();a.fill.fore_color.rgb=RGBColor.from_string(color);a.line.fill.background();return a
def text(s,t,x,y,w,h,size=18,color=FG,bold=False,link=None):
 a=s.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h));a.text_frame.word_wrap=True
 for i,line in enumerate(t.split('\n')):
  p=a.text_frame.paragraphs[0] if not i else a.text_frame.add_paragraph();p.text=line;p.font.name='DejaVu Sans';p.font.size=Pt(size);p.font.bold=bold;p.font.color.rgb=RGBColor.from_string(color);p.space_after=Pt(9)
  if link:
   for r in p.runs:r.hyperlink.address=link
 return a
def avatar(s,x,y,k=1,accent=TEAL):
 # Original stylized paper-cut mascot: schematic, not a production character.
 shape(s,x+.38*k,y,.9*k,.65*k,'6773A6',MSO_SHAPE.OVAL)
 shape(s,x+.48*k,y+.25*k,.7*k,.7*k,'F2D1BB',MSO_SHAPE.OVAL)
 for dx in [.64,.94]:shape(s,x+dx*k,y+.5*k,.09*k,.15*k,BG,MSO_SHAPE.OVAL)
 shape(s,x+.35*k,y+.92*k,1*k,1.15*k,accent,MSO_SHAPE.TRAPEZOID)
 shape(s,x+.42*k,y+1.97*k,.3*k,.6*k,'6773A6');shape(s,x+.98*k,y+1.97*k,.3*k,.6*k,'6773A6')
 shape(s,x+.3*k,y+2.5*k,.5*k,.14*k,GOLD);shape(s,x+.95*k,y+2.5*k,.5*k,.14*k,GOLD)
def graphic(s,d):
 k=d['kind'];items=d['items']
 if k=='cards':
  for j,t in enumerate(items):
   x=.65+(j%2)*6.2;y=2.65+(j//2)*1.65;shape(s,x,y,5.95,1.4);text(s,f'0{j+1}',x+.2,y+.15,.7,.4,15,TEAL);text(s,t,x+1,y+.25,4.65,.95,22)
 elif k in ('flow','loop'):
  for j,t in enumerate(items):
   x=.65+j*3.12;shape(s,x,3.05,2.9,1.9);text(s,str(j+1),x+.2,3.2,.5,.4,18,TEAL);text(s,t,x+.2,3.8,2.5,1,20)
   if j<3:text(s,'→',x+2.88,3.45,.3,.5,19,TEAL)
  if k=='loop':text(s,'Observe preview  →  compare against brief  →  accept or undo',1,5.7,11.5,.6,23,PINK)
 elif k in ('hero','character','assetmap'):
  avatar(s,1,2.7,1.25)
  for j,t in enumerate(items):text(s,t,4,2.8+j*.78,8.4,.65,23,TEAL if j==0 else FG)
 elif k=='palette':
  for j,c in enumerate([BG,'6773A6',TEAL,PINK,GOLD]):shape(s,.8+j*2.5,2.7,2.25,1.2,c)
  for j,t in enumerate(items):text(s,t,.8+(j%2)*6.2,4.3+(j//2)*.8,5.8,.65,21)
 elif k=='layers':
  for j,t in enumerate(items):
   shape(s,1+j*.25,2.6+j*.67,7,.55);text(s,t,1.2+j*.25,2.62+j*.67,6.6,.5,19,TEAL if j==0 else FG)
  text(s,'EDITABLE\nMASTER',9.2,3.5,3,1.4,26,PINK,True)
 elif k=='matrix':
  for j,cfg in enumerate([4,5.5,7]):
   for r,step in enumerate([20,28,36]):
    shape(s,3.3+j*2.95,2.8+r*.9,2.7,.7);text(s,f'{step} steps / CFG {cfg}',3.4+j*2.95,2.9+r*.9,2.5,.5,15)
  text(s,'Fixed seed\nFixed prompt\nFixed size',.7,3.1,2.4,2,20,TEAL)
  text(s,'Experiment matrix — no quality ranking implied',.8,6,11,.5,20,PINK)
 elif k=='timing':
  for j,(t,a,b) in enumerate(zip(items,[0,0,.3],[1,.7,1])):
   y=2.9+j*1; text(s,t,.7,y,5,.65,18);shape(s,6,y+.1,6,.3);shape(s,6+a*6,y+.1,(b-a)*6,.3,TEAL)
  text(s,'0% sampling                                  100%',6,6,6,.5,15,PINK)
 elif k=='cardframe':
  shape(s,1,2.55,2.25,3.6,'6773A6');shape(s,1.15,2.7,1.95,2.4,PANEL);avatar(s,1.5,2.8,.8)
  shape(s,1.15,5.25,1.95,.7,GOLD)
  for j,t in enumerate(items):text(s,t,4.2,2.8+j*.8,8,.65,23)
 elif k=='icons':
  for j,typ in enumerate([MSO_SHAPE.LIGHTNING_BOLT,MSO_SHAPE.PENTAGON,MSO_SHAPE.STAR_5_POINT]):
   shape(s,1+j*4.1,2.7,2,2,[TEAL,PINK,GOLD][j],typ);text(s,items[j],.8+j*4.1,5,3.9,1,19)
  text(s,items[-1],1,6.2,11,.5,19,TEAL)
 elif k=='sprites':
  for j in range(4):
   shape(s,.7+j*3.1,2.65,2.8,3.25);avatar(s,1.3+j*3.1,2.9,.9,[TEAL,PINK,TEAL,GOLD][j]);shape(s,.8+j*3.1,5.5,2.6,.03,PINK)
   text(s,items[j],.8+j*3.1,6,2.7,.7,16)
 elif k=='atlas':
  for j in range(8):
   x=.8+(j%4)*1.55;y=2.65+(j//4)*1.65;shape(s,x,y,1.4,1.5,'6773A6');avatar(s,x+.25,y+.1,.48)
  for j,t in enumerate(items):text(s,t,7.5,2.8+j*.8,5,.65,21)
 elif k=='alpha':
  for j,c in enumerate([BG,'EEEEEE','A24F90']):
   shape(s,.8+j*4.15,2.65,3.8,3.45,c);avatar(s,1.8+j*4.15,2.9,1)
  text(s,'Same stylized source • compare hair, outline and transparent gaps',.8,6.35,12,.4,18,TEAL)
 elif k=='background':
  shape(s,.7,2.6,7.2,3.8,'6773A6');shape(s,.7,4.7,7.2,1.7,'34445F')
  for j in range(4):shape(s,.9+j*1.9,3.4,1.4,1.8,'455779',MSO_SHAPE.ISOSCELES_TRIANGLE)
  shape(s,2.3,4.6,3.8,1.4,PANEL);text(s,'QUIET PLAY AREA',2.7,5,3,.6,18,TEAL)
  for j,t in enumerate(items):text(s,t,8.3,2.7+j*.8,4.3,.7,18)
 elif k=='vfx':
  for j in range(4):
   size=[.4,1.8,1,.3][j];shape(s,1.8+j*3-size/2,4-size/2,size,size,[TEAL,GOLD,PINK,TEAL][j],MSO_SHAPE.STAR_5_POINT);text(s,items[j],.7+j*3.1,5.5,2.8,.8,19)
 elif k=='memory':
  for j,t in enumerate(items):
   text(s,t,.8,2.75+j*.8,9,.65,23)
  shape(s,10.2,3, .6,1,TEAL);shape(s,11.2,3,.6,3,PINK)
  text(s,'SCHEMATIC',9.7,6.2,3,.4,12,TEAL)
for name,slides in DECKS.items():
 used=list(dict.fromkeys(''.join(d['refs'] for d in slides)))
 p=Presentation();p.slide_width=Inches(13.333);p.slide_height=Inches(7.5)
 notes=[f'# {slides[0]["title"]}\n\n## Contents\n\n']
 notes += [f'- {i}. {d["title"]}\n' for i,d in enumerate(slides,1)]
 for i,d in enumerate(slides,1):
  s=p.slides.add_slide(p.slide_layouts[6]);s.background.fill.solid();s.background.fill.fore_color.rgb=RGBColor.from_string(BG)
  text(s,'ROGUE PLAY / ANIME STUDIO',.6,.3,12,.4,12,TEAL,True);text(s,d['title'],.6,.95,12.1,.85,31,FG,True);text(s,d['sub'],.6,1.9,12.1,.55,18,'B0BED4')
  graphic(s,d)
  for j,key in enumerate(d['refs']):
   label,url=SOURCES[key];text(s,label,.65+j*4.1,6.92,4,.25,10,TEAL,link=url)
  text(s,f'{i:02d} / {len(slides):02d}  •  06 NOV 2026  •  Original schematics; not inference results',.65,7.22,12,.2,9,'B0BED4')
  src='\n'.join(f'{SOURCES[k][0]}: {SOURCES[k][1]}' for k in d['refs']);s.notes_slide.notes_text_frame.text=d['note']+'\n\n'+src
  notes.append(f'\n## {i}. {d["title"]}\n\n{d["sub"]}\n\n'+ '\n'.join('- '+t for t in d['items'])+'\n\n'+d['note']+'\n\n'+src+'\n')
 for start in range(0,len(used),4):
  s=p.slides.add_slide(p.slide_layouts[6]);s.background.fill.solid();s.background.fill.fore_color.rgb=RGBColor.from_string(BG);text(s,'Primary sources',.6,.8,12,1,34,TEAL,True)
  for j,key in enumerate(used[start:start+4]):
   label,url=SOURCES[key];text(s,label,.7,2.1+j*1.1,12,.5,22,TEAL,link=url);text(s,url,.7,2.6+j*1.1,12,.45,12)
  s.notes_slide.notes_text_frame.text='Sources checked 6 November 2026. Documentation does not establish local compatibility or benchmark results.'
 p.core_properties.title=slides[0]['title'];p.core_properties.subject='Anime-only game asset production'
 # Make dark-background hyperlinks readable in PPTX and PDF.
 from lxml import etree
 for rel in p.part.rels.values():
  if 'theme' in rel.reltype:
   root=etree.fromstring(rel.target_part.blob);ns={'a':'http://schemas.openxmlformats.org/drawingml/2006/main'}
   for tag in ('hlink','folHlink'):
    for el in root.findall('.//a:'+tag,ns):
     for child in list(el):el.remove(child)
     etree.SubElement(el,'{'+ns['a']+'}srgbClr',val=TEAL)
   rel.target_part._blob=etree.tostring(root)
 p.save(OUT/(name+'.pptx'));(OUT/(name+'_Notes.md')).write_text(''.join(notes))
 print(name,len(p.slides),'slides')
