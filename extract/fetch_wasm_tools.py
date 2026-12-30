import sys,platform,pathlib,tarfile,zipfile,urllib.request,os
version="1.264.0";system={"Darwin":"macos","Windows":"windows","Linux":"linux"}[platform.system()]
arch={"arm64":"aarch64","aarch64":"aarch64","AMD64":"x86_64","x86_64":"x86_64"}[platform.machine()]
base=f"wasm-tools-{version}-{arch}-{system}"
dest=pathlib.Path("tool");dest.mkdir(exist_ok=True)
exts=[".zip",".tar.gz"] if system=="windows" else [".tar.gz",".zip"]
for ext in exts:
 try:
  url=f"https://github.com/bytecodealliance/wasm-tools/releases/download/v{version}/{base}{ext}"
  file=dest/(base+ext);urllib.request.urlretrieve(url,file)
  if ext==".zip":
   with zipfile.ZipFile(file) as f:
    entry=next(x for x in f.namelist() if pathlib.PurePosixPath(x).name=="wasm-tools.exe");(dest/"wasm-tools.exe").write_bytes(f.read(entry))
  else:
   with tarfile.open(file) as f:
    name="wasm-tools.exe" if system=="windows" else "wasm-tools"
    entry=next(x for x in f.getmembers() if pathlib.PurePosixPath(x.name).name==name)
    (dest/name).write_bytes(f.extractfile(entry).read());(dest/name).chmod(0o755)
  print("Downloaded",url);break
 except Exception as e:print(url,e)
else:raise RuntimeError("no wasm-tools release asset")
