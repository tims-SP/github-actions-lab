"""Repair SDK/Kotlin discovery in the Lab environment; no changes to pinned Rune."""
import os,pathlib,shutil,subprocess,sys,zipfile
import android_smoke as smoke

def run_build():
    exe=pathlib.Path(shutil.which("kotlinc") or "/nonexistent")
    candidates=[exe.resolve().parent.parent,exe.parent.parent,pathlib.Path(os.environ.get("KOTLIN_HOME","/nonexistent")),pathlib.Path.home()/".sdkman/candidates/kotlin/current"]
    roots=[p for p in candidates if (p/"bin/kotlinc").is_file() and any((p/q).is_file() for q in ("lib/kotlin-stdlib.jar","libexec/lib/kotlin-stdlib.jar"))]
    if not roots:
        raise RuntimeError(f"Kotlin compiler distribution not found: {candidates}")
    home=roots[0].resolve()
    jar=next(home/q for q in ("lib/kotlin-stdlib.jar","libexec/lib/kotlin-stdlib.jar") if (home/q).is_file())
    with zipfile.ZipFile(jar) as z:assert "kotlin/jvm/internal/Intrinsics.class" in z.namelist()
    os.environ["PATH"]=str(home/"bin")+os.pathsep+os.environ["PATH"]
    os.environ["KOTLIN_HOME"]=str(home)
    smoke.write("kotlin-toolchain.txt",(f"original={exe}\nresolved={exe.resolve()}\nselected={home}\nstdlib={jar}\n").encode()+smoke.run("kotlinc","-version"))
    smoke.main()
    sdk=pathlib.Path(os.environ.get("ANDROID_SDK_ROOT") or os.environ["ANDROID_HOME"])
    tools=sorted((sdk/"build-tools").glob("*/dexdump"),key=lambda p:tuple(map(int,__import__("re").findall(r"\d+",p.parent.name))))
    assert tools,"missing Android dexdump"
    definitions=[]
    with zipfile.ZipFile(smoke.APK) as z:
        for name in z.namelist():
            if __import__("re").fullmatch(r"classes\d*\.dex",name):
                dex=smoke.OUT/name
                dex.write_bytes(z.read(name))
                data=smoke.run(str(tools[-1]),str(dex),timeout=120).decode(errors="replace")
                definitions += [line.strip() for line in data.splitlines() if "Class descriptor" in line]
                dex.unlink()
    smoke.write("dex-class-definitions.txt",("\n".join(definitions)+"\n").encode())
    assert any("'Lkotlin/jvm/internal/Intrinsics;'" in line for line in definitions),"APK still lacks Kotlin Intrinsics definition"
    assert any("'Ldev/rune/RuneActivity;'" in line for line in definitions),"APK lacks RuneActivity"
    smoke.write("dex-gate.txt",b"PASS: Kotlin Intrinsics and RuneActivity are actually defined in packaged DEX\n")

if __name__=="__main__":
    if sys.argv[1]=="build":
        run_build()
    else:
        smoke.main()
