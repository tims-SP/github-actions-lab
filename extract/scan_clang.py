import pathlib,subprocess,json,sys,re,os
P=pathlib.Path(__file__).resolve().parent.parent
selection=json.loads((P/'config/selection.json').read_text())
platform=sys.argv[1]
wanted=set(selection[platform]);methods={};types={}
def walk(node,context=None):
 k=node.get("kind");name=node.get("name","")
 if k=="ObjCInterfaceDecl":context=name
 if k=="ObjCCategoryDecl":
  context=node.get("interface",{}).get("name") or context
 if k=="ObjCMethodDecl" and context:
  ident=context+"."+("-" if node.get("instance",True) else "+")+name
  if ident in wanted:
   methods[ident]={"name":name,"owner":context,"kind":"objc-instance" if node.get("instance",True) else "objc-class","ret":node.get("returnType",{}).get("qualType",""),"ret_canonical":node.get("returnType",{}).get("desugaredQualType"),"args":params(node),"attributes":attrs(node)}
 if k=="FunctionDecl" and name in wanted:
  typ=node.get("type",{}).get("qualType","")
  ret=typ.split(" (",1)[0]
  if ret==typ:ret=typ.split("(",1)[0].strip()
  methods[name]={"name":name,"kind":"function","ret":ret,"args":params(node),"attributes":attrs(node),"signature":typ}
 if k=="RecordDecl" and name in ["_NSRange","NSRange"]:
  fs=[{"name":v.get("name"),"type":v.get("type",{}).get("qualType")} for v in node.get("inner",[]) if v.get("kind")=="FieldDecl"]
  if fs: types[name]={"fields":fs}
 for item in node.get("inner",[]):walk(item,context)
def attrs(x):return [a.get("kind") for a in x.get("inner",[]) if a.get("kind","").endswith("Attr")]
def params(x):return [{"name":a.get("name",""),"type":a.get("type",{}).get("qualType",""),"canonical":a.get("type",{}).get("desugaredQualType"),"attributes":attrs(a)} for a in x.get("inner",[]) if a.get("kind")=="ParmVarDecl"]
def documents(text):
 decoder=json.JSONDecoder();offset=0
 while offset<len(text):
  while offset<len(text) and text[offset].isspace():offset+=1
  if offset==len(text):break
  r,end=decoder.raw_decode(text,offset);yield r;offset=end
def read(cmd):
 p=subprocess.run(cmd,capture_output=True,text=True)
 if p.returncode:print(p.stderr[-4000:],file=sys.stderr);raise RuntimeError("Clang failed "+str(p.returncode))
 for node in documents(p.stdout):walk(node)
if platform=="c":
 path=P/"extract/input.c";path.write_text("#include <sqlite3.h>\n#include <zlib.h>\n")
 read(["clang","-x","c","-fsyntax-only","-Xclang","-ast-dump=json",str(path)])
else:
 path=P/"extract/input.m";path.write_text("#import <Foundation/Foundation.h>\n")
 sdk=subprocess.check_output(["xcrun","--sdk","macosx","--show-sdk-path"],text=True).strip()
 for cls in ["NSThread","NSDate","NSString","NSOperationQueue","NSProcessInfo","_NSRange"]:
  try:read(["xcrun","clang","-x","objective-c","-fobjc-arc","-fblocks","-isysroot",sdk,"-fsyntax-only","-Xclang","-ast-dump=json","-Xclang","-ast-dump-filter="+cls,str(path)])
  except Exception as e:print("AST filter failure",cls,e,file=sys.stderr)
 # direct fallback using libclang Python projection (same SDK, not handwritten signature)
 if len(methods)<len(wanted):
  try:
   from clang import cindex
   toolchain=pathlib.Path(subprocess.check_output(["xcrun","--find","clang"],text=True).strip()).parent.parent
   lib=toolchain/"lib/libclang.dylib"
   if lib.exists():cindex.Config.set_library_file(str(lib));cindex.Config.set_compatibility_check(False)
   tu=cindex.Index.create().parse(str(path),args=["-x","objective-c","-fobjc-arc","-fblocks","-isysroot",sdk])
   for c in tu.cursor.walk_preorder():
    if c.kind not in (cindex.CursorKind.OBJC_INSTANCE_METHOD_DECL,cindex.CursorKind.OBJC_CLASS_METHOD_DECL):continue
    p=c.semantic_parent or c.lexical_parent;owner=p.spelling
    if p.kind==cindex.CursorKind.OBJC_CATEGORY_DECL:
     joins=[v for v in p.get_children() if v.kind==cindex.CursorKind.OBJC_CLASS_REF]
     if joins:owner=joins[0].spelling
    instance=c.kind==cindex.CursorKind.OBJC_INSTANCE_METHOD_DECL
    id=owner+"."+("-" if instance else "+")+c.spelling
    if id in wanted and id not in methods:
     ps=[{"name":a.spelling,"type":a.type.spelling,"canonical":a.type.get_canonical().spelling,"attributes":[]} for a in c.get_arguments()]
     methods[id]={"name":c.spelling,"owner":owner,"kind":"objc-instance" if instance else "objc-class","ret":c.result_type.spelling,"ret_canonical":c.result_type.get_canonical().spelling,"args":ps,"attributes":[]}
  except Exception as e:print("libclang fallback",repr(e),file=sys.stderr)
out={"source":"clang-sdk-"+platform,"methods":methods,"types":types}
pathlib.Path(sys.argv[2]).write_text(json.dumps(out,indent=2))
print("CLANG_MATCHED",platform,len(methods),"/",len(wanted),"MISSING",sorted(wanted-set(methods)))
for k in selection[platform]:
 if k in methods: print("META",k,json.dumps(methods[k],ensure_ascii=False))
