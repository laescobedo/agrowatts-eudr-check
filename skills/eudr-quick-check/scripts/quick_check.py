#!/usr/bin/env python3
"""EUDR Quick Check (Python 3 standard library only).

Quick role and deadline classifier, the four-hectare geolocation rule and a basic GeoJSON
sanity check. Indicative only: not legal advice and not an official EUDR certification.
"""
import argparse
import datetime
import json
import math
import sys

CUTOFF = "2020-12-31"
D_LARGE = "2026-12-30"
D_SMALL = "2027-06-30"
LANGS = ("en", "es", "pt")
FOUR_HA = 4.0
HIGH_RISK = {"BY", "KP", "MM", "RU"}
# Source: EU Commission country classification list (benchmarking), https://green-forum.ec.europa.eu/countries-and-partnerships/country-classification-list_en
# Mexico is listed there as "standard risk category" (checked 2026-12-25).
STANDARD_RISK = {"BR", "ID", "MY", "CI", "CO", "PE", "CM", "PY", "MX"}
COMMODITIES = ("coffee", "cocoa", "soy", "cattle", "palm_oil", "rubber", "wood")
ALIASES = {"soya": "soy", "soja": "soy", "cafe": "coffee", "café": "coffee", "cacao": "cocoa", "cacau": "cocoa", "palm": "palm_oil",
           "oil_palm": "palm_oil", "dende": "palm_oil", "timber": "wood", "madera": "wood", "madeira": "wood", "ganado": "cattle", "gado": "cattle",
           "caucho": "rubber", "borracha": "rubber"}
ROLES = ("producer", "operator", "micro_small_primary", "downstream", "trader")
SIZES = ("large", "medium", "small", "micro", "natural_person")

T = {
    "disclaimer": ("Indicative quick check only. Not legal advice and not an official EUDR certification.",
                   "Revisión rápida indicativa. No es asesoría legal ni una certificación oficial EUDR.",
                   "Verificação rápida indicativa. Não é assessoria jurídica nem certificação oficial EUDR."),
    "h_role": ("Role and deadline", "Rol y fecha límite", "Papel e prazo"),
    "h_rule": ("Geolocation: four-hectare rule", "Geolocalización: regla de las cuatro hectáreas", "Geolocalização: regra dos quatro hectares"),
    "h_file": ("GeoJSON sanity check", "Revisión básica del GeoJSON", "Verificação básica do GeoJSON"),
    "role": ("Role", "Rol", "Papel"), "deadline": ("Application date", "Fecha de aplicación", "Data de aplicação"),
    "days": ("Days left", "Días restantes", "Dias restantes"), "inforce": ("already applies", "ya aplica", "já se aplica"),
    "cutoff": ("Deforestation cutoff", "Corte de deforestación", "Corte de desmatamento"),
    "risk": ("Producing country risk class", "Clase de riesgo del país productor", "Classe de risco do país produtor"),
    "why": ("Why", "Motivo", "Motivo"),
    "roles": {
        "producer": ("Producer or supplier outside the EU: not an operator; supplies geolocation, dates, quantities and evidence to the EU operator who files the DDS.",
                     "Productor o proveedor fuera de la UE: no es operador; aporta geolocalización, fechas, cantidades y evidencia al operador de la UE que presenta la DDS.",
                     "Produtor ou fornecedor fora da UE: não é operador; fornece geolocalização, datas, quantidades e evidências ao operador da UE que apresenta a DDS."),
        "operator": ("Operator: places on the EU market or exports from the EU; due diligence and a DDS before placing or exporting.",
                     "Operador: introduce en el mercado de la UE o exporta desde la UE; debida diligencia y DDS antes de introducir o exportar.",
                     "Operador: coloca no mercado da UE ou exporta da UE; diligência devida e DDS antes de colocar ou exportar."),
        "micro_small_primary": ("Micro or small primary operator: simplified declaration only if established in a LOW-risk country.",
                                "Operador primario micro o pequeño: declaración simplificada solo si está establecido en un país de RIESGO BAJO.",
                                "Operador primário micro ou pequeno: declaração simplificada apenas se estabelecido em país de BAIXO risco."),
        "downstream": ("Downstream operator: no own DDS; collect and keep upstream DDS reference numbers for five years.",
                       "Operador descendente: sin DDS propia; recopilar y conservar los números de referencia de la DDS anterior durante cinco años.",
                       "Operador a jusante: sem DDS própria; coletar e guardar os números de referência da DDS anterior por cinco anos."),
        "trader": ("Trader: no own DDS; collect and keep upstream DDS reference numbers for five years.",
                   "Comerciante: sin DDS propia; recopilar y conservar los números de referencia de la DDS anterior durante cinco años.",
                   "Comerciante: sem DDS própria; coletar e guardar os números de referência da DDS anterior por cinco anos."),
    },
    "basis": {
        "large": ("Article 38(2) as amended by Regulation (EU) 2025/2650.", "Artículo 38(2) modificado por el Reglamento (UE) 2025/2650.", "Artigo 38(2) alterado pelo Regulamento (UE) 2025/2650."),
        "small": ("Article 38(3): natural persons and micro or small undertakings established as such by 31 Dec 2024.", "Artículo 38(3): personas físicas y micro o pequeñas empresas constituidas como tales al 31 dic 2024.", "Artigo 38(3): pessoas físicas e micro ou pequenas empresas constituídas como tal até 31 dez 2024."),
        "small_new": ("Micro or small operator established after 31 Dec 2024: the later date does not apply.", "Operador micro o pequeño constituido después del 31 dic 2024: no aplica la fecha posterior.", "Operador micro ou pequeno constituído depois de 31 dez 2024: a data posterior não se aplica."),
        "small_unknown": ("Assumes it was established as micro or small by 31 Dec 2024. Confirm; otherwise 30 Dec 2026.", "Supone que se constituyó como micro o pequeño al 31 dic 2024. Confirmar; si no, 30 dic 2026.", "Supõe que foi constituído como micro ou pequeno até 31 dez 2024. Confirmar; se não, 30 dez 2026."),
        "wood": ("Wood products in the former EU Timber Regulation scope are excluded from the later date.", "Los productos de madera del antiguo Reglamento de Madera de la UE quedan fuera de la fecha posterior.", "Produtos de madeira do antigo Regulamento da Madeira da UE ficam fora da data posterior."),
        "downstream": ("Downstream operators and traders of every size: 30 Dec 2026 (confirm for your case).", "Operadores descendentes y comerciantes de todos los tamaños: 30 dic 2026 (confirmar para su caso).", "Operadores a jusante e comerciantes de todos os portes: 30 dez 2026 (confirmar para o seu caso)."),
        "supplier": ("Set by the EU operator you supply; earliest date shown because the buyer's size is unknown.", "Lo fija el operador de la UE al que abastece; se muestra la fecha más próxima porque no se conoce el tamaño del comprador.", "É definido pelo operador da UE que você abastece; mostra-se a data mais próxima porque o porte do comprador é desconhecido."),
    },
    "warn_simplified": ("Simplified declaration is not available for producers in standard-risk countries such as Brazil; the standard operator route applies.",
                        "La declaración simplificada no está disponible para productores de países de riesgo estándar como Brasil; aplica la vía de operador estándar.",
                        "A declaração simplificada não está disponível para produtores de países de risco padrão como o Brasil; aplica-se a via de operador padrão."),
    "rule": {
        "cattle": ("Cattle: geolocation covers every establishment where the animals were kept; a point is allowed whatever the size.", "Ganado: la geolocalización cubre cada establecimiento donde estuvieron los animales; se permite un punto sin importar el tamaño.", "Gado: a geolocalização cobre cada estabelecimento onde os animais estiveram; um ponto é permitido qualquer que seja o tamanho."),
        "poly_big": ("Polygon provided for a plot of {a} ha (4 ha or more): required and met.", "Polígono aportado para una parcela de {a} ha (4 ha o más): exigido y cumplido.", "Polígono fornecido para um talhão de {a} ha (4 ha ou mais): exigido e atendido."),
        "poly_small": ("Polygon provided (plot below 4 ha; a point would also be allowed).", "Polígono aportado (parcela de menos de 4 ha; también se permitiría un punto).", "Polígono fornecido (talhão abaixo de 4 ha; um ponto também seria permitido)."),
        "point_ok": ("Point accepted for a plot of {a} ha (below 4 ha).", "Punto aceptado para una parcela de {a} ha (menos de 4 ha).", "Ponto aceito para um talhão de {a} ha (abaixo de 4 ha)."),
        "point_bad": ("A point is not enough for a plot of {a} ha (4 ha or more): a polygon describing the perimeter is required.", "Un punto no basta para una parcela de {a} ha (4 ha o más): se exige un polígono que describa el perímetro.", "Um ponto não basta para um talhão de {a} ha (4 ha ou mais): exige-se um polígono que descreva o perímetro."),
        "point_unknown": ("Point without an area: cannot confirm the plot is below 4 ha. Give the area or draw a polygon.", "Punto sin superficie: no se puede confirmar que la parcela sea menor de 4 ha. Indique la superficie o dibuje un polígono.", "Ponto sem área: não é possível confirmar que o talhão tem menos de 4 ha. Informe a área ou desenhe um polígono."),
        "none": ("No geometry type given. Use --geometry point or polygon with --area-ha.", "No se indicó tipo de geometría. Use --geometry point o polygon con --area-ha.", "Tipo de geometria não informado. Use --geometry point ou polygon com --area-ha."),
        "boundary": ("Note: the Regulation says polygons for plots of MORE than four hectares; this tool asks for a polygon at 4.0 ha and above to stay on the safe side.", "Nota: el Reglamento exige polígonos para parcelas de MÁS de cuatro hectáreas; esta herramienta pide polígono desde 4,0 ha para ir por lo seguro.", "Nota: o Regulamento exige polígonos para talhões de MAIS de quatro hectares; esta ferramenta pede polígono a partir de 4,0 ha para ficar do lado seguro."),
    },
    "sanity": {
        "ok": ("No basic problems found in {n} feature(s). This is not a full validation.", "No se encontraron problemas básicos en {n} elemento(s). No es una validación completa.", "Nenhum problema básico encontrado em {n} elemento(s). Não é uma validação completa."),
        "range": ("Coordinates outside WGS84 ranges (lon -180..180, lat -90..90) in feature {i}.", "Coordenadas fuera de los rangos WGS84 (lon -180..180, lat -90..90) en el elemento {i}.", "Coordenadas fora dos intervalos WGS84 (lon -180..180, lat -90..90) no elemento {i}."),
        "swap": ("Feature {i}: latitude and longitude look swapped (EUDR files use longitude first).", "Elemento {i}: latitud y longitud parecen invertidas (los archivos EUDR usan longitud primero).", "Elemento {i}: latitude e longitude parecem invertidas (arquivos EUDR usam longitude primeiro)."),
        "proj": ("Feature {i}: values look like projected metres (UTM). Reproject to WGS84 (EPSG:4326).", "Elemento {i}: los valores parecen metros proyectados (UTM). Reproyectar a WGS84 (EPSG:4326).", "Elemento {i}: os valores parecem metros projetados (UTM). Reprojetar para WGS84 (EPSG:4326)."),
        "unclosed": ("Feature {i}: polygon ring is not closed (first and last point differ).", "Elemento {i}: el anillo del polígono no está cerrado (primer y último punto difieren).", "Elemento {i}: o anel do polígono não está fechado (primeiro e último ponto diferem)."),
        "short": ("Feature {i}: a polygon ring needs at least 4 positions (3 distinct plus closure).", "Elemento {i}: un anillo de polígono necesita al menos 4 posiciones (3 distintas más el cierre).", "Elemento {i}: um anel de polígono precisa de pelo menos 4 posições (3 distintas mais o fechamento)."),
        "dec": ("Feature {i}: only {d} decimal digits; EUDR needs at least 6.", "Elemento {i}: solo {d} decimales; EUDR exige al menos 6.", "Elemento {i}: apenas {d} casas decimais; o EUDR exige pelo menos 6."),
        "type": ("Feature {i}: geometry type {t} is not usable for plot geolocation (use Point or Polygon).", "Elemento {i}: el tipo de geometría {t} no sirve para geolocalizar parcelas (use Point o Polygon).", "Elemento {i}: o tipo de geometria {t} não serve para geolocalizar talhões (use Point ou Polygon)."),
        "area": ("Feature {i}: approximate area {a} ha.", "Elemento {i}: superficie aproximada {a} ha.", "Elemento {i}: área aproximada {a} ha."),
        "parse": ("Could not read the file as GeoJSON: {e}", "No se pudo leer el archivo como GeoJSON: {e}", "Não foi possível ler o arquivo como GeoJSON: {e}"),
    },
    "funnel_h": ("Need more than a quick check?", "¿Necesita más que una revisión rápida?", "Precisa de mais do que uma verificação rápida?"),
    "funnel": ("The full EUDR Readiness and DDS Prep skill adds the 13-point readiness score and prioritised gap checklist, the DDS preparation dossier, KML, KMZ and GPX conversion, TRACES NT geometry auto-fix with self-intersection checks and geodesic hectares, and EN/ES/PT farmer checklists. Find it on Agensi.io (https://www.agensi.io/skills/eudr-readiness-and-dds-prep-geolocation-check-and-dossier) or ask AgroWatts at https://agro-watts.com",
               "La skill completa EUDR Readiness and DDS Prep agrega la puntuación de preparación de 13 puntos y la lista priorizada de brechas, el expediente de preparación de la DDS, conversión de KML, KMZ y GPX, corrección automática de geometrías para TRACES NT con detección de autointersecciones y hectáreas geodésicas, y listas para productores en EN/ES/PT. Disponible en Agensi.io (https://www.agensi.io/skills/eudr-readiness-and-dds-prep-geolocation-check-and-dossier) o consulte a AgroWatts en https://agro-watts.com",
               "A skill completa EUDR Readiness and DDS Prep adiciona a pontuação de prontidão de 13 pontos e a lista priorizada de lacunas, o dossiê de preparação da DDS, conversão de KML, KMZ e GPX, correção automática de geometrias para o TRACES NT com detecção de autointerseções e hectares geodésicos, e listas para produtores em EN/ES/PT. Disponível no Agensi.io (https://www.agensi.io/skills/eudr-readiness-and-dds-prep-geolocation-check-and-dossier) ou fale com a AgroWatts em https://agro-watts.com"),
    "src": ("Sources: Regulation (EU) 2023/1115; Regulation (EU) 2025/2650 (EUR-Lex). Check current texts before relying on any date.", "Fuentes: Reglamento (UE) 2023/1115; Reglamento (UE) 2025/2650 (EUR-Lex). Verifique los textos vigentes antes de apoyarse en una fecha.", "Fontes: Regulamento (UE) 2023/1115; Regulamento (UE) 2025/2650 (EUR-Lex). Verifique os textos vigentes antes de confiar em uma data."),
}


def norm_commodity(c):
    c = str(c or "").strip().lower().replace(" ", "_").replace("-", "_")
    c = ALIASES.get(c, c)
    if c not in COMMODITIES:
        raise ValueError("Unknown commodity %r. Use one of: %s" % (c, ", ".join(COMMODITIES)))
    return c


def country_risk(code):
    code = str(code or "BR").upper()
    return "high" if code in HIGH_RISK else "standard" if code in STANDARD_RISK else "unknown"


def classify(role, size, established, commodity, country="BR", today=None, buyer_size=None):
    """established: True, False or None (unknown). Returns dict."""
    if role not in ROLES:
        raise ValueError("Unknown role %r. Use one of: %s" % (role, ", ".join(ROLES)))
    if size and size not in SIZES:
        raise ValueError("Unknown size %r. Use one of: %s" % (size, ", ".join(SIZES)))
    commodity = norm_commodity(commodity)
    risk = country_risk(country)
    warn = []
    eff = role
    if role == "micro_small_primary" and risk in ("standard", "high"):
        warn.append("warn_simplified")
        eff = "operator"
    small = size in ("small", "micro", "natural_person")
    if role == "producer":
        dl, basis = D_LARGE, "supplier"
        if buyer_size in ("small", "micro", "natural_person") and commodity != "wood":
            dl, basis = D_SMALL, "small"
    elif role in ("downstream", "trader"):
        dl, basis = D_LARGE, "downstream"
    elif small:
        if commodity == "wood":
            dl, basis = D_LARGE, "wood"
        elif established is True:
            dl, basis = D_SMALL, "small"
        elif established is False:
            dl, basis = D_LARGE, "small_new"
        else:
            dl, basis = D_SMALL, "small_unknown"
    else:
        dl, basis = D_LARGE, "large"
    today = today or datetime.date.today()
    return {"role": role, "effective_role": eff, "commodity": commodity, "deadline": dl, "basis": basis, "cutoff": CUTOFF,
            "days_left": (datetime.date.fromisoformat(dl) - today).days, "country_risk": risk, "warnings": warn}


def four_ha_rule(geometry, area_ha, cattle=False):
    """geometry: 'point', 'polygon' or None. Returns (status, key). Polygon needed at 4.0 ha or more (conservative)."""
    if cattle:
        return "pass", "cattle"
    if geometry == "polygon":
        return "pass", ("poly_big" if area_ha is not None and area_ha >= FOUR_HA else "poly_small")
    if geometry == "point":
        if area_ha is None:
            return "unknown", "point_unknown"
        return ("fail", "point_bad") if area_ha >= FOUR_HA else ("pass", "point_ok")
    return "unknown", "none"


class Num(float):
    def __new__(cls, text):
        o = float.__new__(cls, float(text))
        o.text = str(text)
        return o


def _dec(v):
    t = (v.text if isinstance(v, Num) else repr(v)).lstrip("+-")
    if "e" in t.lower():
        return 0
    return len(t.split(".")[1]) if "." in t else 0


def _approx_area_ha(ring):
    lat0 = sum(p[1] for p in ring) / len(ring)
    kx, ky = 111320.0 * math.cos(math.radians(lat0)), 110574.0
    xy = [((p[0] - ring[0][0]) * kx, (p[1] - ring[0][1]) * ky) for p in ring]
    s = sum(xy[i][0] * xy[i + 1][1] - xy[i + 1][0] * xy[i][1] for i in range(len(xy) - 1))
    return abs(s) / 2.0 / 10000.0


def geojson_sanity(text):
    """Returns (problems, infos, features) where problems/infos are lists of (key, params)."""
    problems, infos = [], []
    data = json.loads(text, parse_float=Num, parse_int=Num)
    if isinstance(data, dict) and data.get("type") == "FeatureCollection":
        geoms = [(f.get("geometry") or {}, f.get("properties") or {}) for f in data.get("features", [])]
    elif isinstance(data, dict) and data.get("type") == "Feature":
        geoms = [(data.get("geometry") or {}, data.get("properties") or {})]
    else:
        geoms = [(data, {})]
    results = []
    for i, (g, props) in enumerate(geoms, 1):
        t = g.get("type")
        c = g.get("coordinates")
        if t not in ("Point", "Polygon", "MultiPolygon"):
            problems.append(("type", {"i": i, "t": t}))
            continue
        flat = [c] if t == "Point" else [p for r in c for p in r] if t == "Polygon" else [p for poly in c for r in poly for p in r]
        bad = [p for p in flat if not (-180 <= float(p[0]) <= 180 and -90 <= float(p[1]) <= 90)]
        if bad:
            b = bad[0]
            if max(abs(float(b[0])), abs(float(b[1]))) > 1000:
                problems.append(("proj", {"i": i}))
            elif abs(float(b[0])) <= 90 and abs(float(b[1])) <= 180:
                problems.append(("swap", {"i": i}))
            else:
                problems.append(("range", {"i": i}))
            continue
        md = min(min(_dec(p[0]), _dec(p[1])) for p in flat)
        if md < 6:
            problems.append(("dec", {"i": i, "d": md}))
        rings = [] if t == "Point" else ([c] if t == "Polygon" else [poly for poly in c])
        area = None
        for poly in rings:
            ext = poly[0]
            if len(ext) < 4:
                problems.append(("short", {"i": i}))
            elif [float(x) for x in ext[0][:2]] != [float(x) for x in ext[-1][:2]]:
                problems.append(("unclosed", {"i": i}))
            else:
                a = _approx_area_ha([(float(p[0]), float(p[1])) for p in ext])
                area = (area or 0) + a
        a_prop = None
        for k in ("Area", "area_ha", "area"):
            if k in props:
                try:
                    a_prop = float(props[k])
                except (TypeError, ValueError):
                    pass
        results.append({"i": i, "type": t, "area_ha": area if area is not None else a_prop})
    for r in results:
        if r["type"] != "Point" and r["area_ha"] is not None:
            infos.append(("area", {"i": r["i"], "a": "%.2f" % r["area_ha"]}))
    return problems, infos, results


def render(lang, args, cl=None, rule=None, sanity=None):
    L = LANGS.index(lang)
    out = ["EUDR Quick Check (AgroWatts)", T["disclaimer"][L], ""]
    if cl:
        out.append("## " + T["h_role"][L])
        out.append("%s: %s" % (T["role"][L], T["roles"][cl["role"]][L]))
        out.append("%s: %s" % (T["deadline"][L], cl["deadline"]))
        d = cl["days_left"]
        out.append("%s: %s" % (T["days"][L], d if d >= 0 else "%d (%s)" % (d, T["inforce"][L])))
        out.append("%s: %s" % (T["cutoff"][L], cl["cutoff"]))
        out.append("%s: %s" % (T["risk"][L], cl["country_risk"]))
        out.append("%s: %s" % (T["why"][L], T["basis"][cl["basis"]][L]))
        for w in cl["warnings"]:
            out.append("! " + T[w][L])
        out.append("")
    if rule:
        status, key = rule
        out.append("## " + T["h_rule"][L])
        a = "?" if args.area_ha is None else "%g" % args.area_ha
        out.append("%s: %s" % (status.upper(), T["rule"][key][L].format(a=a)))
        out.append(T["rule"]["boundary"][L])
        out.append("")
    if sanity is not None:
        problems, infos, n = sanity
        out.append("## " + T["h_file"][L])
        if problems and problems[0][0] == "parse":
            out.append("ERROR: " + T["sanity"]["parse"][L].format(**problems[0][1]))
        else:
            for k, p in problems:
                out.append("ERROR: " + T["sanity"][k][L].format(**p))
            for k, p in infos:
                out.append("- " + T["sanity"][k][L].format(**p))
            if not problems:
                out.append(T["sanity"]["ok"][L].format(n=n))
        out.append("")
    out.append("## " + T["funnel_h"][L])
    out.append(T["funnel"][L])
    out.append("")
    out.append(T["src"][L])
    out.append(T["disclaimer"][L])
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="EUDR quick check: role, deadline, four-hectare rule, GeoJSON sanity.")
    ap.add_argument("--role", choices=ROLES)
    ap.add_argument("--size", choices=SIZES)
    ap.add_argument("--established-by-2024", choices=("yes", "no", "unknown"), default="unknown")
    ap.add_argument("--commodity", default="coffee")
    ap.add_argument("--country", default="BR")
    ap.add_argument("--buyer-size", choices=SIZES)
    ap.add_argument("--geometry", choices=("point", "polygon"))
    ap.add_argument("--area-ha", type=float)
    ap.add_argument("--cattle", action="store_true", help="plot is a cattle establishment")
    ap.add_argument("--geojson", help="GeoJSON file for a basic sanity check")
    ap.add_argument("--lang", choices=LANGS, default="en")
    ap.add_argument("--today", help="YYYY-MM-DD")
    a = ap.parse_args(argv)
    if not (a.role or a.geometry or a.geojson):
        ap.error("give at least --role, --geometry or --geojson")
    try:
        commodity = norm_commodity(a.commodity)
        today = datetime.date.fromisoformat(a.today) if a.today else None
        cl = None
        if a.role:
            if a.role in ("operator", "micro_small_primary") and not a.size:
                ap.error("--size is required for operators")
            est = {"yes": True, "no": False, "unknown": None}[a.established_by_2024]
            cl = classify(a.role, a.size, est, commodity, a.country, today, a.buyer_size)
        rule = four_ha_rule(a.geometry, a.area_ha, a.cattle or commodity == "cattle") if (a.geometry or a.area_ha is not None or a.cattle) else None
        sanity = None
        bad = False
        if a.geojson:
            try:
                with open(a.geojson, "r", encoding="utf-8-sig") as fh:
                    pr, inf, res = geojson_sanity(fh.read())
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
                pr, inf, res = [("parse", {"e": str(e)})], [], []
            sanity = (pr, inf, len(res))
            bad = bool(pr)
    except ValueError as e:
        print("ERROR: %s" % e, file=sys.stderr)
        return 2
    sys.stdout.write(render(a.lang, a, cl, rule, sanity))
    return 1 if (bad or (rule and rule[0] == "fail")) else 0


if __name__ == "__main__":
    sys.exit(main())
