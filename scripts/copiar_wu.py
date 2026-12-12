"""Copia los datos de las estaciones de Abrucena desde Weather Underground.

Uso: WU_API_KEY=... python3 copiar_wu.py datos_previos.json salida.json

Cada ejecución lee el directo y las lecturas de hoy (cada 5 minutos) de las
tres estaciones. El histórico horario
de 7 días y los resúmenes diarios se renuevan cada media hora, para no
gastar consultas de más (la clave gratuita admite unas 1.500 al día).
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

ESTACIONES = ["IABRUC5", "IABRUC12", "IABRUC13"]
API = "https://api.weather.com/v2/pws/{p}?stationId={id}&format=json&units=m&numericPrecision=decimal&apiKey={k}"
SEMANA_CADA = 25 * 60  # segundos

CUR = ["obsTimeLocal", "epoch", "humidity", "winddir", "solarRadiation", "uv"]
CUR_M = ["temp", "heatIndex", "dewpt", "windChill", "windSpeed", "windGust", "pressure", "precipRate", "precipTotal"]
HR = ["obsTimeLocal", "epoch", "humidityAvg", "humidityHigh", "humidityLow", "winddirAvg", "solarRadiationHigh", "uvHigh"]
HR_M = ["tempAvg", "tempHigh", "tempLow", "dewptAvg", "windspeedAvg", "windgustHigh", "pressureMax", "pressureMin", "precipRate", "precipTotal"]
DAY = ["obsTimeLocal", "epoch", "humidityAvg", "humidityHigh", "humidityLow", "winddirAvg", "solarRadiationHigh", "uvHigh"]
DAY_M = ["tempHigh", "tempLow", "tempAvg", "windgustHigh", "windspeedAvg", "pressureMax", "pressureMin", "precipTotal"]


def pedir(p, eid, key):
    url = API.format(p=p, id=eid, k=key)
    req = urllib.request.Request(url, headers={"Accept": "application/json", "Accept-Encoding": "identity"})
    with urllib.request.urlopen(req, timeout=40) as r:
        if r.status == 204:
            return None
        return json.loads(r.read().decode("utf-8"))


def recorta(o, campos, metricos):
    if not o:
        return None
    out = {k: o.get(k) for k in campos if o.get(k) is not None}
    m = o.get("metric") or {}
    out["metric"] = {k: m.get(k) for k in metricos if m.get(k) is not None}
    return out


def main(previo, salida):
    key = os.environ.get("WU_API_KEY", "").strip()
    if not key:
        print("Todavía no está guardado el secreto WU_API_KEY: no se copia nada.")
        return
    try:
        with open(previo, encoding="utf-8") as f:
            antes = json.load(f)
    except (OSError, ValueError):
        antes = {}
    ahora = int(time.time())
    semana = ahora - antes.get("weekUpdated", 0) > SEMANA_CADA
    res = {"updated": ahora, "source": "Weather Underground",
           "weekUpdated": ahora if semana else antes.get("weekUpdated", 0),
           "current": {}, "hourly": antes.get("hourly", {}), "daily": antes.get("daily", {}),
           "today": antes.get("today", {}), "errors": []}
    for eid in ESTACIONES:
        try:
            d = pedir("observations/current", eid, key)
            res["current"][eid] = recorta((d or {}).get("observations", [None])[0], CUR, CUR_M)
        except Exception as e:
            res["errors"].append(f"{eid} directo: {e}")
            res["current"][eid] = (antes.get("current") or {}).get(eid)
        try:  # lecturas de hoy cada 5 minutos: [epoch, temperatura, rocío, humedad, lluvia acumulada, intensidad]
            d = pedir("observations/all/1day", eid, key)
            res["today"][eid] = [[o.get("epoch"), (o.get("metric") or {}).get("tempAvg"), (o.get("metric") or {}).get("dewptAvg"), o.get("humidityAvg"),
                                  (o.get("metric") or {}).get("precipTotal"), (o.get("metric") or {}).get("precipRate")]
                                 for o in (d or {}).get("observations", [])]
        except Exception as e:
            res["errors"].append(f"{eid} hoy: {e}")
        if semana:
            try:
                d = pedir("observations/hourly/7day", eid, key)
                res["hourly"][eid] = [recorta(o, HR, HR_M) for o in (d or {}).get("observations", [])]
            except Exception as e:
                res["errors"].append(f"{eid} semana: {e}")
            try:
                d = pedir("dailysummary/7day", eid, key)
                res["daily"][eid] = [recorta(o, DAY, DAY_M) for o in (d or {}).get("summaries", [])]
            except Exception as e:
                res["errors"].append(f"{eid} resumen: {e}")
    if all(res["current"].get(e) is None for e in ESTACIONES) and res["errors"]:
        sys.exit("No se pudo leer ninguna estación: " + "; ".join(res["errors"]))
    with open(salida, "w", encoding="utf-8") as f:
        json.dump(res, f, separators=(",", ":"), ensure_ascii=False)
    print(f"Directo OK; semana {'renovada' if semana else 'sin cambios'}; avisos: {len(res['errors'])}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
