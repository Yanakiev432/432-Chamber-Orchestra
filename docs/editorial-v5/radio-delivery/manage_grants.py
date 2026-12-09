"""Server-side grant issuer; no plaintext code is printed or committed."""
import argparse, json, os, re, secrets, hashlib, time
from pathlib import Path
ROOT=Path('/home/hzorche/432-radio-private-v5-20261209')
def write_private(p,content):
 fd=os.open(str(p),os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,'w',encoding='utf-8') as f:f.write(content)
def main():
 ap=argparse.ArgumentParser()
 sub=ap.add_subparsers(dest='command');sub.required=True
 issue=sub.add_parser('issue');issue.add_argument('label');issue.add_argument('--hours',type=int,default=720);issue.add_argument('--releases',nargs='+',required=True)
 revoke=sub.add_parser('revoke');revoke.add_argument('label')
 a=ap.parse_args()
 assert re.fullmatch(r'[A-Za-z0-9_-]{1,60}',a.label)
 grantdir=ROOT/'grants';vault=ROOT/'issued'
 for p in (grantdir,vault):assert p.is_dir() and p.stat().st_mode&0o077==0
 linkfile=vault/(a.label+'.txt')
 if a.command=='revoke':
  removed=0
  for p in grantdir.glob('*.json'):
   g=json.loads(p.read_text(encoding='utf-8'))
   if g['label']==a.label:p.unlink();removed+=1
  if linkfile.exists():linkfile.unlink()
  print('revoked',a.label,removed);return
 assert 1<=a.hours<=720
 assert not linkfile.exists()
 ids=sorted(set(a.releases));m=json.loads((ROOT/'manifest.json').read_text(encoding='utf-8'))
 assert ids and all(i in m for i in ids)
 token=secrets.token_hex(32);exp=int(time.time())+a.hours*3600
 path=grantdir/(hashlib.sha256(token.encode()).hexdigest()+'.json')
 write_private(path,json.dumps({'label':a.label,'expires':exp,'releases':ids}))
 try:write_private(linkfile,'https://432hz-orchestra.com/radio-delivery/#'+token+'\n')
 except BaseException:path.unlink();raise
 print('issued',a.label,'releases',','.join(ids),'expiry',exp,'private_file',linkfile)
if __name__=='__main__':main()
