from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps
import csv, json, hashlib, math, re, zipfile, shutil
P=Path(__file__).resolve().parent
S=3000; M=145; R=2855; W=R-M
IVORY='#F0E8D9'; GOLD='#C7A76D'; MUTED='#D5C9B6'
C=P/'Covers'; C.mkdir(exist_ok=True)
WEB=P/'Web'; WEB.mkdir(exist_ok=True)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
reg=json.loads((P/'source_manifest.json').read_text(encoding='utf-8-sig'))
with (P/'TRACK-REGISTRY.tsv').open(encoding='utf-8-sig',newline='') as f:
 rows=list(csv.DictReader(f,delimiter='\t'))
assert len(rows)==49
registry={(r['release_id'],int(r['track'])):r for r in rows}
assert len(registry)==49
FONTS={'title':'CormorantGaramond[wght].ttf','body':'EBGaramond[wght].ttf','italic':'EBGaramond-Italic[wght].ttf','sans':'Inter[opsz,wght].ttf'}
CACHE={}
def font(kind,size):
 key=kind,int(size)
 if key not in CACHE:
  f=ImageFont.truetype(str(P/'_fonts'/FONTS[kind]),int(size))
  try:f.set_variation_by_axes([400 if b'Weight' in a['name'] else a['default'] for a in f.get_variation_axes()])
  except (ValueError,OSError):pass
  CACHE[key]=f
 return CACHE[key]
assert sha(P/'logo-footer-dark.svg')=='b4b4a6eab3a27dad2a6126438568596d42d06ea84b33b5596ad4a1b9f981f4f1'
LOGO=Image.open(P/'logo-original-render.png').convert('RGBA').resize((800,140),Image.Resampling.LANCZOS)
def plain(s,kind='body'):return [(s,kind)]
def work(s,kind='body'):
 # Italicise named dramatic works, named cycles and cantatas; generic forms remain roman.
 named=['Gianni Schicchi','Cavalleria rusticana','Carmen','Te Deum','The Four Seasons','The Nutcracker','Water Music','Solomon','Sorochyntsi Fair','Suite bergamasque','Herz und Mund und Tat und Leben']
 for n in named:
  if s.startswith(n) and len(s)>len(n):return [(n,'italic'),(s[len(n):],kind)]
 return [(s,kind)]
def tokens(spans):
 out=[]
 for s,k in spans:
  for a in re.findall(r'\s+|[^\s]+',s):
   if a.isspace():
    if out and out[-1][0]!=' ':out.append((' ',k))
   else:out.append((a,k))
 return out
def layout(d,spans,size,width):
 lines=[];line=[];total=0
 for word,k in tokens(spans):
  f=font(k,size);w=d.textlength(word,font=f)
  if word==' ' and not line:continue
  if total+w>width and word!=' ':
   if not line:raise ValueError(('word too wide',word,size,width))
   if line[-1][0]==' ':line.pop()
   lines.append(line);line=[];total=0
  if word==' ' and not line:continue
  line.append((word,k));total+=w
 if line:
  if line[-1][0]==' ':line.pop()
  if line:lines.append(line)
 return lines
AUDIT=[]; CURRENT=''
def render(d,spans,x,y,w,h,size,minsize,maxlines,fill=IVORY,align='left',leading=1.16):
 assert x>=0 and x+w<=S and y>=0 and y+h<=S,(CURRENT,x,y,w,h)
 if not ''.join(s for s,k in spans).strip():return
 for sz in range(size,minsize-1,-1):
  try:lines=layout(d,spans,sz,w-18)
  except ValueError:continue
  step=math.ceil(sz*leading)
  if len(lines)>maxlines or len(lines)*step>h:continue
  # Anchor at top of glyph, baseline aligned across fonts.
  asc=max(font(k,sz).getmetrics()[0] for _,k in spans)
  # Compute real bounds relative to baseline and centre in the allotted line slot.
  boxes=[]
  for line in lines:
   bounds=[d.textbbox((0,0),s,font=font(k,sz),anchor='ls') for s,k in line if s!=' ']
   top=min(b[1] for b in bounds);bottom=max(b[3] for b in bounds)
   boxes.append((top,bottom))
  if any(b-a>step for a,b in boxes):continue
  break
 else:raise ValueError(('layout overflow',CURRENT,spans,w,h,size,minsize,maxlines))
 for i,line in enumerate(lines):
  tw=sum(d.textlength(s,font=font(k,sz)) for s,k in line)
  xx=x+9 if align=='left' else (x+(w-tw)/2 if align=='center' else x+w-tw-9)
  top,bottom=boxes[i];baseline=y+i*step+(step-(bottom-top))/2-top
  for s,k in line:
   f=font(k,sz)
   if s!=' ':
    bb=d.textbbox((round(xx),round(baseline)),s,font=f,anchor='ls')
    assert bb[0]>=x-3 and bb[2]<=x+w+3 and bb[1]>=y-2 and bb[3]<=y+h+2,(CURRENT,s,bb,(x,y,w,h))
    d.text((round(xx),round(baseline)),s,font=f,fill=fill,anchor='ls')
   xx+=d.textlength(s,font=f)
 AUDIT.append(dict(cover=CURRENT,text=''.join(s for s,k in spans),font_px=sz,lines=len(lines),box=[x,y,w,h]))
def txt(d,s,x,y,w,h,size,minsize,kind='body',fill=IVORY,align='left',maxlines=1):
 return render(d,plain(s,kind),x,y,w,h,size,minsize,maxlines,fill,align)
def panel(im,art,x,y,w,h,contain=True):
 if contain:
  a=ImageOps.contain(art,(w,h),Image.Resampling.LANCZOS)
  im.paste(a,(x+(w-a.width)//2,y+(h-a.height)//2))
 else:im.paste(ImageOps.fit(art,(w,h),method=Image.Resampling.LANCZOS),(x,y))
def canvas(rel):
 im=Image.new('RGB',(S,S),rel['color']);im.paste(LOGO,(M,100),LOGO)
 d=ImageDraw.Draw(im);d.line((M,290,R,290),fill=GOLD,width=3)
 txt(d,'A = 432 Hz',1900,110,R-1900,130,57,51,'sans',GOLD,'right')
 return im,d
def footer_front(d,r):
 d.line((M,2590,R,2590),fill=GOLD,width=2)
 txt(d,r['artist'],M,2610,1390,83,70,53)
 txt(d,r['role'],1565,2610,R-1565,83,61,44,'italic',IVORY,'right')
 cr=r['credits']
 if cr:
  if len(cr)<=3:txt(d,'  ·  '.join(cr),M,2710,W,80,54,42,maxlines=2)
  else:
   txt(d,'  ·  '.join(cr[:2]),M,2703,W,66,55,42)
   txt(d,'  ·  '.join(cr[2:]),M,2770,W,66,55,42)
 txt(d,f"{len(r['tracks'])} {'track' if len(r['tracks'])==1 else 'tracks'}  ·  Total playing time: {r['total']}",M,2855,W,72,43,39,'sans',GOLD)
def front(r,art):
 im,d=canvas(r);key=r['id'][:2];ts=r['tracks']
 if not r['single']:
  heading=r['front_author'] if key=='02' else 'LIVE RECORDING' if key=='01' else 'STRING QUARTET'
  txt(d,heading,M,312,W,88,69 if key=='02' else 49,43,'body' if key=='02' else 'sans',GOLD)
  txt(d,r['title'],M,411,W,184,184,98,'title')
  txt(d,r['subtitle'],M,601,W,88,75,46,'italic',MUTED)
  n=len(ts)
  if key=='02':
   # A square plate preserves all of the approved still-life composition.
   panel(im,art,M,735,1720,1720,True)
   x=1915;cw=R-x;step=270
   for i,t in enumerate(ts):
    yy=760+i*step
    txt(d,f'{i+1:02}',x,yy,74,60,44,40,'sans',GOLD)
    txt(d,t['display_composer'],x+80,yy,cw-80,100,58,43,maxlines=2)
    render(d,work(t['front_work']),x+80,yy+108,cw-80,130,54,40,2,MUTED)
  else:
   cnt=math.ceil(n/2);cw=(W-100)//2;step=152 if n>=12 else 160
   heights=[];width=cw-88
   # Only allocate an extra line when one of the corresponding titles needs it.
   for j in range(cnt):
    pair=[ts[i] for i in [j,j+cnt] if i<n]
    long=any(len(layout(d,work(t['front_work']),48,width-18))>1 for t in pair)
    heights.append(160 if long else 117)
   y=2550-sum(heights)
   panel(im,art,M,715,W,y-755,True)
   for i,t in enumerate(ts):
    x=M+i//cnt*(cw+100);j=i%cnt;yy=y+sum(heights[:j]);step=heights[j]
    txt(d,f'{i+1:02}',x,yy,75,60,44,40,'sans',GOLD)
    txt(d,t['display_composer'],x+88,yy,cw-88,57,52,38)
    render(d,work(t['front_work']),x+88,yy+58,cw-88,step-61,51,39,2,MUTED)
  footer_front(d,r)
 else:
  panel(im,art,1490,345,1365,2500,False)
  w=1240
  txt(d,ts[0]['display_composer'],M,400,w,178,82,60,'body',GOLD,maxlines=2)
  # Semantic manual line breaks, with exact canonical title preserved in the track list.
  lines=r['front_lines']
  yy=700
  for s in lines:
   txt(d,s,M,yy,w,180,158,92,'title',IVORY,maxlines=1);yy+=180
  if r['front_context']:
   txt(d,r['front_context'],M,yy+38,w,245,80,48,'body',MUTED,maxlines=4)
  if key=='10':
   for i,t in enumerate(ts):
    txt(d,t['work'].split(': ')[-1],M,1640+i*106,w,100,66,49,'body',MUTED)
  d.line((M,2135,1385,2135),fill=GOLD,width=2)
  txt(d,r['artist'],M,2190,w,190,72,52,'body',IVORY,maxlines=2)
  txt(d,r['role'],M,2395,w,176,64,47,'italic',IVORY,maxlines=2)
  txt(d,f"{len(ts)} {'track' if len(ts)==1 else 'tracks'}",M,2700,w,65,46,40,'sans',GOLD)
  txt(d,'Total playing time: '+r['total'],M,2770,w,72,46,40,'sans',GOLD)
 return im
def back(r,art):
 im,d=canvas(r);key=r['id'][:2];ts=r['tracks'];n=len(ts)
 heading=r['front_author'] if key=='02' else ('LIVE RECORDING' if key=='01' else 'STRING QUARTET') if not r['single'] else ts[0]['display_composer']
 txt(d,heading,M,312,W,88,68 if key=='02' or r['single'] else 49,43,'body' if key=='02' or r['single'] else 'sans',GOLD)
 txt(d,r['title'],M,414,W,164,152,79,'title')
 txt(d,r['subtitle'],M,586,W,100,66,43,'italic',MUTED,maxlines=2)
 d.line((M,705,R,705),fill=GOLD,width=2)
 cols=2 if n>8 else 1;cnt=math.ceil(n/cols);cw=(W-100)//2 if cols==2 else 1470 if n<=3 else W
 rowh=min(210,math.floor(1380/cnt));start=755
 for i,t in enumerate(ts):
  x=M+i//cnt*(cw+100);y=start+(i%cnt)*rowh
  txt(d,f'{i+1:02}',x,y,80,66,45,38,'sans',GOLD)
  txt(d,t['duration'],x+cw-185,y,185,66,49,39,'sans',GOLD,'right')
  composer=t['composer']+(' · arr. Wolfgang Amadeus Mozart' if key=='02' and i!=4 else '')
  txt(d,composer,x+98,y,cw-303,62,55 if cols==1 else 48,34,maxlines=1)
  render(d,work(t['work']),x+98,y+67,cw-105,rowh-70,59 if cols==1 else 52,38,2,IVORY)
 if n<=3:panel(im,art,1710,755,1145,1330,False)
 d.line((M,2180,R,2180),fill=GOLD,width=2)
 txt(d,'PERFORMERS',M,2200,1400,62,43,39,'sans',GOLD)
 txt(d,'Total playing time: '+r['total'],1620,2200,R-1620,62,47,38,'sans',GOLD,'right')
 txt(d,r['artist'],M,2270,W,78,70,52)
 txt(d,r['role'],M,2353,W,74,60,47,'italic')
 for i,c in enumerate(r['credits']):
  txt(d,c,M+(i%2)*1370,2440+(i//2)*65,1290,63,53,39)
 if r['note']:txt(d,r['note'],M,2585,W,130,48,38,'body',MUTED,maxlines=2)
 txt(d,f"Original release: {r['year']}  ·  Master rights: 432 Hertz Foundation (as declared)",M,2720,W,60,43,35,'sans',MUTED)
 txt(d,'Radio delivery: PCM WAV · 48 kHz · 24 bit · stereo',M,2780,W,60,42,35,'sans',MUTED)
 txt(d,'432hz-orchestra.com  ·  432orchestra@gmail.com',M,2860,W,64,41,35,'sans',GOLD)
 return im
# Preserve legacy verified life dates, not old attribution. Map spelling changes only.
dates={}
for r in reg['releases']:
 for t in r['tracks']:
  for nm,dt in re.findall(r'([^/&]+?)\s+(\((?:c\. |b\. )?\d[^)]*\))',t['composer']):
   dates[nm.strip().strip(',')]=dt
dates['Gottfried von Jacquin']='(1767–1792)'
dates['George Frideric Handel']=dates.get('Georg Friedrich Händel','(1685–1759)')
def full_composer(name):
 parts=name.split(' / ');out=[]
 for n in parts:
  if n=='Roman Hoffstetter (attributed)':out.append('Roman Hoffstetter (1742–1815), attributed');continue
  out.append(n+(' '+dates[n] if n in dates else ''))
 return ' / '.join(out)
release_titles={
 '02':('Six Notturni (Canzonettas)','For three voices and string trio'),
 '05':('Orchestral Suite No. 3 in D major, BWV 1068: II. Air','Arranged for string quartet'),
 '06':('Carmen: Aragonaise (Prelude to Act IV)','Arranged for string quartet'),
 '07':('Gymnopédie No. 1','Arranged for string quartet'),
 '08':('Moment musical in F minor, D 780, No. 3 (Op. 94, No. 3)','Arranged for string quartet'),
 '09':('Divertimento in D major, K. 136 (125a): I. Allegro','Rehearsal recording'),
 '10':('Concerto in G major, RV 151, ‘Alla rustica’','Rehearsal recording')}
single_lines={
 '05':(['Orchestral Suite','No. 3 in D major,','BWV 1068:','II. Air'],'Arranged for string quartet'),
 '06':(['Carmen:','Aragonaise'],'Prelude to Act IV · arranged for string quartet'),
 '07':(['Gymnopédie','No. 1'],'Arranged for string quartet'),
 '08':(['Moment musical','in F minor,','D 780, No. 3','(Op. 94, No. 3)'],'Arranged for string quartet'),
 '09':(['Divertimento','in D major,','K. 136 (125a):','I. Allegro'],'Rehearsal recording'),
 '10':(['Concerto','in G major, RV 151,','‘Alla rustica’'],'Rehearsal recording')}
for r in reg['releases']:
 key=r['id'][:2]; r['legacy_title']=r['title'];r['legacy_subtitle']=r['subtitle']
 if key in release_titles:r['title'],r['subtitle']=release_titles[key]
 if key in single_lines:r['front_lines'],r['front_context']=single_lines[key]
 if key=='01':r['subtitle']='Live concert · Radio edition'
 if key=='02':
  r['front_author']='Gottfried von Jacquin / Wolfgang Amadeus Mozart'
  r['note']='Five canzonettas by Jacquin, arranged by Mozart; K. 549 by Mozart. Recorded at Andrey Stoyanov Hall, Sofia.'
 if key=='04':r['note']='Serenade formerly attributed to Joseph Haydn (1732–1809). Recorded at Andrey Stoyanov Hall, Sofia.'
 if key=='06':r['note']='Aragonaise: high-confidence editorial identification; arranger unidentified.'
 if key=='09':r['note']='Rehearsal excerpt; opening identifies I. Allegro. Complete movement coverage not certified.'
 r['role']=r['role'].replace('conductor & arranger','conductor and arranger')
 for i,t in enumerate(r['tracks'],1):
  row=registry[key,i];t['legacy_composer']=t['composer'];t['legacy_work']=t['work']
  t.update(composer=full_composer(row['proposed_composer']),display_composer=row['proposed_composer'],work=row['proposed_title'],evidence_status=row['evidence_status'],editorial_notes=row['notes'],reference=row['reference'])
  t['front_work']=re.sub(r' \(formerly K\. [^)]+\)$','',t['work']) if key=='02' else t['work']
  if key=='02' and i!=5:t['source_arranger']='Wolfgang Amadeus Mozart'
 if r['single']:r['front_author']=r['tracks'][0]['display_composer']
 artpath=P/'Illustrations'/(r['id']+'.jpg')
 assert sha(artpath)==r['illustration_sha256'],r['id']
 art=Image.open(artpath).convert('RGB')
 r['files']=[]
 for side,fn in [('Front',front),('Back',back)]:
  CURRENT=r['id']+'_'+side
  im=fn(r,art);assert im.size==(S,S)
  p=C/(CURRENT+'_3000.jpg');im.save(p,quality=96,subsampling=0,optimize=True)
  r['files'].append(dict(name=p.name,bytes=p.stat().st_size,sha256=sha(p),width=S,height=S))
  if side=='Front':im.resize((1200,1200),Image.Resampling.LANCZOS).save(WEB/(r['id'].lower()+'.webp'),quality=89,method=6)
 print(r['id'],len(r['tracks']),'PASS',flush=True)
reg['additional_sources']=['https://dme.mozarteum.at/DME/briefe/letter.php?mid=1592','https://hanslick.acdh.oeaw.ac.at/hsl_person_id_137.html']
reg.update(version='V5 British English / LSO Live-inspired editorial standard',registry_source='https://github.com/Yanakiev432/432-Chamber-Orchestra/blob/main/docs/editorial-v5/TRACK-REGISTRY.tsv',registry_sha256=sha(P/'TRACK-REGISTRY.tsv'),registry_git_blob='c0644198a34d80dd8b097fbef1aa8a2da2c9ce62',status='Owner-approved editorial decisions; independent complete score audit remains incomplete.',dimensions=[S,S])
assert len(reg['releases'])==10 and sum(len(r['tracks']) for r in reg['releases'])==49
(C/'manifest.json').write_text(json.dumps(reg,ensure_ascii=False,indent=2),encoding='utf-8')
(P/'layout_qa.json').write_text(json.dumps(AUDIT,ensure_ascii=False,indent=2),encoding='utf-8')
for side in ('Front','Back'):
 files=sorted(C.glob('*_'+side+'_3000.jpg'));assert len(files)==10
 contact=Image.new('RGB',(1800,720),'#101010')
 for i,p in enumerate(files):
  a=Image.open(p);a.thumbnail((360,360));contact.paste(a,(i%5*360,i//5*360))
 contact.save(P/(side.lower()+'_contact.jpg'),quality=90)
for name,folder in [('432_Artwork_V5_20_Covers.zip',C),('web_covers_v5.zip',WEB)]:
 with zipfile.ZipFile(P/name,'w',zipfile.ZIP_STORED) as z:
  for p in sorted(folder.iterdir()):z.write(p,p.name)
 with zipfile.ZipFile(P/name) as z:assert z.testzip() is None
 print(name,sha(P/name),flush=True)
print('COMPLETE',len(AUDIT),'text blocks; minimum font',min(x['font_px'] for x in AUDIT))
