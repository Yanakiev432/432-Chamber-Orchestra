"""Two web-only archive covers. No invented art, metadata or audio."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import argparse, json, hashlib, zipfile
P=Path(__file__).resolve().parent
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument('--fonts',type=Path,required=True)
 ap.add_argument('--output',type=Path,required=True)
 a=ap.parse_args();a.output.mkdir(parents=True,exist_ok=True)
 logo=Image.open(P/'logo-original-render.png').convert('RGBA')
 logo=logo.resize((800,140),Image.Resampling.LANCZOS)
 ivory='#F0E8D9';gold='#C7A76D'
 def draw_line(d,s,y,size,kind,fill=ivory):
  f=ImageFont.truetype(str(a.fonts/({'title':'CormorantGaramond[wght].ttf','body':'EBGaramond[wght].ttf','sans':'Inter[opsz,wght].ttf'}[kind])),size)
  assert d.textlength(s,font=f)<2660,s
  d.text((1500,y),s,font=f,fill=fill,anchor='mt')
 entries=[
 ('11_elgar_elegy_archive','#34352F','ARCHIVE RECORDING','Edward Elgar',['Elegy for Strings','Op. 58'],'1 track'),
 ('12_vivaldi_alla_rustica_demo','#343F40','DEMO RECORDING','Antonio Vivaldi',['Concerto in G major','RV 151, ‘Alla rustica’'],'3 tracks')]
 result=[]
 for key,bg,label,author,title,count in entries:
  im=Image.new('RGB',(3000,3000),bg);d=ImageDraw.Draw(im);im.paste(logo,(145,100),logo)
  f=ImageFont.truetype(str(a.fonts/'Inter[opsz,wght].ttf'),57)
  d.text((2855,140),'A = 432 Hz',font=f,fill=gold,anchor='rt')
  d.line((145,290,2855,290),fill=gold,width=3)
  draw_line(d,'FROM THE ARCHIVE',530,70,'sans',gold)
  draw_line(d,'2013',680,185,'title')
  d.line((1225,925,1775,925),fill=gold,width=3)
  draw_line(d,author,1130,115,'body')
  for i,t in enumerate(title):draw_line(d,t,1350+215*i,170,'title')
  d.rectangle((600,2040,2400,2300),outline=gold,width=4)
  draw_line(d,label,2130,79,'sans',gold)
  d.line((145,2590,2855,2590),fill=gold,width=3)
  draw_line(d,'432 Chamber Orchestra',2675,100,'body')
  draw_line(d,count+'  ·  Archival edition',2830,50,'sans',gold)
  p=a.output/(key+'.webp');im.resize((1200,1200),Image.Resampling.LANCZOS).save(p,quality=90,method=6)
  result.append({'file':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'label':label,'title':title,'web_only':True})
 (a.output/'archive_manifest.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps(result,ensure_ascii=True))
if __name__=='__main__':main()
