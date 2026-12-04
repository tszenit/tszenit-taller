"""Publica las guías nuevas de Estado sólido (I1) de Química para Ingeniería y reordena el bloque de estado sólido según las clases."""
import json, os, re, base64, shutil, pathlib
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
G = pathlib.Path("/home/claude/zenit/guias"); REPO = pathlib.Path("/home/claude/tszenit.github.io"); CODE = pathlib.Path("/home/claude/zenit/web/apps_script/Code.gs")
TEMAS = {  # orden de las clases: enlace en sólidos → celdas → redes y planos → Miller y difracción → iónicos
  "ENL": ("Estado sólido · Enlace en sólidos, bandas y alotropía", "Guía básica y avanzada ★: enlace iónico, covalente y metálico, modelo de bandas, curva de Lennard-Jones, sólidos amorfos y cristalinos, alotropía (Fe, Sn, C) y celda del diamante."),
  "CEL": None,
  "RED": ("Estado sólido · Sistemas cristalinos, redes de Bravais y planos", "Guía básica y avanzada ★: los 7 sistemas cristalinos y sus parámetros, las 14 redes de Bravais, estructura a partir de a/r, índices de Miller desde figuras y densidad planar."),
  "MIL": None,
  "ION": ("Estado sólido · Sólidos iónicos, sitios intersticiales y razón de radios", "Guía básica y avanzada ★: huecos tetraédricos, octaédricos y cúbicos; NaCl, CsCl, CaF₂ y ZnS; regla de la razón de radios; densidades y distancias iónicas."),
}
ORDEN = [f"TSZ-QIM-SOL-{t}-{n}" for t in TEMAS for n in ("N1", "A1")]
NEW = [c for c in ORDEN if TEMAS[c.split("-")[3]]]
info = {}
for c in NEW:
    spec = json.load(open(G / "out" / f"{c}.json"))
    mc = [q for q in spec["preguntas"] if not q.get("desarrollo")]
    info[c] = {"t": spec["titulo"], "claves": "".join(q["clave"] for q in mc), "q": [[5, re.sub(r"<[^>]+>", "", q["contenido"]), 0] for q in mc]}
    pdf = G / "out" / c / f"{c}.pdf"
    dst = REPO / "soluciones" / c
    if dst.exists(): shutil.rmtree(dst)
    shutil.copytree(G / "out" / c / "web" / c, dst)
    assert len(list(dst.glob("*.pdf"))) == len(spec["preguntas"])
    key = AESGCM.generate_key(256); iv = os.urandom(12)
    (REPO / "tienda/g" / f"{c}.bin").write_bytes(iv + AESGCM(key).encrypt(iv, pdf.read_bytes(), None))
    info[c]["k"] = base64.b64encode(key).decode()
    for f in (pdf, G / "out" / c / f"Soluciones-{c}.pdf"): shutil.copy(f, G / "entrega" / f.name)

def reordenar(lista):
    """Saca los códigos de estado sólido y los vuelve a poner, en ORDEN, donde estaba el primero."""
    sol = [c for c in lista if c.startswith("TSZ-QIM-SOL-")]
    i = lista.index(sol[0]) if sol else len(lista)
    resto = [c for c in lista if not c.startswith("TSZ-QIM-SOL-")]
    return resto[:i] + ORDEN + resto[i:]

# Code.gs
s = CODE.read_text()
def upsert(block, entries):
    global s
    i = s.index(f"const {block} = {{"); j = s.index("\n};", i); body = s[i:j]
    for k in entries: body = re.sub(rf'\n"{k}": .*,', "", body)
    anchor = re.search(r'^"TSZ-QIM-SOL-MIL-A1": .*,$', body, re.M); assert anchor, block
    body = body[:anchor.end()] + "".join(f'\n"{k}": {json.dumps(v, ensure_ascii=False)},' for k, v in entries.items()) + body[anchor.end():]
    s = s[:i] + body + s[j:]
upsert("CLAVES", {c: info[c]["claves"] for c in NEW}); upsert("TITULOS", {c: info[c]["t"] for c in NEW}); upsert("LLAVES", {c: info[c]["k"] for c in NEW})
m = re.search(r'const PQIM_G = \{"I1": (\[[^\]]*\])', s); I1 = reordenar(json.loads(m.group(1)))
s = s[:m.start(1)] + json.dumps(I1) + s[m.end(1):]
CODE.write_text(s)
# tienda
p = REPO / "index.html"; h = p.read_text()
m = re.search(r'("TSZ-PQIM-I1": \{[^{}]*?"guias": )(\[[^\]]*\])', h); assert m
g = reordenar(json.loads(m.group(2)))
h = h[:m.start(2)] + json.dumps(g) + h[m.end(2):]
a = '"Química del estado sólido: celdas unitarias, densidad y materiales"'
assert a in h; h = h.replace(a, '"Química del estado sólido: enlace y bandas, sistemas cristalinos y redes de Bravais, celdas, Miller y rayos X, sólidos iónicos"')
a = "22 guías en PDF (básica y avanzada ★ de cada tema, con enlace químico) e I1 simulada"
assert a in h; h = h.replace(a, "28 guías en PDF (básica y avanzada ★ de cada tema, con enlace químico y 5 temas de estado sólido) e I1 simulada")
p.write_text(h)
# aula
p = REPO / "universidad/quimica/index.html"; L = p.read_text().split("\n")
for n, ln in enumerate(L):
    if ln.startswith("const A = "):
        A = json.loads(ln[len("const A = "):].rstrip(";")); mat = next(x for x in A["mats"] if x["id"] == "I1")
        viejos = {e["guias"][0].split("-")[3]: e for e in mat["ejes"] if e["guias"] and e["guias"][0].startswith("TSZ-QIM-SOL-")}
        i0 = next(i for i, e in enumerate(mat["ejes"]) if e["guias"] and e["guias"][0].startswith("TSZ-QIM-SOL-"))
        resto = [e for e in mat["ejes"] if not (e["guias"] and e["guias"][0].startswith("TSZ-QIM-SOL-"))]
        sol = []
        for t, v in TEMAS.items():
            if v: sol.append({"id": "UNI-QIM", "nombre": v[0], "desc": v[1], "guias": [f"TSZ-QIM-SOL-{t}-N1", f"TSZ-QIM-SOL-{t}-A1"]})
            else: sol.append(viejos[t])
        mat["ejes"] = resto[:i0] + sol + resto[i0:]
        L[n] = "const A = " + json.dumps(A, ensure_ascii=False) + ";"
    if ln.startswith("const GUIAS = "):
        GU = json.loads(ln[len("const GUIAS = "):].rstrip(";"))
        for c in NEW: GU[c] = {"t": info[c]["t"], "n": len(info[c]["q"]), "q": info[c]["q"]}
        L[n] = "const GUIAS = " + json.dumps(GU, ensure_ascii=False) + ";"
p.write_text("\n".join(L))
for c in NEW:
    b = (REPO / "tienda/g" / f"{c}.bin").read_bytes()
    assert AESGCM(base64.b64decode(info[c]["k"])).decrypt(b[:12], b[12:], None) == (G / "out" / c / f"{c}.pdf").read_bytes()
print("OK", NEW, [info[c]["claves"] for c in NEW]); print("I1:", I1)
