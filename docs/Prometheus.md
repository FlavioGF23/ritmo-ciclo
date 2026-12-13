# Monitoreo de Ritmo con Prometheus

Prometheus recoge datos del puerto interno de Kong cada 10 segundos. Las métricas de tráfico usan el nombre de la ruta o del servicio de Kong, el código HTTP y la duración. La opción de métricas por consumidor está desactivada. Estos datos permiten vigilar el tráfico de la aplicación web, FastAPI y Keycloak que pasa por Kong.

## Docker Compose

Desde la carpeta de Ritmo, con la configuración y el certificado ya preparados, aplica la actualización. Compose conserva los volúmenes de la instalación.

```powershell
docker compose up -d --wait
docker compose ps prometheus
```

Abre [Prometheus en la laptop](http://127.0.0.1:9090). Si el puerto está ocupado, puedes usar `$env:PROMETHEUS_PORT = "9091"` en PowerShell y repetir el arranque.

## Kubernetes

Desde la carpeta actualizada, ejecuta el script de despliegue con los argumentos de tu instalación. En Windows con la configuración predeterminada, usa lo siguiente. En macOS o Linux, sustituye `py -3` por `python3`.

```powershell
py -3 scripts/deploy-kubernetes.py
kubectl --context kind-ritmo -n ritmo port-forward svc/prometheus 9090:9090
```

Mantén abierta esa terminal y abre [Prometheus en la laptop](http://127.0.0.1:9090). Si Compose ya está usando el puerto local `9090`, cambia el último argumento a `9091:9090` y abre `http://127.0.0.1:9091`.

## Consultas para la exposición

En Prometheus, revisa **Status → Targets** y comprueba que `kong` aparezca como **UP**. Abre Ritmo y realiza una consulta de prueba. Espera al menos dos recolecciones para ver una tasa de solicitudes.

| Qué comprobar | Consulta PromQL |
| --- | --- |
| Disponibilidad de cada instancia de Kong | `up{job="kong"}` |
| Solicitudes por segundo por ruta y código HTTP | `sum by (route, code) (rate(kong_http_requests_total{job="kong"}[5m]))` |
| Latencia p95 por ruta, en milisegundos | `histogram_quantile(0.95, sum by (le, route) (rate(kong_request_latency_ms_bucket{job="kong"}[5m])))` |

Kong entrega las métricas por HTTP en el puerto interno `8100`. La interfaz de Prometheus queda accesible desde la propia laptop. En Kubernetes, el Service interno permite que Prometheus descubra los pods de Kong por DNS. Un volumen propio conserva las series de tiempo, con retención de hasta siete días y un límite de 512 MB para los bloques de la base de datos.
