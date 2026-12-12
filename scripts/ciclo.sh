#!/usr/bin/env bash
# Copia los datos de Weather Underground cada 10 minutos durante unos 55 minutos.
# El flujo de GitHub Actions encadena después la siguiente ejecución, para no
# depender de la programación de GitHub, que se retrasa mucho en repositorios pequeños.
set -u
cd "$(dirname "$0")/.."
DESTINO="https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git"
FIN=$(( $(date +%s) + ${DURACION_MIN:-55} * 60 ))

copia() {
  rm -rf /tmp/datos && mkdir -p /tmp/datos
  if git fetch -q --depth 1 origin datos-wu 2>/dev/null && git show origin/datos-wu:wu.json > /tmp/previo.json 2>/dev/null; then :; else echo '{}' > /tmp/previo.json; fi
  python3 scripts/copiar_wu.py /tmp/previo.json /tmp/datos/wu.json || { echo "Fallo al leer las estaciones; se reintenta en la próxima vuelta"; return 0; }
  [ -f /tmp/datos/wu.json ] || return 0
  (
    cd /tmp/datos
    git init -q -b datos-wu
    git add wu.json
    git -c user.name="github-actions[bot]" -c user.email="41898283+github-actions[bot]@users.noreply.github.com" commit -q -m "Datos $(date -u +%Y-%m-%dT%H:%MZ)"
    git push -q -f "$DESTINO" datos-wu
  ) || echo "Fallo al publicar; se reintenta en la próxima vuelta"
}

while :; do
  echo "== Copia $(date '+%H:%M:%S')"
  copia
  AHORA=$(date +%s)
  ESPERA=$(( 600 - AHORA % 600 ))
  [ $(( AHORA + ESPERA )) -lt "$FIN" ] || break
  sleep "$ESPERA"
done
echo "Fin del ciclo"
