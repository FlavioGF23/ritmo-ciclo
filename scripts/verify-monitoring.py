"""Verify that Prometheus collects API traffic through Kong."""

import json
import os
from pathlib import Path
import ssl
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
PROMETHEUS_URL = os.environ.get("PROMETHEUS_URL", "http://127.0.0.1:9090")
APP_ORIGIN = os.environ.get("APP_ORIGIN", "https://localhost:8443")
CA_FILE = os.environ.get("RITMO_CA_FILE", str(ROOT / ".local/ca/ritmo-ca.crt"))
API_SUCCESS = 'job="kong",route="ciclo-json",code="200",consumer=""'
API_LATENCY = 'job="kong",route="ciclo-json"'


def query(expression):
    url = f"{PROMETHEUS_URL}/api/v1/query?{urlencode({'query': expression})}"
    with urlopen(url, timeout=5) as response:
        samples = json.load(response)["data"]["result"]
    return [float(sample["value"][1]) for sample in samples]


def wait_until(expression, predicate):
    deadline = time.monotonic() + 60
    result = None
    while time.monotonic() < deadline:
        try:
            result = query(expression)
        except OSError as error:
            result = str(error)
        else:
            if predicate(result):
                return
        time.sleep(2)
    raise AssertionError(f"Prometheus no devolvió el resultado esperado para {expression}: {result}")


def verify():
    wait_until('up{job="kong"}', lambda values: bool(values) and all(value == 1 for value in values))
    counter = f"sum(kong_http_requests_total{{{API_SUCCESS}}})"
    latency = f"sum(kong_request_latency_ms_count{{{API_LATENCY}}})"
    previous_count = sum(query(counter))
    previous_latency = sum(query(latency))

    tls = ssl.create_default_context(cafile=CA_FILE)
    with urlopen(f"{APP_ORIGIN}/api/openapi.json", context=tls, timeout=8) as response:
        assert "/api/v1/cycles" in json.load(response)["paths"]

    wait_until(counter, lambda values: sum(values) > previous_count)
    wait_until(latency, lambda values: sum(values) > previous_latency)

    try:
        with urlopen(f"{APP_ORIGIN}/metrics", context=tls, timeout=8) as response:
            assert response.headers.get_content_type() == "text/html"
    except HTTPError as error:
        if error.code != 404:
            raise

    print("Prometheus verificó disponibilidad, solicitudes y latencia de Kong por su puerto interno.")


if __name__ == "__main__":
    verify()
