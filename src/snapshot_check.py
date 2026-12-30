# Equivalent public-node snapshot to the previous JS Scene verifier.
import json, pathlib, sys
d=pathlib.Path(__file__).resolve().parent.parent
expected=json.loads((d/'fixtures/expected.json').read_text(encoding="utf-8"))
apps=['feed-reader','staging-board','file-manager']
class Scene:
 def __init__(self):self.nodes={};self.root=None;self.ops=0
 def apply(self,batches):
  for batch in batches:
   for op in batch:
    self.ops+=1; k,i,*rest=op;n=self.nodes.get(i)
    if k=='create':
     kind,tag,text=rest;self.nodes[i]={'kind':kind,'tag':tag,'text':text,'attrs':{},'events':{},'children':[],'parent':None}
     if kind=='fragment' and self.root is None:self.root=i
    elif k=='attr':n['attrs'][rest[0]]=rest[1]
    elif k=='text':n['text']=rest[0]
    elif k=='event':n['events'][rest[0]]=rest[1]
    elif k=='insert':
     child,before=rest;c=self.nodes[child];p=c['parent']
     if p is not None:self.nodes[p]['children']=[x for x in self.nodes[p]['children'] if x!=child]
     at=n['children'].index(before) if before in n['children'] else len(n['children']);n['children'].insert(at,child);c['parent']=i
    elif k=='remove':
     child=rest[0];n['children']=[x for x in n['children'] if x!=child];self.nodes[child]['parent']=None
    elif k!='motion':raise ValueError(k)
 def snapshot(self):
  o={}
  def text(i):
   n=self.nodes[i]
   return n['text'] if n['kind']=='text' else ''.join(text(c) for c in n['children'])
  def walk(i):
   n=self.nodes[i];a=n['attrs'];e=n['events']
   if a.get('id'):
    v=a.get('value')
    if isinstance(v,str) and v.startswith(("{","[")):
     try:v=json.dumps(json.loads(v),ensure_ascii=False,sort_keys=True,separators=(",",":"))
     except:pass
    r={'tag':n['tag'],'name':a.get('name') if a.get('name') is not None else text(i),'value':v,'disabled':bool(a.get('disabled')),'click':bool(e.get('click')),'input':bool(e.get('input'))}
    if n['tag']=='virtual_list':r.update({k:a.get(k) for k in ('scrollToIndex','itemCount','itemHeight')})
    o[a['id']]=r
   for c in n['children']:walk(c)
  walk(self.root);return o
for p in map(pathlib.Path,sys.argv[1:]):
 scenes=[Scene() for _ in apps]
 items=json.loads(p.read_text(encoding="utf-8"))
 if len(items)!=131:print("SKIP",p.name,len(items));continue
 for item in items: scenes[item['app']].apply(item['value']['batches'])
 for a,s in zip(apps,scenes):
  actual=s.snapshot();want=expected[a]['final']
  diff=[k for k in sorted(set(actual)|set(want)) if actual.get(k)!=want.get(k)]
  print('SNAPSHOT',p.name,a,'ops',s.ops,'expect',expected[a]['sceneOps'],'diff',len(diff),diff[:10])
