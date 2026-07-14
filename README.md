# cc63d-lab-8 · Observabilidad del monolito de incidentes

Código base del **Lab 8** del curso CC63D (Universidad de Chile, DCC Educación
Continua). Tomamos el monolito de gestión de incidentes (Flask + SQLite) y le
sumamos **los tres pilares de la observabilidad**, todo corriendo en tu máquina
con `docker compose`, sin necesidad de una cuenta en la nube.

- **Métricas** → Prometheus + Grafana (venían desde la Clase 4).
- **Logs** → estructurados en JSON, correlacionados por `trace_id`.
- **Trazas** → OpenTelemetry exportando a **Jaeger** por OTLP.

> La instrumentación usa OpenTelemetry, que es *vendor-neutral*: la misma app que
> envía trazas a Jaeger en tu máquina las envía a Cloud Trace en la nube cambiando
> una sola variable de entorno. Eso es el **bonus** opcional del final.

## El stack

`docker compose up` levanta cuatro contenedores:

| Servicio | Para qué | URL |
|---|---|---|
| **app** | El monolito instrumentado | <http://localhost:8000> |
| **jaeger** | Backend de **trazas** + interfaz web | <http://localhost:16686> |
| **prometheus** | Recolecta las **métricas** (`/metrics`) | <http://localhost:9090> |
| **grafana** | **Dashboards** de las métricas (RED) | <http://localhost:3001> |

## Levantar el stack

Necesitas **Docker** con `docker compose`.

```bash
docker compose up --build
```

La primera vez tarda un poco (construye la imagen y baja Jaeger, Prometheus y
Grafana). Cuando esté arriba, abre <http://localhost:8000> y verás la interfaz.

### Generar datos y tráfico

En otra terminal, con el stack corriendo:

```bash
bash seed.sh          # crea servicios, un incidente y su post-mortem
bash loadtest.sh      # genera tráfico durante 60s (incluye errores 5xx)
```

## Qué observar en cada pilar

### 1. Métricas — Grafana

Abre <http://localhost:3001> (entras directo, sin login). El dashboard
**"RED — Incidentes"** ya está cargado, con cuatro paneles:

- **Rate**: requests por segundo, por endpoint.
- **Errors**: 5xx por segundo (los produce `/work`, que falla ~5%).
- **Duration**: latencia p99 por endpoint.
- **Base de datos**: latencia p99 de las queries a SQLite.

También puedes escribir PromQL a mano en Prometheus (<http://localhost:9090>):

```promql
sum(rate(http_requests_total[1m])) by (endpoint)
histogram_quantile(0.99, sum(rate(http_request_duration_seconds_bucket[5m])) by (le, endpoint))
```

### 2. Logs — estructurados en JSON

```bash
docker compose logs -f app
```

Cada línea es un JSON con `severity`, `message`, campos del evento y el
`trace_id` de la request. Ese `trace_id` es el que te lleva a la traza.

### 3. Trazas — Jaeger

Abre <http://localhost:16686>, elige el servicio **`incidentes`** y busca trazas.
Al abrir una request como `GET /incidents/1` verás la **cascada de spans**: el
span de la request y, colgando de él, un `sqlite.execute` por cada consulta a la
base. Ahí se ve *dónde se fue el tiempo*.

> **La conexión entre pilares:** copia el `trace_id` de un log JSON y pégalo en el
> buscador de Jaeger (o al revés). El mismo identificador enlaza el log con su
> traza. Una métrica te avisa, una traza te lleva al span lento, un log te da el
> detalle.

## Bonus (opcional): exportar a la nube

OpenTelemetry no está atado a Jaeger. Para enviar las trazas a **Cloud Trace** en
GCP, basta apuntar el exporter a otro endpoint OTLP (por ejemplo, a un
OpenTelemetry Collector con el exporter de Google), sin tocar el código de la app:

```yaml
# en compose.yaml, servicio app:
environment:
  OTEL_EXPORTER_OTLP_ENDPOINT: http://<tu-collector>:4317
```

## Estructura

```
app.py               Monolito: API + UI + métricas Prometheus
observability.py     Trazas OpenTelemetry (OTLP) y logs JSON
compose.yaml         app + jaeger + prometheus + grafana
prometheus.yml       Config de scrape de Prometheus
grafana/             Datasource y dashboard RED (provisioning)
loadtest.sh          Generador de tráfico
seed.sh              Datos de ejemplo vía la API
tests/               Pruebas automáticas (pytest)
```

## Pruebas

```bash
pip install -r requirements-dev.txt
pytest
```

Los tests corren con el SDK de OpenTelemetry desactivado (`OTEL_SDK_DISABLED`),
así no necesitan un backend de trazas a la escucha.
