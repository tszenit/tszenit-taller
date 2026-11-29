"""Exámenes simulados TS Zenit Universidad (formato examen de desarrollo: 4 preguntas × 15 puntos).
Uso desde un script de contenido:  from cal_examen import *;  build(spec, "out")
spec = {codigo, titulo, nivel, curso, minutos, preguntas: [{sec, tema, intro, partes: [{l, pts, enun, resp, pasos: [(t, d)], pauta: [(pts, criterio)]}], idea, errores}]}"""
import sys, json, hashlib, pathlib, re
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import gen_paes as G
import pre_guia as P   # normalización de LaTeX y verificación de QR con dos lectores
from gen_paes import render_math as M, esc

CSS = r"""
.contab { width: 100%; border-collapse: collapse; font: 9pt/1.35 'DejaVu Sans', sans-serif; margin: 2mm 0 4mm; }
.contab th { background: #1B1F5E; color: #fff; text-align: left; padding: 1.6mm 2.4mm; font: 600 8.2pt Poppins, 'DejaVu Sans', sans-serif; }
.contab td { border-bottom: .5pt solid #bbb; padding: 1.6mm 2.4mm; vertical-align: top; }
.contab td.c { text-align: center; font-weight: 700; white-space: nowrap; }
.escala { display: grid; grid-template-columns: repeat(11, 1fr); border: .8pt solid #1B1F5E; font: 8.4pt 'DejaVu Sans', sans-serif; text-align: center; }
.escala div { padding: 1.2mm 0; border-right: .4pt solid #ccd; } .escala div:last-child { border-right: none; }
.escala b { display: block; color: #1B1F5E; font: 700 9pt Poppins, 'DejaVu Sans', sans-serif; }
.pq { break-before: page; display: grid; grid-template-columns: 1fr 22mm; column-gap: 4mm; }
.pq .qh { grid-column: 1 / -1; display: flex; justify-content: space-between; align-items: baseline; border-bottom: 1.6pt solid #1B1F5E; padding-bottom: 1.6mm; margin-bottom: 3mm; }
/**/.pq .qh h2 { white-space: nowrap; font: 700 15pt Poppins, 'DejaVu Sans', sans-serif; color: #1B1F5E; margin: 0; }
.pq .qh span { text-align: right; margin-left: 4mm; font: 600 8.4pt Poppins, 'DejaVu Sans', sans-serif; color: #E08E0B; text-transform: uppercase; letter-spacing: .06em; }
.pq .body p { margin: 0 0 2mm; }
ol.partes { list-style: none; margin: 2mm 0 0; padding: 0; display: grid; gap: 4mm; }
ol.partes li { display: grid; grid-template-columns: 9mm 1fr; }
ol.partes li > b { font: 700 10.5pt Poppins, 'DejaVu Sans', sans-serif; color: #1B1F5E; }
.pts { font: 600 8.6pt Poppins, 'DejaVu Sans', sans-serif; color: #E08E0B; margin-right: 1.5mm; }
.sub { margin: 1.2mm 0 0 0; padding-left: 0; list-style: none; display: grid; gap: 1.4mm; }
.pw { display: inline-flex; align-items: center; gap: 1.2mm; vertical-align: middle; margin: 1mm 0; }
.pw .br { font: 300 30pt/1 'DejaVu Serif', serif; color: #111; }
.pw .rows { display: grid; gap: 1mm; }
.pwd { text-align: center; margin: 2mm 0; }
.audit { border: .8pt solid #6C74C9; background: #F4F5FB; padding: 3mm 4mm; margin: 2mm 0 3mm; font-size: 10pt; break-inside: avoid; }
.audit b.t { display: block; font: 600 8.4pt Poppins, 'DejaVu Sans', sans-serif; color: #1B1F5E; text-transform: uppercase; letter-spacing: .08em; margin-bottom: 1mm; }
.parte { break-inside: avoid-page; margin: 0 0 4mm; }
.parte h3.ph { font: 700 11pt Poppins, 'DejaVu Sans', sans-serif; color: #1B1F5E; margin: 5mm 0 1.5mm; letter-spacing: 0; text-transform: none; }
.resp { border: .8pt solid #1F7A4D; background: #E7F4EC; padding: 2mm 3mm; margin: 1.5mm 0 2.5mm; }
.resp b { color: #1F7A4D; font: 700 9pt Poppins, 'DejaVu Sans', sans-serif; margin-right: 2mm; }
ul.pauta { list-style: none; margin: 2mm 0 0; padding: 2mm 3mm; border: .6pt dashed #999; display: grid; gap: 1mm; font-size: 9.4pt; }
ul.pauta li { display: grid; grid-template-columns: 16mm 1fr; }
ul.pauta li b { color: #E08E0B; font: 700 9pt Poppins, 'DejaVu Sans', sans-serif; }
.err { margin-top: 3mm; border: .8pt solid #A3352B; background: #FBECEA; padding: 3mm 4mm; break-inside: avoid; }
.err strong { color: #A3352B; font: 700 9.4pt Poppins, 'DejaVu Sans', sans-serif; }
"""

def pw(lhs, filas):
    """Función por tramos: pw(r"f(x)", [(r"\\frac{\\sin 3x}{x}", r"x<0"), ...])"""
    rows = "".join(f"<div>\\({e}\\)&nbsp;&nbsp; si \\({c}\\)</div>" for e, c in filas)
    return f'<div class="pwd"><span class="pw"><span>\\({lhs} = \\)</span><span class="br">{{</span><span class="rows">{rows}</span></span></div>'

def nota(p):
    return 1 + p / 10   # 1,0 base, 50 % de exigencia: 30 puntos = 4,0 (lineal en todo el rango con 60 puntos)

def br(s):
    """Cada subparte (i), (ii), (iii) en su propia línea."""
    return re.sub(r"(?:\s|&nbsp;)*(\((?:i|ii|iii)\)\s)", r"<br>\1", s).lstrip().removeprefix("<br>")

def fmt(x):
    return f"{x:.1f}".replace(".", ",")

def enunciado(q):
    partes = "".join(f'<li><b>({p["l"]})</b><div><span class="pts">({fmt(p["pts"]).replace(",0", "")} pts)</span>{M(br(p["enun"]))}</div></li>' for p in q["partes"])
    return f'{M(q.get("intro", ""))}<ol class="partes">{partes}</ol>'

def exam_html(spec, targets):
    pr = spec["preguntas"]
    tot = sum(p["pts"] for q in pr for p in q["partes"])
    out = [G.header(spec, f'{len(pr)} preguntas · {tot} puntos · {spec["minutos"]} minutos · Código {esc(spec["codigo"])}')]
    out.append('<section class="instr"><b class="t">Instrucciones generales</b><ol>' + "".join(f"<li>{x}</li>" for x in [
        "Sin calculadora, celular ni ningún dispositivo electrónico, como en el examen real.",
        f"Puntaje y escala: {len(pr)} preguntas de 15 puntos ({tot} puntos en total). Nota de 1,0 a 7,0 con 50 % de exigencia: 30 puntos equivalen a un 4,0.",
        "Desarrollo: justifica detalladamente cada paso algebraico e indica los teoremas o propiedades que usas. Al aplicar un teorema, verifica explícitamente sus hipótesis.",
        f"Tiempo sugerido: {spec['minutos']} minutos. Responde en hojas aparte; cada pregunta empieza en una página nueva de este cuadernillo.",
        "Cada pregunta tiene un código QR con su solución completa y la pauta de puntaje: úsalo solo después de terminar.",
    ]) + '</ol></section>')
    filas = "".join(f'<tr><td class="c">{k}</td><td><b>{esc(q["sec"])}</b> · {esc(q["tema"])}</td><td>{"; ".join(re.sub("<[^>]+>", "", s) for s in q["contenidos"])}</td><td class="c">15</td></tr>' for k, q in enumerate(pr, 1))
    out.append(f'<h2 class="sec" style="margin-top:5mm">Qué evalúa este examen · {esc(spec["nivel"])}</h2><table class="contab"><thead><tr><th>N°</th><th>Sección del curso</th><th>Contenidos</th><th>Pts</th></tr></thead><tbody>{filas}</tbody></table>')
    out.append('<h2 class="sec">Escala de notas</h2><div class="escala">' + "".join(f"<div><b>{fmt(nota(p))}</b>{p} pts</div>" for p in range(0, 61, 6)) + "</div>")
    for k, q in enumerate(pr, 1):
        out.append(f'<article class="pq"><div class="qh"><h2>Pregunta {k} <span style="color:#1B1F5E;font-size:11pt">(15 puntos)</span></h2><span>Contenidos {esc(q["sec"])} · {esc(q["tema"])}</span></div>'
                   f'<div class="body">{enunciado(q)}</div><div class="qr">{G.qr_svg(targets[k])}<span>Solución</span></div></article>')
    out.append('<div class="fin">FIN DEL EXAMEN</div>')
    filas = "".join(f'<tr><td class="c">{k}</td><td class="c">({p["l"]})</td><td class="c">{fmt(p["pts"]).replace(",0", "")}</td><td>{M(br(p["resp"]))}</td></tr>' for k, q in enumerate(pr, 1) for p in q["partes"])
    out.append(f'<section class="pagebreak">{G.mini(spec)}<h2 class="sec">Pauta de corrección · respuestas finales</h2>'
               f'<p style="font-size:9.4pt">El puntaje de cada parte se asigna según los criterios detallados en el solucionario (QR de cada pregunta). Un resultado correcto sin justificación no obtiene el puntaje completo.</p>'
               f'<table class="contab"><thead><tr><th>Preg.</th><th>Parte</th><th>Pts</th><th>Respuesta final</th></tr></thead><tbody>{filas}</tbody></table></section>')
    return G.doc_html(G.ENSAYO_CSS + G.SOL_CSS + CSS, "".join(out))

def sol_html(spec):
    out = []
    for k, q in enumerate(spec["preguntas"], 1):
        partes = ""
        for p in q["partes"]:
            pasos = "".join(f'<li><div><strong>{M(t)}</strong><div>{M(d)}</div></div></li>' for t, d in p["pasos"])
            pauta = "".join(f'<li><b>{fmt(a).replace(",0", "")} pt{"s" if a != 1 else ""}</b><span>{M(c)}</span></li>' for a, c in p["pauta"])
            assert abs(sum(a for a, _ in p["pauta"]) - p["pts"]) < 1e-9, (spec["codigo"], k, p["l"])
            partes += (f'<div class="parte"><h3 class="ph">({p["l"]}) · {fmt(p["pts"]).replace(",0", "")} puntos</h3><div>{M(br(p["enun"]))}</div>'
                       f'<div class="resp"><b>Respuesta</b>{M(br(p["resp"]))}</div><ol class="pasos">{pasos}</ol><ul class="pauta">{pauta}</ul></div>')
        out.append(f'<section class="sol" id="p{k}">{G.mini(spec, " · Solucionario")}<div class="solh"><h2>Solución de la pregunta {k}</h2><span>Contenidos {esc(q["sec"])} · {esc(q["tema"])}</span></div>'
                   f'{M(q.get("intro", ""))}{partes}'
                   f'<div class="idea"><strong>Idea clave.</strong> {M(q["idea"])}</div><div class="err"><strong>Errores frecuentes.</strong> {M(q["errores"])}</div></section>')
    return G.doc_html(G.SOL_CSS + CSS, "".join(out))

def build(spec, outdir):
    spec = P.normalizar(spec)
    malos = P.chequear_tex(spec)
    if malos: raise SystemExit("LaTeX no soportado:\n" + "\n".join(sorted(set(malos))))
    for q in spec["preguntas"]:
        assert abs(sum(p["pts"] for p in q["partes"]) - 15) < 1e-9, (spec["codigo"], q["sec"])
    spec.update({"prueba": spec.get("curso", "TS Zenit Universidad · Cálculo 1"), "tipo": "examen"})
    cod = spec["codigo"]; out = pathlib.Path(outdir) / cod; out.mkdir(parents=True, exist_ok=True)
    (pathlib.Path(outdir) / f"{cod}.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
    sol = out / f"Soluciones-{cod}.pdf"
    G.render_pdf(sol_html(spec), sol, spec, G.MARCA + " — solucionario", f"Soluciones {cod} · TS Zenit")
    n = len(spec["preguntas"]); pages = G.solution_pages(sol, n)
    from pypdf import PdfReader, PdfWriter
    web = out / "web" / cod; web.mkdir(parents=True, exist_ok=True)
    rd = PdfReader(str(sol)); total = len(rd.pages); targets = {}
    for k in range(1, n + 1):
        w = PdfWriter()
        for pg in range(pages[k] - 1, (pages[k + 1] - 1) if k < n else total):
            w.add_page(rd.pages[pg])
        w.add_metadata({"/Title": f"Solución pregunta {k} · {cod} · TS Zenit", "/Author": "TS Zenit", "/Creator": "TS Zenit", "/Producer": "TS Zenit",
                        "/TSZPregunta": json.dumps({"codigo": cod, "n": k, **spec["preguntas"][k - 1]}, ensure_ascii=False)})
        nombre = f"p{k:02d}-{hashlib.sha256(f'{cod}-{k}-{G.SAL}'.encode()).hexdigest()[:8]}.pdf"
        with open(web / nombre, "wb") as f: w.write(f)
        targets[k] = f"https://tszenit.cl/soluciones/{cod}/{nombre}"
    ex = out / f"{cod}.pdf"
    G.render_pdf(exam_html(spec, targets), ex, spec, G.MARCA + " — material de práctica, no oficial", f"{spec['titulo']} · TS Zenit")
    print(cod, "examen", G.snapshots(ex, out, "ex"), "págs ·", "soluciones", G.snapshots(sol, out, "sol"), "págs ·", G.verify_qr(targets))
    return targets
