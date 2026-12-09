"""Verify V5 production artifacts, optionally the local radio ZIPs and Astro dist."""
import argparse, csv, hashlib, io, json, re, zipfile
from pathlib import Path
from PIL import Image
P=Path(__file__).resolve().parent
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def jsonread(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def main():
 parser=argparse.ArgumentParser()
 parser.add_argument('--radio-dir',type=Path)
 parser.add_argument('--dist',type=Path)
 args=parser.parse_args()
 m=jsonread(P/'Covers/manifest.json'); r=m['releases'];qa=jsonread(P/'layout_qa.json');cat=jsonread(P/'catalogue_manifest.json')
 assert len(r)==len(cat)==10 and sum(len(x['tracks']) for x in r)==49
 assert sha(P/'TRACK-REGISTRY.tsv')==m['registry_sha256']
 assert sha(P/'logo-footer-dark.svg')==m['logo_sha256']
 with (P/'TRACK-REGISTRY.tsv').open(encoding='utf-8-sig') as f:reg={(x['release_id'],int(x['track'])):x for x in csv.DictReader(f,delimiter='\t')}
 assert len(reg)==49
 backs=fronts=images=audio=0
 for rel,c in zip(r,cat):
  key=rel['id'];assert c['release']==key and c['title']==rel['title'] and c['subtitle']==rel['subtitle']
  assert sha(P/'Illustrations'/(key+'.jpg'))==rel['illustration_sha256']
  assert len(c['track_QA'])==len(rel['tracks'])
  back=[x['text'] for x in qa if x['cover']==key+'_Back'];front=[x['text'] for x in qa if x['cover']==key+'_Front']
  for i,(t,row) in enumerate(zip(rel['tracks'],c['track_QA']),1):
   q=reg[key[:2],i]
   assert t['display_composer']==q['proposed_composer'] and t['work']==q['proposed_title']
   assert t['evidence_status']==q['evidence_status'] and t['work']==row['work'] and t['composer']==row['composer']
   assert abs(t['duration_seconds']-row['duration_seconds'])<.002
   assert t['work'] in back and any(x.startswith(t['composer']) for x in back)
   backs+=1
   if not rel['single']:
    assert t['display_composer'] in front and t['front_work'] in front
    fronts+=1
  for f in rel['files']:
   path=P/'Covers'/f['name']; assert sha(path)==f['sha256']
   with Image.open(path) as im:assert im.size==(3000,3000);im.verify()
   images+=1
  if args.radio_dir:
   p=args.radio_dir/c['file'];assert sha(p)==c['sha256']
   with zipfile.ZipFile(p) as z:
    assert z.testzip() is None
    assert sum(n.lower().endswith('.wav') for n in z.namelist())==len(rel['tracks'])
    assert not any(n.lower().endswith('.mp3') for n in z.namelist())
    for f in rel['files']:
     n='artwork/front.jpg' if '_Front_' in f['name'] else 'artwork/back.jpg'
     assert hashlib.sha256(z.read(n)).hexdigest()==f['sha256']
    meta=json.loads(z.read('metadata.json'));assert meta['title']==rel['title']
    rows=list(csv.DictReader(io.StringIO(z.read('tracklist.csv').decode('utf-8-sig'))));assert len(rows)==len(rel['tracks'])
    for row,t,prior in zip(rows,rel['tracks'],c['track_QA']):
     assert row['composer']==t['composer'] and row['work']==t['work']
     with z.open(row['file']) as f:assert hashlib.file_digest(f,'sha256').hexdigest()==row['sha256']==prior['sha256']
     audio+=1
 assert (backs,fronts,images)==(49,41,20)
 assert len(qa)==548 and min(x['font_px'] for x in qa)>=37
 print('PASS: 49 reverse pairs, 41 anthology front pairs, 20 images, 548 text blocks')
 if args.radio_dir:assert audio==49;print('PASS: 49 audio SHA-256, 10 ZIP CRC and metadata')
 if args.dist:
  assets=args.dist/'orchestra/covers-v5-20261209';assert len(list(assets.glob('*.webp')))==10
  public=P.parents[2]/'public/orchestra/covers-v5-20261209'
  for p in assets.glob('*.webp'):assert sha(p)==sha(public/p.name)
  for rel,n in [('bg/index.html',9),('en/index.html',9),('bg/recordings/index.html',10),('en/recordings/index.html',10)]:
   s=(args.dist/rel).read_text(encoding='utf-8')
   links=re.findall(r'<a[^>]*data-432-cover="([^"]+)"[^>]*href="(https://432orchestra\.bandcamp\.com/[^"]+)"[^>]*>\s*<img[^>]*src="(/orchestra/covers-v5-20261209/[^"]+)"',s)
   assert len(links)==n,(rel,len(links),n)
   assert 'Six Notturni (Canzonettas)' in s and 'I. Allegro' in s
   for k,u,a in links:assert k+'.webp'==a.split('/')[-1] and (assets/(k+'.webp')).exists()
  print('PASS: 4 pages, 38 V5 cover instances, 10 V5 assets')
  archive=args.dist/'orchestra/archive-covers-20261209'
  assert len(list(archive.glob('*.webp')))==2
  for lang in ('bg','en'):
   html=(args.dist/lang/'recordings/index.html').read_text(encoding='utf-8')
   cards=[a for a in re.findall(r'<article\b[^>]*>.*?</article>',html,re.S) if 'data-432-cover=' in a]
   assert len(cards)==12
   for card in cards:
    archived='/orchestra/archive-covers-20261209/' in card
    buy='Слушайте и купете' if lang=='bg' else 'Listen &amp; buy'
    assert (buy in card)!=archived
   assert sum('/orchestra/archive-covers-20261209/' in c for c in cards)==2
  print('PASS: 2 archival covers and listen-only actions in both languages')
if __name__=='__main__':main()
