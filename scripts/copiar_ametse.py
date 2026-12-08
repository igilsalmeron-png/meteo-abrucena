"""Copia las lecturas de las estaciones de Abrucena publicadas en la Red MeteoSE de AMETSE.

Uso: python3 copiar_ametse.py datos_previos.json salida.json

Cada lectura se guarda como [epoch, temp, hum, viento, racha, dir, presion, lluvia_dia, intensidad].
Se conservan los últimos 8 días.
"""
import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

ESTACIONES = ["IABRUC5", "IABRUC12", "IABRUC13"]
BASE = "https://redmeteo.ametse.es/estacion.php?eid={eid}&dia={dia}&cd={cd}"
TZ = ZoneInfo("Europe/Madrid")
GUARDAR = 8 * 86400
UA = "meteo-abrucena/1.0 (app de las estaciones del Ayuntamiento de Abrucena)"

# Orden de los conjuntos de datos en cada gráfica de la ficha
MAPA = [
    {0: 1, 1: 2},              # Temperatura, Humedad
    {0: 3, 1: 5, 2: 4, 3: 6},  # Viento, Dirección, Racha, Presión
    {0: 7, 1: 8},              # Precipitación (acumulada del día), Intensidad
]


LOG = []


def bajar(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        html = r.read().decode("utf-8", "replace")
        LOG.append({"url": url, "status": r.status, "bytes": len(html), "charts": html.count("new Chart(")})
        return html


def lista(txt):
    return [v.strip().strip('"').strip("'") for v in txt.split(",")] if txt.strip() else []


def num(v):
    try:
        x = float(v)
        return round(x, 1)
    except (TypeError, ValueError):
        return None


def leer(html):
    filas = {}
    for g, trozo in enumerate(html.split("new Chart(")[1:4]):
        m = re.search(r"labels:\s*\[(.*?)\]", trozo, re.S)
        if not m:
            continue
        horas = lista(m.group(1))
        datos = [lista(d) for d in re.findall(r"data:\s*\[(.*?)\]", trozo, re.S)[: len(MAPA[g])]]
        for i, h in enumerate(horas):
            try:
                t = int(datetime.strptime(h, "%d/%m/%Y %H:%M").replace(tzinfo=TZ).timestamp())
            except ValueError:
                continue
            fila = filas.setdefault(t, [t] + [None] * 8)
            for k, col in MAPA[g].items():
                if k < len(datos) and i < len(datos[k]):
                    fila[col] = num(datos[k][i])
    return filas


def main(previo, salida):
    try:
        with open(previo, encoding="utf-8") as f:
            antes = json.load(f).get("stations", {})
    except (OSError, ValueError):
        antes = {}
    ahora = int(time.time())
    hoy = datetime.now(TZ).date()
    res = {"updated": ahora, "source": "redmeteo.ametse.es", "stations": {}}
    for eid in ESTACIONES:
        filas = {r[0]: r for r in antes.get(eid, {}).get("rows", [])}
        urls = [BASE.format(eid=eid, dia="", cd="24h")]
        mas_vieja = min(filas) if filas else ahora
        if mas_vieja > ahora - 6.5 * 86400:  # faltan días: se rellenan una vez
            for d in range(7, 0, -1):
                dia = hoy - timedelta(days=d)
                ini = int(datetime(dia.year, dia.month, dia.day, tzinfo=TZ).timestamp())
                if not any(ini <= t < ini + 86400 for t in filas):
                    urls.append(BASE.format(eid=eid, dia=dia.strftime("%d-%m-%Y"), cd=""))
        for u in urls:
            try:
                nuevas = leer(bajar(u))
                LOG[-1]["filas"] = len(nuevas)
                filas.update(nuevas)
            except Exception as e:  # una página fallida no para el resto
                LOG.append({"url": u, "error": str(e)[:200]})
                print(f"Aviso {eid}: {u}: {e}", file=sys.stderr)
            time.sleep(1)
        filas = [r for t, r in sorted(filas.items()) if t > ahora - GUARDAR and t <= ahora + 600]
        res["stations"][eid] = {"rows": filas}
        print(f"{eid}: {len(filas)} lecturas")
    res["log"] = LOG[-30:]
    with open(salida, "w", encoding="utf-8") as f:
        json.dump(res, f, separators=(",", ":"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
