#!/bin/bash
# Genera tráfico contra la app para poblar métricas, trazas y logs.
# Uso:  bash loadtest.sh [URL_BASE] [DURACION_SEGUNDOS]
#   bash loadtest.sh                     # localhost:8000 durante 60s
#   bash loadtest.sh http://localhost:8000 120

BASE_URL="${1:-http://localhost:8000}"
DURATION="${2:-60}"

echo "Generando tráfico contra $BASE_URL durante ${DURATION}s..."
echo "(Ctrl-C para cortar antes)"

end=$((SECONDS + DURATION))
while [ $SECONDS -lt $end ]; do
  curl -s "$BASE_URL/incidents" >/dev/null
  curl -s "$BASE_URL/services" >/dev/null
  curl -s "$BASE_URL/incidents/1" >/dev/null      # traza con varias queries + JOIN
  curl -s "$BASE_URL/postmortems" >/dev/null
  curl -s "$BASE_URL/work" >/dev/null              # falla ~5%: alimenta el SLI de errores
  sleep 0.2
done

echo "Listo. Revisa Grafana (:3001), Jaeger (:16686) y los logs con 'docker compose logs app'."
