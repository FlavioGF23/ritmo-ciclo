"""Build and deploy Ritmo to the dedicated local kind cluster."""

import argparse
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".local" / "kubernetes"
MANIFESTS = ROOT / "infra" / "kubernetes"
PROMETHEUS_CONFIG = ROOT / "infra" / "prometheus" / "prometheus.yml"
KUBECTL = ("kubectl", "--context", "kind-ritmo", "--namespace", "ritmo")
SECRET_KEYS = (
    "POSTGRES_ADMIN_PASSWORD", "APP_DB_PASSWORD", "IDENTITY_DB_PASSWORD",
    "RABBIT_PASSWORD", "KEYCLOAK_ADMIN_PASSWORD", "KEYCLOAK_CLEANUP_SECRET",
)
FILES = {
    "postgres-init.sh": "infra/postgres/init.sh",
    "ritmo-realm.json": "infra/keycloak/ritmo-realm.json",
    "identity_init.py": "infra/keycloak/identity_init.py",
    "ritmo.yml": "infra/kong/ritmo.yml",
}


def run(*command, capture=False, data=None):
    return subprocess.run(
        command, cwd=ROOT, check=True, text=True, encoding="utf-8",
        stdout=subprocess.PIPE if capture else None, input=data,
    ).stdout


def apply(data):
    run(*KUBECTL, "apply", "--server-side", "--field-manager=ritmo-deploy", "-f", "-", data=data)


def create(*args):
    return run(*KUBECTL, "create", *args, "--dry-run=client", "-o", "json", capture=True)


def rollout(*resources):
    for resource in resources:
        run(*KUBECTL, "rollout", "status", resource, "--timeout=420s")


def prepare_local_files(ip, port):
    STATE.mkdir(parents=True, exist_ok=True)
    ownership = ["--user", f"{os.getuid()}:{os.getgid()}"] if hasattr(os, "getuid") else []
    mode = ("--lan", ip) if ip else ("--local",)
    run(
        "docker", "run", "--rm", *ownership,
        "--mount", f"type=bind,source={ROOT},target=/source,readonly",
        "--mount", f"type=bind,source={STATE},target=/project",
        "-e", "RITMO_SETUP_DIR=/project", "-e", "RITMO_LOCAL_DIR=.",
        "-e", f"HTTPS_PORT={port}",
        "python:3.12-slim", "sh", "/source/scripts/setup-local.sh", *mode, capture=True,
    )


def configure_cluster(origin, previous):
    credentials = json.loads(create("secret", "generic", "ritmo-credentials", f"--from-env-file={STATE / '.env'}"))
    credentials["data"] = {key: credentials["data"][key] for key in SECRET_KEYS}
    if previous and json.loads(previous)["data"] != credentials["data"]:
        raise SystemExit("Las credenciales locales difieren de las del clúster. Recupera el .env de esta instalación.")
    apply(json.dumps(credentials))
    apply(create("configmap", "ritmo-config",
                 f"--from-literal=APP_ORIGIN={origin}",
                 f"--from-literal=OIDC_ISSUER={origin}/auth/realms/ritmo",
                 "--from-literal=KEYCLOAK_INTERNAL_URL=http://keycloak:8080/auth"))
    apply(create("configmap", "ritmo-files", *(f"--from-file={key}={path}" for key, path in FILES.items())))
    apply(create("configmap", "ritmo-monitoring", f"--from-file={PROMETHEUS_CONFIG}"))
    apply(create("secret", "tls", "ritmo-tls",
                 f"--cert={STATE / 'tls/cert.pem'}", f"--key={STATE / 'tls/key.pem'}"))


def load_images():
    images = {}
    for name in ("backend", "frontend"):
        tag = f"ritmo-{name}:k8s-build"
        run("docker", "build", "--tag", tag, name)
        image_id = run("docker", "image", "inspect", "--format", "{{.Id}}", tag, capture=True).strip()
        reference = f"ritmo-{name}:k8s-{image_id.split(':')[1][:16]}"
        run("docker", "tag", tag, reference)
        images[tag] = reference
    run("kind", "load", "docker-image", "--name", "ritmo", *images.values())
    return images


def deploy(ip, port):
    run(*KUBECTL, "get", "nodes")
    apply(create("namespace", "ritmo"))
    previous = run(
        *KUBECTL, "get", "secret", "ritmo-credentials", "--ignore-not-found", "-o", "json", capture=True,
    )
    if previous and not (STATE / ".env").is_file():
        raise SystemExit("Recupera .local/kubernetes/.env de esta instalación antes de volver a desplegar.")
    prepare_local_files(ip, port)
    origin = f"https://{ip or 'localhost'}:{port}"
    configure_cluster(origin, previous)
    images = load_images()

    revision = hashlib.sha256(origin.encode())
    for path in (*FILES.values(), STATE / "tls/cert.pem"):
        revision.update((ROOT / path).read_bytes())

    def apply_manifest(filename, config_revision=revision.hexdigest()):
        manifest = (MANIFESTS / filename).read_text(encoding="utf-8")
        for tag, reference in images.items():
            manifest = manifest.replace(tag, reference)
        apply(manifest.replace("CONFIG_REVISION", f'"{config_revision}"'))

    apply_manifest("storage.yaml")
    rollout("statefulset/postgres", "statefulset/rabbitmq")
    apply_manifest("identity.yaml")
    rollout("deployment/keycloak")
    run(*KUBECTL, "delete", "job/identity-setup", "--ignore-not-found")
    apply_manifest("identity-job.yaml")
    run(*KUBECTL, "wait", "--for=condition=complete", "job/identity-setup", "--timeout=360s")
    apply_manifest("app.yaml")
    rollout("deployment/api", "deployment/worker", "deployment/frontend", "deployment/gateway")
    monitoring_revision = hashlib.sha256(PROMETHEUS_CONFIG.read_bytes()).hexdigest()
    apply_manifest("monitoring.yaml", monitoring_revision)
    rollout("deployment/prometheus")

    address = f" --address {ip}" if ip else ""
    print(f"\nMantén abierto este comando para acceder a {origin}")
    print(f"kubectl --context kind-ritmo -n ritmo port-forward{address} svc/gateway {port}:8443")
    print("\nAbre otra terminal para acceder a Prometheus en http://127.0.0.1:9090")
    print("kubectl --context kind-ritmo -n ritmo port-forward svc/prometheus 9090:9090")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lan", metavar="IP", help="IPv4 de la laptop en la red Wi-Fi privada")
    parser.add_argument("--port", type=int, default=9443, help="Puerto HTTPS en la laptop (9443 por defecto)")
    options = parser.parse_args()
    if options.lan:
        try:
            address = ipaddress.IPv4Address(options.lan)
        except ipaddress.AddressValueError:
            parser.error("--lan requiere una dirección IPv4")
        if not any(address in ipaddress.IPv4Network(network)
                   for network in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")):
            parser.error("--lan requiere una dirección IPv4 privada")
    if not 1024 <= options.port <= 65535:
        parser.error("--port debe estar entre 1024 y 65535")
    try:
        deploy(options.lan, options.port)
    except FileNotFoundError as error:
        sys.exit(f"No se encontró {error.filename}. Comprueba que Docker, kubectl y kind estén instalados.")
    except subprocess.CalledProcessError as error:
        sys.exit(f"Falló {error.cmd[0]} en el despliegue (código {error.returncode}). Revisa el mensaje anterior.")


if __name__ == "__main__":
    main()
