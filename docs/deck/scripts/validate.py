"""Check deck integrity, notes, links, and slide canvas bounds."""
from pathlib import Path
from pptx import Presentation
root=Path(__file__).resolve().parents[1]
for name in ('Anime_Art_Production','Anime_Game_Asset_Delivery'):
 p=Presentation(root/(name+'.pptx')); links=0
 for i,s in enumerate(p.slides,1):
  assert s.has_notes_slide and s.notes_slide.notes_text_frame.text.strip(),(name,i,'notes')
  for sh in s.shapes:
   assert sh.left>=0 and sh.top>=0 and sh.left+sh.width<=p.slide_width and sh.top+sh.height<=p.slide_height,(name,i,sh.name)
   if sh.has_text_frame:
    links+=sum(bool(r.hyperlink.address) for para in sh.text_frame.paragraphs for r in para.runs)
 assert links>5
 print(name,len(p.slides),'slides;',links,'links; notes and bounds OK')
