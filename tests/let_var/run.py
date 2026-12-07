"""Local binding mutability; no changes to referent mutability."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
QI=Path(os.environ["QI_TEST_COMPILER"])
HOST="linux" if sys.platform.startswith("linux") else "windows"

def run(*args):
    return subprocess.run([str(QI),*map(str,args)],cwd=ROOT,capture_output=True,timeout=30)

def check(path,source,code=0,mode="check",*flags):
    path.write_text(source,encoding="utf8")
    p=run(mode,*flags,"--error-format=json",path)
    assert p.returncode==code,(source,p.stdout,p.stderr)
    return json.loads(p.stdout)

def main():
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        tmp=Path(tmp)
        src=tmp/"binding.qi"
        source="""type Point { x: i64 }
fun change(p: Point): void { p.x += 1 }
fun generic[T](x: T, y: T): T {
    var z = x
    z = y
    ret z
}
fun main(): void {
    let p = Point { x: 1 }
    let q = p
    q.x += 99
    change(p)
    assert(p.x == 101)
    let xs = [1, 2]
    xs[0] += 1
    push(xs, 3)
    let m: map[i64, i64] = {}
    m[1] = 9
    assert(xs[0] == 2 && xs.len == 3 && (m[1] ?? 0) == 9)
    var n = 0
    for i in 0..3 { n += i }
    assert(n == 3)
    if true {
        let n = 7
        assert(n == 7)
        var p = Point { x: 4 }
        p = Point { x: 5 }
        assert(p.x == 5)
    }
    assert(n == 3 && p.x == 101)
    let f = fun(): i64 { ret n }
    n = 10
    assert(f() == 3)
    assert(generic[i64](1, 2) == 2)
    var z
    z += 1
    assert(z == 1)
    println("QI_BINDINGS_OK")
}
"""
        assert check(src,source)==[]
        fmt=run("fmt","--stdout",src)
        assert fmt.returncode==0 and b"var n = 0" in fmt.stdout and b"let p = Point" in fmt.stdout
        src.write_bytes(fmt.stdout)
        for target in ("windows","linux"):
            exe=tmp/("test.exe" if target=="windows" else "test-linux")
            p=run("build","--target",target,"-o",exe,src)
            assert p.returncode==0,(p.stdout,p.stderr)
            if target==HOST:
                p=subprocess.run([str(exe)],capture_output=True,timeout=5)
                assert p.returncode==0 and p.stdout.strip()==b"QI_BINDINGS_OK",(p.stdout,p.stderr)
        for op in ("=","+=","-=","*=","/=","%=","&=","|=","^=","<<=",">>="):
            d=check(src,"fun main(): void {\n    let n = 1\n    n "+op+" 2\n}\n",1)
            e=[x for x in d if x["code"]=="E0318"]
            assert len(e)==1 and e[0]["line"]==3 and ":2:" in e[0]["def"],d
        # Shadowed names are independent; writes in a nested scope count
        # only for the resolved binding, not another same-named variable.
        shadow="fun main(): void {\n    var n = 1\n    if true { var n = 2\n        n += 1\n    }\n}\n"
        assert check(src,shadow)==[]
        d=check(src,shadow,0,"lint")
        assert len(d)==1 and d[0]["code"]=="W0318" and d[0]["line"]==2,d
        d=check(src,"fun main(): void {\n    var n = 1\n    if true { let n = 2\n        n += 1\n    }\n}\n",1)
        assert any(x["code"]=="E0318" and ":3:" in x["def"] for x in d),d
        assert check(src,"fun main(): void {\n    var n = 0\n    if true { n = 1 }\n}\n")==[]
        field="type P { x: i64 }\nfun main(): void {\n    var p = P { x: 1 }\n    p.x += 1\n}\n"
        assert check(src,field)==[]
        assert run("check",src).stdout.strip()==b"OK"
        for flags in ((),("--exact-only",)):
            d=check(src,field,0,"lint",*flags)
            assert len(d)==1 and d[0]["severity"]=="warning" and d[0]["code"]=="W0318",d
        p=run("build","-o",tmp/("unused.exe" if HOST=="windows" else "unused"),src)
        assert p.returncode==0 and b"W0318" not in p.stdout+p.stderr,(p.stdout,p.stderr)
        assert check(src,"fun main(): void {\n    var n = 0\n    n += 1\n}\n",0,"lint")==[]
        d=check(src,"fun main(): void {\n    let n = 1\n    n = 2\n}\n",1,"lint")
        assert any(x["code"]=="E0318" and x["severity"]=="error" for x in d),d
        d=check(src,"fun main(): void {\n    var n = 1\n    let f = fun(): void { n += 1 }\n}\n",1)
        assert any(x["code"]=="E0317" for x in d),d
    print("PASS let/var: all 11 rebinding operators, aliases, fields/list/map, shadowing, generics, closure captures, lint-only warnings, fmt, PE/ELF")

if __name__=="__main__":
    main()
