import csv
import math
import sys
from pathlib import Path

import uharfbuzz as hb

RAIZ = Path(__file__).resolve().parent.parent
FONTES, PISTA_CSV, GANHOS_CSV = (Path(a) for a in sys.argv[1:4])
SAIDA = RAIZ / "assets"
L = 880

TEMAS = {
    "claro": dict(papel="#e7e4de", tinta="#161616", peca="#161616", apoio="#5b5a55", linha="#161616", forca=".14", apagado="#c8c5be", sinal="#f5103f", sinal_texto="#c70c33"),
    "escuro": dict(papel="#151513", tinta="#e7e4de", peca="#d2cfc7", apoio="#a5a299", linha="#e7e4de", forca=".16", apagado="#403e39", sinal="#f5103f", sinal_texto="#ff5c78"),
}

ARQUIVOS = {"sans": "Geist.ttf", "mono": "GeistMono.ttf", "serifa": "InstrumentSerif-Italic.ttf"}
FACES = {n: hb.Face(hb.Blob.from_file_path(str(FONTES / a))) for n, a in ARQUIVOS.items()}


def n1(v):
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


def texto(s, x, y, tam, cor, fonte="sans", peso=400, espaco=0.0, ancora="inicio"):
    f = hb.Font(FACES[fonte])
    if fonte != "serifa":
        f.set_variations({"wght": peso})
    b = hb.Buffer()
    b.add_str(s)
    b.guess_segment_properties()
    hb.shape(f, b, {"kern": True, "liga": False})
    e = tam / FACES[fonte].upem
    largura = sum(p.x_advance for p in b.glyph_positions) * e + espaco * tam * (len(b.glyph_infos) - 1)
    cx = x - (largura if ancora == "fim" else 0)
    d = []
    for g, p in zip(b.glyph_infos, b.glyph_positions):
        X = lambda v: n1(cx + (v + p.x_offset) * e)
        Y = lambda v: n1(y - (v + p.y_offset) * e)
        fs = hb.DrawFuncs()
        fs.set_move_to_func(lambda a, c, _: d.append(f"M{X(a)} {Y(c)}"))
        fs.set_line_to_func(lambda a, c, _: d.append(f"L{X(a)} {Y(c)}"))
        fs.set_quadratic_to_func(lambda a, c, u, w, _: d.append(f"Q{X(a)} {Y(c)} {X(u)} {Y(w)}"))
        fs.set_cubic_to_func(lambda a, c, u, w, m, o, _: d.append(f"C{X(a)} {Y(c)} {X(u)} {Y(w)} {X(m)} {Y(o)}"))
        fs.set_close_path_func(lambda _: d.append("Z"))
        f.draw_glyph(g.codepoint, fs, None)
        cx += p.x_advance * e + espaco * tam
    return f'<path fill="{cor}" d="{"".join(d)}"/>', largura


def mono(s, x, y, cor, tam=12, peso=400, ancora="inicio"):
    return texto(s.upper(), x, y, tam, cor, "mono", peso, 0.04, ancora)[0]


def poli(ps, fecha=False):
    return "M" + "L".join(f"{n1(x)} {n1(y)}" for x, y in ps) + ("Z" if fecha else "")


def riscos(pares):
    return "".join(f"M{n1(a[0])} {n1(a[1])}L{n1(b[0])} {n1(b[1])}" for a, b in pares)


def anima(quadros, dur, tempos=None, curva=None):
    kt = f' keyTimes="{";".join(tempos)}"' if tempos else ""
    ks = f' calcMode="spline" keySplines="{curva}"' if curva else ""
    return f'<animate attributeName="d" dur="{dur}s" repeatCount="indefinite"{kt}{ks} values="{";".join(quadros)}"/>'


def caminho(quadros, atributos, movimento, dur, **k):
    if not movimento:
        return f'<path {atributos} d="{quadros[0]}"/>'
    return f'<path {atributos} d="{quadros[0]}">{anima(quadros, dur, **k)}</path>'


def folha(H, t, titulo, corpo):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {L} {H}" role="img" aria-label="{titulo}"><title>{titulo}</title><rect width="{L}" height="{H}" rx="22" fill="{t["papel"]}"/>{corpo}</svg>'


BRACOS = [(0, -1, 0.8), (1, 0, 0.72), (0, 1, 1), (-1, 0, 0.72)]


def faces_da_estrela():
    fs = []
    for k, (dx, dy, C) in enumerate(BRACOS):
        for lado in (-1, 1):
            for frente in (1, -1):
                px, py = -dy * lado, dx * lado
                I = ((dx + px) * 0.13, (dy + py) * 0.13, 0)
                Q = (dx * C * 0.26 + px * 0.2, dy * C * 0.26 + py * 0.2, 0)
                T, V = (dx * C, dy * C, 0), (0, 0, 0.24 * frente)
                u, w = [a - b for a, b in zip(I, V)], [a - b for a, b in zip(T, V)]
                n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]]
                if n[2] * frente < 0:
                    n = [-a for a in n]
                m = 14
                borda = [tuple((1 - s) ** 2 * I[j] + 2 * (1 - s) * s * Q[j] + s * s * T[j] for j in range(3)) for s in (i / m for i in range(m + 1))]
                crista = [tuple(V[j] + (T[j] - V[j]) * i / m for j in range(3)) for i in range(m + 1)]
                fs.append((n, borda, crista, (k + (lado > 0)) % 2 == 0))
    return fs


def estrela(cx, cy, esc, t, movimento):
    fs = faces_da_estrela()
    crx, srx = math.cos(0.16), math.sin(0.16)

    def gira(p, ry):
        X, Z = p[0] * math.cos(ry) + p[2] * math.sin(ry), -p[0] * math.sin(ry) + p[2] * math.cos(ry)
        return X, p[1] * crx - Z * srx, p[1] * srx + Z * crx

    N = 24
    angulos = [0.38 * math.sin(2 * math.pi * i / N + 0.7) for i in range(N + 1)]
    vistas = {tuple(i for i, f in enumerate(fs) if gira(f[0], a)[2] > 0.002) for a in angulos}
    assert len(vistas) == 1
    visiveis = [fs[i] for i in vistas.pop()]
    P = lambda p, a: (cx + gira(p, a)[0] * esc, cy + gira(p, a)[1] * esc)
    contorno = lambda f, a: poli([P(p, a) for p in [f[2][0], *f[1], f[2][-1]]], True)
    pares = lambda cheia, a: riscos([(P(f[2][i], a), P(f[1][i], a)) for f in visiveis if f[3] == cheia for i in range(1, 14)])
    dur = 11
    por = lambda g: [g(a) for a in angulos]
    s = caminho(por(lambda a: "".join(contorno(f, a) for f in visiveis if not f[3])), f'fill="{t["papel"]}" stroke="{t["tinta"]}" stroke-width="1.4" stroke-linejoin="round"', movimento, dur)
    s += caminho(por(lambda a: "".join(contorno(f, a) for f in visiveis if f[3])), f'fill="{t["peca"]}" stroke="{t["tinta"]}" stroke-width="1.4" stroke-linejoin="round"', movimento, dur)
    s += caminho(por(lambda a: pares(False, a)), f'fill="none" stroke="{t["peca"]}" stroke-width=".9" opacity=".55"', movimento, dur)
    s += caminho(por(lambda a: pares(True, a)), f'fill="none" stroke="{t["papel"]}" stroke-width=".9" opacity=".55"', movimento, dur)
    return s


def chamada(pts, t, cor=None):
    return f'<path fill="none" stroke="{cor or t["tinta"]}" d="{poli(pts)}"/>'


def topo(t, movimento):
    H = 440
    cx, cy, e = 566, 206, 158
    s = mono("engenharia de software · campinas, sp", 36, 48, t["apoio"])
    s += texto("joão", 29, 158, 124, t["tinta"], peso=200, espaco=-0.075)[0]
    s += texto("tápparo", 31, 266, 124, t["tinta"], peso=200, espaco=-0.075)[0]
    s += texto("do servidor ao bolso,", 36, 334, 31, t["tinta"], "serifa", espaco=-0.01)[0]
    s += texto("software que eu uso todo dia", 36, 368, 31, t["tinta"], "serifa", espaco=-0.01)[0]
    s += f'<g fill="none" stroke="{t["apagado"]}"><path stroke-dasharray="5 5" d="M{cx} {cy - e * 0.98}V{cy + e * 1.12}M{cx - e * 0.9} {cy}H{cx + e * 0.9}"/>'
    s += "".join(f'<circle cx="{cx}" cy="{cy}" r="{n1(r * e)}"/>' for r in (0.72, 0.8, 1)) + "</g>"
    s += estrela(cx, cy, e, t, movimento)
    for y, rot, valores, (px, py), dobra in (
        (58, "trabalho", ["Tivit"], (cx + 4, cy - e * 0.62), 26),
        (146, "formação", ["PUC-Campinas"], (cx + e * 0.6, cy - 3), 24),
        (234, "foco", ["Pentest"], (cx + 20, cy + e * 0.3), 30),
        (322, "por hobby", ["construir", "coisas legais"], (cx + 5, cy + e * 0.8), 20),
    ):
        s += chamada([(px, py), (px + dobra, y - 4), (738, y - 4)], t) + mono(rot, 746, y, t["apoio"], 11)
        for i, v in enumerate(valores):
            s += texto(v, 746, y + 20 + 19 * i, 15, t["tinta"], peso=500, espaco=-0.01)[0]
    s += f'<path stroke="{t["tinta"]}" d="M36 404H844"/>'
    if movimento:
        s += f'<circle cy="404" r="5" fill="{t["sinal"]}" cx="36"><animate attributeName="cx" dur="24s" repeatCount="indefinite" calcMode="spline" keyTimes="0;.5;1" keySplines=".45 0 .55 1;.45 0 .55 1" values="36;844;36"/></circle>'
    else:
        s += f'<circle cy="404" r="5" fill="{t["sinal"]}" cx="844"/>'
    return folha(H, t, "João Tápparo, engenharia de software em Campinas. Do servidor ao bolso, software que eu uso todo dia.", s)


PISTA = [(0.30,), (-0.25, 45), (0.25, 90), (-0.25, 90), (0.25, 45), (0.45,), (0.25, 30), (-0.25, 30), (0.25,), (-0.30, 90), (0.15,), (-0.50, 30), (0.50, 30), (0.15,), (-0.25, 90), (-0.24, 40), (0.24, 40), (0.15,), (-0.28, 90), (0.20,), (0.24, 180), (0.15,), (-0.28, 90), (0.24, 45), (-0.24, 45), (-0.28, 90), (0.60,)]


def eixo_da_pista(passo=0.02):
    x, y, a = -0.72, -1.28, math.pi / 2
    ps = [(x, y, a)]
    for tr in PISTA:
        comp = tr[0] if len(tr) == 1 else abs(tr[0]) * math.radians(tr[1])
        n = max(1, round(comp / passo))
        giro = 0 if len(tr) == 1 else math.copysign(math.radians(tr[1]), tr[0]) / n
        for _ in range(n):
            a += giro / 2
            x, y = x + math.cos(a) * comp / n, y + math.sin(a) * comp / n
            a += giro / 2
            ps.append((x, y, a))
    return ps


def cabeca(t, kicker, numero, lado, frase, linhas, y0=48):
    s = mono(kicker, 36, y0, t["apoio"])
    corpo, larg = texto(numero, 30, y0 + 112, 124, t["tinta"], peso=200, espaco=-0.075)
    s += corpo
    for i, l in enumerate(lado):
        s += mono(l, 30 + larg + 16, y0 + 112 - 16 * (len(lado) - 1 - i), t["apoio"])
    s += texto(frase, 36, y0 + 160, 27, t["tinta"], "serifa")[0]
    for i, l in enumerate(linhas):
        s += texto(l, 36, y0 + 192 + 21 * i, 14.5, t["tinta"])[0]
    return s


def fecho(t, H, numero, frase, nota):
    s = f'<path stroke="{t["tinta"]}" d="M36 {H - 96}H330"/>'
    corpo, larg = texto(numero, 33, H - 36, 56, t["tinta"], peso=200, espaco=-0.06)
    return s + corpo + texto(frase, 33 + larg + 14, H - 53, 23, t["tinta"], "serifa")[0] + mono(nota, 33 + larg + 14, H - 36, t["apoio"], 11)


def pista(t, movimento):
    H, esc, meia, alt = 440, 146, 0.062, 13
    ps = eixo_da_pista()
    P = lambda x, y: (612 + y * esc * 1.06 + x * esc * 0.34, 206 + x * esc * 0.98)
    lado = lambda p, q: P(p[0] - math.sin(p[2]) * q, p[1] + math.cos(p[2]) * q)
    E, D, M = [lado(p, meia) for p in ps], [lado(p, -meia) for p in ps], [P(p[0], p[1]) for p in ps]
    paredes = []
    for borda, outra in ((E, D), (D, E)):
        for i in range(len(ps) - 1):
            a, b = borda[i], borda[i + 1]
            nx, ny = -(b[1] - a[1]), b[0] - a[0]
            mx, my = a[0] - outra[i][0], a[1] - outra[i][1]
            if nx * mx + ny * my < 0:
                nx, ny = -nx, -ny
            if ny > 0:
                paredes.append((max(a[1], b[1]), a, b))
    paredes.append((max(E[-1][1], D[-1][1]), E[-1], D[-1]))
    paredes.sort(key=lambda p: p[0])
    s = ""
    faixa = poli(E + D[::-1], True)
    quads = "".join(poli([a, b, (b[0], b[1] + alt), (a[0], a[1] + alt)], True) for _, a, b in paredes)
    s += f'<path fill="{t["papel"]}" stroke="{t["papel"]}" d="{quads}"/>'
    s += f'<path fill="none" stroke="{t["peca"]}" stroke-width=".9" opacity=".7" d="{riscos([(a, (a[0], a[1] + alt)) for _, a, b in paredes])}"/>'
    s += f'<path fill="none" stroke="{t["tinta"]}" stroke-width="1.3" stroke-linecap="round" d="{riscos([((a[0], a[1] + alt), (b[0], b[1] + alt)) for _, a, b in paredes])}"/>'
    trav = riscos([(E[i], D[i]) for i in range(2, len(ps) - 1, 2)])
    s += f'<path fill="{t["papel"]}" d="{faixa}"/><path fill="none" stroke="{t["peca"]}" stroke-width=".9" opacity=".5" d="{trav}"/>'
    acum = [0.0]
    for a, b in zip(M, M[1:]):
        acum.append(acum[-1] + math.dist(a, b))
    linhas = list(csv.DictReader(open(PISTA_CSV)))
    fracoes, j, Q = [], 0, 48
    for k in range(Q + 1):
        r = linhas[min(len(linhas) - 1, round(k / Q * (len(linhas) - 1)))]
        c = (float(r["x"]), float(r["y"]))
        j = min(range(j, min(len(ps), j + 30)), key=lambda i: math.dist(c, ps[i][:2]))
        fracoes.append(acum[j] / acum[-1])
    corre, dur = 0.86, 30
    vals = [f"{f:.4f}" for f in fracoes] + [f"{fracoes[-1]:.4f}"]
    tempos = [f"{k / Q * corre:.4f}" for k in range(Q + 1)] + ["1"]
    centro = poli(M)
    parado = fracoes[33]
    desenho = f'<path id="m" fill="none" stroke="#fff" stroke-width="30" pathLength="1" stroke-dasharray="1 2" stroke-dashoffset="{1 - parado:.4f}" d="{centro}">'
    if movimento:
        desenho += f'<animate attributeName="stroke-dashoffset" dur="{dur}s" repeatCount="indefinite" keyTimes="{";".join(tempos)}" values="{";".join(f"{1 - float(v):.4f}" for v in vals)}"/>'
    s += f'<mask id="feito" maskUnits="userSpaceOnUse" x="0" y="0" width="{L}" height="{H}">{desenho}</path></mask>'
    s += f'<g mask="url(#feito)"><path fill="{t["peca"]}" d="{faixa}"/><path fill="none" stroke="{t["papel"]}" stroke-width=".9" opacity=".55" d="{trav}"/></g>'
    s += f'<path fill="none" stroke="{t["tinta"]}" stroke-width="1.5" stroke-linejoin="round" d="{faixa}"/>'
    PONTOS = {}
    for indice, rot in ((0, "largada"), (9, "flugplatz"), (20, "karussell"), (len(PISTA), "chegada")):
        n = 0
        for tr in PISTA[:indice]:
            comp = tr[0] if len(tr) == 1 else abs(tr[0]) * math.radians(tr[1])
            n += max(1, round(comp / 0.02))
        PONTOS[rot] = M[n]
    for rot, desvio in ROTULOS.items():
        a = PONTOS[rot]
        b = (a[0] + desvio[0], a[1] + desvio[1])
        s += chamada([(a[0] + desvio[2], a[1] + desvio[3]), b], t) + mono(rot, b[0] + desvio[4], b[1] + desvio[5], t["apoio"], 11, ancora="fim" if desvio[4] < 0 else "inicio")
    if movimento:
        s += f'<circle r="8" fill="{t["sinal"]}"><animateMotion dur="{dur}s" repeatCount="indefinite" calcMode="linear" keyTimes="{";".join(tempos)}" keyPoints="{";".join(vals)}" path="{centro}"/></circle>'
    else:
        k = min(range(len(acum)), key=lambda i: abs(acum[i] / acum[-1] - parado))
        s += f'<circle r="8" fill="{t["sinal"]}" cx="{n1(M[k][0])}" cy="{n1(M[k][1])}"/>'
    s += cabeca(t, "eifel-ring-webots · python, em dupla", "8,0", ["metros", "18 curvas"], "um carro de F1 que enxerga a linha", ["Segue a pista só pela câmera, em Python", "puro, e para sozinho no fim."])
    s += fecho(t, H, "0,6", "cm fora do centro", "o maior desvio no webots")
    return folha(H, t, "eifel-ring-webots: um carro que enxerga a linha. Pista de 8 metros e 18 curvas, em Python puro.", s)


ROTULOS = {"largada": (0, 44, 0, 22, 4, 4), "flugplatz": (0, -34, 0, -12, 6, 2), "karussell": (0, -40, 0, -12, 6, 2), "chegada": (34, 0, 14, 0, 6, 4)}


def ganhos(t, movimento):
    H = 440
    ds = sorted((float(r["Delta"]) for r in csv.DictReader(open(GANHOS_CSV))), reverse=True)
    x0, w, base, DX, DY = 400, 2.86, 316, 26, -17
    escala = 232 / ds[0]
    alt = lambda d: d * escala
    pior = [i for i, d in enumerate(ds) if d < 0]

    def desenho(f):
        ys = [base - alt(d) * f for d in ds]
        k = pior[0]
        xk = x0 + k * w
        fr = [(x0, base)] + [p for i in range(k) for p in ((x0 + i * w, ys[i]), (x0 + (i + 1) * w, ys[i]))] + [(xk, base)]
        tampa = "".join(poli([(x0 + i * w, ys[i]), (x0 + (i + 1) * w, ys[i]), (x0 + (i + 1) * w + DX, ys[i] + DY), (x0 + i * w + DX, ys[i] + DY)], True) for i in range(k))
        degraus = "".join(poli([(x0 + (i + 1) * w, ys[i]), (x0 + (i + 1) * w + DX, ys[i] + DY), (x0 + (i + 1) * w + DX, (ys[i + 1] if i + 1 < k else base) + DY), (x0 + (i + 1) * w, ys[i + 1] if i + 1 < k else base)], True) for i in range(k))
        varas = riscos([((x0 + (i + 0.5) * w, base), (x0 + (i + 0.5) * w, ys[i])) for i in range(k)])
        neg = "".join(poli([(x0 + i * w, base), (x0 + (i + 1) * w, base), (x0 + (i + 1) * w, base + max(5 * f, -alt(ds[i]) * f)), (x0 + i * w, base + max(5 * f, -alt(ds[i]) * f))], True) for i in pior)
        return poli(fr, True), tampa, degraus, varas, neg, poli(fr[1:-1])

    q0, q1 = desenho(0.0), desenho(1.0)
    kw = dict(tempos=["0", ".12", ".34", ".9", "1"], curva=".5 0 .5 1;.3 0 .2 1;0 0 1 1;.5 0 .5 1")
    car = lambda i, at: caminho([q1[i]] if not movimento else [q0[i], q0[i], q1[i], q1[i], q0[i]], at, movimento, 16, **kw)
    s = f'<path fill="{t["papel"]}" stroke="{t["tinta"]}" stroke-width="1.2" d="{poli([(x0, base), (x0 + 142 * w, base), (x0 + 142 * w + DX, base + DY), (x0 + DX, base + DY)], True)}"/>'
    s += car(2, f'fill="{t["papel"]}" stroke="{t["peca"]}" stroke-width=".7"')
    s += car(1, f'fill="{t["papel"]}" stroke="{t["peca"]}" stroke-width=".7"')
    s += car(0, f'fill="{t["peca"]}"') + car(3, f'fill="none" stroke="{t["papel"]}" stroke-width=".9" opacity=".55"')
    s += car(5, f'fill="none" stroke="{t["tinta"]}" stroke-width="1.3" stroke-linejoin="round"')
    s += car(4, f'fill="{t["sinal"]}"')
    s += f'<path stroke="{t["tinta"]}" stroke-width="1.4" d="M{x0} {base}H{n1(x0 + 142 * w)}"/>'
    xm = x0 + 71 * w
    ym = base - alt((ds[70] + ds[71]) / 2)
    s += chamada([(xm, ym - 3), (xm, ym - 74)], t) + mono("na metade", xm + 8, ym - 64, t["apoio"], 11) + texto("2,7% menos erro", xm + 8, ym - 45, 15, t["tinta"], peso=500, espaco=-0.01)[0]
    xp = x0 + (pior[0] + 3) * w
    s += chamada([(xp, base + 12), (xp, base + 40)], t, t["sinal"]) + mono("6 pioraram", x0 + 142 * w, base + 56, t["sinal_texto"], 11, 500, "fim")
    s += mono("ajuste contra padrão, um bloco por dataset", x0, base + 24, t["apoio"], 11)
    s += cabeca(t, "mceq-beyondarena · pesquisa, em dupla", "136", ["de 142", "melhoram"], "ajuste fino ou padrão?", ["Oito modelos em 142 datasets, com e sem", "ajuste. Vale a pena, mas o ganho é modesto."])
    s += fecho(t, H, "20×", "o tempo de treino", "no mínimo · chega a 40×")
    return folha(H, t, "mceq-beyondarena: ajuste fino ou padrão? Em 136 de 142 datasets o ajuste reduziu o erro, com ganho mediano de 2,7%.", s)


def camadas(t, movimento):
    H, cx, topo_y, passo, esp = 440, 560, 116, 72, 9
    larg, comp = 124, 196

    def P(u, v, k):
        x, y = (u - 0.5) * larg, (v - 0.5) * comp
        return cx + (x - y) * 0.87, topo_y + (x + y) * 0.4 + k * passo

    def contorno(k, folga=0.0, r=20):
        ps = []
        a, b = larg * (1 - 2 * folga), comp * (1 - 2 * folga)
        for qx, qy, g in ((a - r, b - r, 0), (r, b - r, 90), (r, r, 180), (a - r, r, 270)):
            for i in range(9):
                w = math.radians(g + i * 11.25)
                ps.append(P(folga + (qx + r * math.cos(w)) / larg, folga + (qy + r * math.sin(w)) / comp, k))
        return ps

    def placa(k, cheia):
        c = contorno(k)
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(c, c[1:] + c[:1]))
        frente = [(a, b) for a, b in zip(c, c[1:] + c[:1]) if (a[0] - b[0]) * area > 0]
        d = "".join(poli([a, b, (b[0], b[1] + esp), (a[0], a[1] + esp)], True) for a, b in frente)
        s = f'<path fill="{t["papel"]}" stroke="{t["papel"]}" d="{d}"/>'
        varas = []
        for a, b in frente:
            n = max(1, round(math.dist(a, b) / 4))
            varas += [((a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n), (a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n + esp)) for i in range(n)]
        s += f'<path fill="none" stroke="{t["peca"]}" stroke-width=".9" opacity=".7" d="{riscos(varas)}"/>'
        s += f'<path fill="none" stroke="{t["tinta"]}" stroke-width="1.3" stroke-linecap="round" d="{riscos([((a[0], a[1] + esp), (b[0], b[1] + esp)) for a, b in frente])}"/>'
        return s + f'<path fill="{t["peca"] if cheia else t["papel"]}" stroke="{t["tinta"]}" stroke-width="1.4" d="{poli(c, True)}"/>'

    risco = lambda pares, cor, op=".6", g=".9": f'<path fill="none" stroke="{cor}" stroke-width="{g}" opacity="{op}" d="{riscos(pares)}"/>'
    s = ""
    for k in (3, 2, 1, 0):
        s += placa(k, k in (1, 3))
        if k == 0:
            s += f'<path fill="none" stroke="{t["tinta"]}" d="{poli(contorno(0, 0.06, 13), True)}"/>'
            for i in range(5):
                v = 0.24 + i * 0.135
                q = [P(0.17, v, 0), P(0.27, v, 0), P(0.27, v + 0.063, 0), P(0.17, v + 0.063, 0)]
                s += f'<path fill="{t["peca"] if i in (1, 2) else "none"}" stroke="{t["tinta"]}" stroke-width="1.1" d="{poli(q, True)}"/>'
                s += risco([(P(0.36, v + 0.032, 0), P((0.8, 0.66, 0.74, 0.58, 0.7)[i], v + 0.032, 0))], t["tinta"], "1", "1.6")
            s += risco([(P(0.38, 0.12, 0), P(0.62, 0.12, 0))], t["tinta"], "1", "3")
        elif k == 1:
            s += risco([(P(0.08, i / 24, 1), P(0.92, i / 24, 1)) for i in range(2, 23)], t["papel"])
        elif k == 2:
            s += risco([(P(0.1, i / 12, 2), P(0.9, i / 12, 2)) for i in range(1, 12)] + [(P(i / 8, 0.07, 2), P(i / 8, 0.93, 2)) for i in range(1, 8)], t["peca"])
        else:
            s += risco([(P(i / 16, 0.05, 3), P(i / 16, 0.95, 3)) for i in range(2, 15)], t["papel"])
    for k, rot, valor in ((0, "tela", "web e iPhone"), (1, "sem rede", "fila no aparelho"), (2, "api", "Hono"), (3, "banco", "D1, na Cloudflare")):
        a = max(contorno(k))
        s += chamada([(a[0] + 5, a[1] + 3), (722, a[1] + 3)], t) + mono(rot, 730, a[1] + 1, t["apoio"], 11) + texto(valor, 730, a[1] + 19, 14, t["tinta"], peso=500, espaco=-0.01)[0]
    xe, ye = min(contorno(0))
    x = xe - 14
    paradas = [ye + k * passo + 4 for k in range(4)]
    s += f'<path stroke="{t["tinta"]}" stroke-dasharray="4 4" d="M{n1(x)} {n1(paradas[0])}V{n1(paradas[3])}"/>'
    s += f'<path stroke="{t["tinta"]}" d="{"".join(f"M{n1(x)} {n1(y)}h11" for y in paradas)}"/>'
    if movimento:
        ys = [paradas[i] for i in (0, 0, 1, 1, 2, 3, 3, 0)]
        s += f'<circle r="7" cx="{n1(x)}" cy="{n1(paradas[1])}" fill="{t["sinal"]}"><animate attributeName="cy" dur="14s" repeatCount="indefinite" calcMode="spline" keyTimes="0;.12;.22;.5;.6;.7;.88;1" keySplines="{";".join([".45 0 .3 1"] * 7)}" values="{";".join(n1(y) for y in ys)}"/></circle>'
    else:
        s += f'<circle r="7" cx="{n1(x)}" cy="{n1(paradas[1])}" fill="{t["sinal"]}"/>'
    s += cabeca(t, "anota · typescript e swift", "31", ["rodadas", "de design"], "o app que eu fiz para mim", ["Tarefas, hábitos e dinheiro num lugar só,", "no web e no iPhone."])
    s += fecho(t, H, "0", "barras de sinal", "anota sem rede e envia depois")
    return folha(H, t, "anota: tarefas, hábitos e dinheiro no web e no iPhone. Funciona sem rede e sincroniza depois.", s)


for nome, t in TEMAS.items():
    for peca, f in (("topo", topo), ("pista", pista), ("ganhos", ganhos), ("camadas", camadas)):
        for mov in (True, False):
            p = SAIDA / f"{peca}-{nome}{'' if mov else '-parado'}.svg"
            p.write_text(f(t, mov))
            print(p.name, p.stat().st_size // 1024, "KB")
