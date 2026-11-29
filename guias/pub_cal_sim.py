"""Publica exámenes simulados de desarrollo de Cálculo 1 (formato cal_examen.py) en la sección EX del plan.
Uso: python3 pub_cal_sim.py OUTDIR CODIGO [CODIGO ...]
Hace: soluciones al sitio, PDF cifrado en tienda/g, CLAVES/TITULOS/LLAVES y PCAL_G en Code.gs,
plan de la tienda (TSZ-PCAL-EX), aula de Cálculo (eje 'Exámenes simulados' + GUIAS con nv 'simulado')."""
import json, os, re, sys, base64, shutil, pathlib
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
OUT = pathlib.Path(sys.argv[1]); CODES = sys.argv[2:]
REPO = pathlib.Path("/home/claude/tszenit.github.io"); CODE = pathlib.Path("/home/claude/zenit/web/apps_script/Code.gs")
SEC, PLAN = "EX", "TSZ-PCAL-EX"
EJE = {"id": "UNI-CAL", "nombre": "Exámenes simulados", "desc": "Tres exámenes de desarrollo con el formato del examen final (4 preguntas × 15 puntos): P1 de la I1, P2 de la I2, P3 de la I3 y P4 de los contenidos del examen. Dificultad ascendente, con pauta de puntaje y QR por pregunta.", "guias": []}

s = CODE.read_text()
def upsert(block, c, val):
    global s
    i = s.index(f"const {block} = {{"); j = s.index("\n};", i); body = s[i:j]
    body = re.sub(rf'\n\s*"{re.escape(c)}": .*?,?(?=\n)', "", body)
    sep = "" if body.rstrip().endswith(("{", ",")) else ","
    body = body.rstrip() + sep + f'\n"{c}": {json.dumps(val, ensure_ascii=False)},'
    s = s[:i] + body + s[j:]

info = {}
for c in CODES:
    spec = json.load(open(OUT / f"{c}.json"))
    pdf = OUT / c / f"{c}.pdf"
    dst = REPO / "soluciones" / c
    if dst.exists(): shutil.rmtree(dst)
    shutil.copytree(OUT / c / "web" / c, dst)
    assert len(list(dst.glob("*.pdf"))) == len(spec["preguntas"])
    key = AESGCM.generate_key(256); iv = os.urandom(12)
    binp = REPO / "tienda/g" / f"{c}.bin"; binp.write_bytes(iv + AESGCM(key).encrypt(iv, pdf.read_bytes(), None))
    b = binp.read_bytes(); assert AESGCM(key).decrypt(b[:12], b[12:], None) == pdf.read_bytes()
    upsert("TITULOS", c, spec["titulo"]); upsert("LLAVES", c, base64.b64encode(key).decode())
    info[c] = {"t": spec["titulo"] + " · " + spec["nivel"], "n": 0, "d": len(spec["preguntas"]), "q": [], "nv": "simulado",
               "pts": sum(p["pts"] for q in spec["preguntas"] for p in q["partes"]), "min": spec["minutos"]}
m = re.search(r'const PCAL_G = (\{.*?\});', s, re.S); PG = json.loads(m.group(1))
for c in CODES:
    if c not in PG[SEC]: PG[SEC].append(c)
s = s[:m.start(1)] + json.dumps(PG) + s[m.end(1):]
CODE.write_text(s)

p = REPO / "index.html"; h = p.read_text()
m = re.search(r'("' + PLAN + r'": \{[^{}]*?"guias": )(\[[^\]]*\])', h); g = json.loads(m.group(2))
for c in CODES:
    if c not in g: g.append(c)
h = h[:m.start(2)] + json.dumps(g) + h[m.end(2):]; p.write_text(h)

p = REPO / "universidad/calculo/index.html"; L = p.read_text().split("\n")
for n, ln in enumerate(L):
    if ln.startswith("const A = "):
        A = json.loads(ln[len("const A = "):].rstrip(";")); mat = next(x for x in A["mats"] if x["id"] == SEC)
        mat["ejes"] = [e for e in mat["ejes"] if e["nombre"] != EJE["nombre"]] + [dict(EJE, guias=list(CODES))]
        L[n] = "const A = " + json.dumps(A, ensure_ascii=False) + ";"
    if ln.startswith("const GUIAS = "):
        GU = json.loads(ln[len("const GUIAS = "):].rstrip(";")); GU.update(info)
        L[n] = "const GUIAS = " + json.dumps(GU, ensure_ascii=False) + ";"
p.write_text("\n".join(L))
print("OK", ", ".join(CODES), "· PCAL_G[EX] =", PG[SEC])
