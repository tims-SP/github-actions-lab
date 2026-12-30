import json,sys,urllib.request,tarfile,zipfile,hashlib,os,pathlib
# Fetch official release metadata; only named assets, verify publisher digest where supplied.
repo,tag,pattern=sys.argv[1:4]
import re
u=f'https://api.github.com/repos/{repo}/releases/tags/{tag}'
req=urllib.request.Request(u,headers={'User-Agent':'cavetto-lab'})
with urllib.request.urlopen(req) as r:d=json.load(r)
matches=[a for a in d['assets'] if re.fullmatch(pattern,a['name'])]
print('ASSET_NAMES',*[a['name'] for a in d['assets']],flush=True)
assert matches,pattern
a=matches[0];print('SELECT_ASSET',a['name'],flush=True)
p=pathlib.Path(a['name'])
urllib.request.urlretrieve(a['browser_download_url'],p)
if a.get('digest','') and a['digest'].startswith('sha256:'):assert hashlib.sha256(p.read_bytes()).hexdigest()==a['digest'][7:]
if p.name.endswith('.zip'):
 with zipfile.ZipFile(p) as z:z.extractall('.')
else:
 with tarfile.open(p) as z:z.extractall('.',filter='data')
