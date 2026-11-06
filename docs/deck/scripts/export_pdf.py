"""Export into temporary storage, then replace each finished PDF atomically."""
from pathlib import Path
import subprocess
import tempfile
root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='.deck-export-', dir=root) as tmp:
 work=Path(tmp);profile=work/'profile'
 for name in ('Anime_Art_Production','Anime_Game_Asset_Delivery'):
  subprocess.run(['libreoffice','-env:UserInstallation='+profile.as_uri(),'--headless','--convert-to','pdf','--outdir',str(work),str(root/(name+'.pptx'))],check=True)
  pdf=work/(name+'.pdf')
  if not pdf.is_file() or pdf.stat().st_size<1000:raise RuntimeError('Missing or invalid PDF: '+name)
  pdf.replace(root/pdf.name)
