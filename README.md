# Ritmo

Ritmo es una aplicación web académica para registrar el inicio de la menstruación, consultar el historial y ver estimaciones del ciclo. Puedes explorar el calendario con datos ficticios en **Modo demo** o crear una cuenta de prueba para guardar registros.

## Arranque en la laptop

En Windows y macOS, instala e inicia Docker Desktop. En Linux, usa Docker con Compose y OpenSSL. Abre una terminal en la carpeta que contiene `compose.yaml`. [Instalación de Docker Desktop](https://docs.docker.com/get-docker/desktop/)

```sh
docker compose -f compose.setup.yaml run --rm setup --local
docker compose up --build -d --wait
```

En Linux, sustituye el primer comando por `./scripts/setup-local.sh --local`. Importa el certificado público `.local/ca/ritmo-ca.crt` generado por tu propia instalación y abre `https://localhost:8443`. El manual de instalación explica cómo importar el certificado según tu sistema. [Manual de instalación en Word](docs/Manual_Usuario_Ritmo.docx)

## Abrir Ritmo en Android

Usa el modo LAN para abrir Ritmo en Chrome desde un Android conectado a la misma Wi-Fi privada que la laptop. El manual técnico muestra cómo configurar la IP, instalar el certificado en el celular y comprobar la conexión. [Configurar el acceso desde Android](docs/Manual_Tecnico_Ritmo.md#acceso-desde-android)

## Despliegue con Kubernetes

Puedes ejecutar Ritmo en un clúster local con kind. Kubernetes administra los servicios, el almacenamiento persistente y las réplicas de la API y el worker. [Instalación en Windows, acceso por Wi-Fi y comandos de diagnóstico](docs/Kubernetes.md)

## Monitoreo con Prometheus

Prometheus recoge la disponibilidad de Kong, los códigos HTTP y la latencia por ruta. En Docker Compose abre `http://127.0.0.1:9090`. En Kubernetes puedes usar el reenvío de puerto local. [Comandos y consultas de ejemplo](docs/Prometheus.md)

## Material del proyecto

- [Manual técnico de uso, API y diagnóstico](docs/Manual_Tecnico_Ritmo.md)
- [Manual Word de instalación](docs/Manual_Usuario_Ritmo.docx)
- [PowerPoint con capturas en laptop y Android](docs/Ritmo_Web_y_Android.pptx)

## Arquitectura del curso

```mermaid
flowchart LR
    Browser[Navegador] -->|HTTPS| Kong[Kong]
    Kong -->|Interfaz| Web[React y TypeScript]
    Kong -->|OpenID Connect con PKCE| KC[Keycloak]
    Kong -->|API REST y JSON| API[FastAPI]
    Prometheus -->|Recoge métricas internas| Kong
    API -->|Registros y tareas pendientes| DB[(PostgreSQL)]
    KC -->|Base de identidad| DB
    Worker[Worker Python] -->|Lee tareas y guarda estimaciones| DB
    Worker <-->|Identificador del evento| Queue[RabbitMQ]
```

Kong enruta el tráfico y limita solicitudes. FastAPI valida el token de Keycloak, restringe los registros a su cuenta y guarda cada cambio junto con la tarea de recálculo. El worker procesa la tarea de forma asíncrona. [Flujo y referencia de la API](docs/Manual_Tecnico_Ritmo.md#api-y-flujo-de-datos)

## Pruebas

GitHub Actions verifica el arranque con Docker Compose y Kubernetes, la autenticación, el aislamiento entre cuentas, el recálculo y la recolección de métricas. También prueba el cambio a una IP privada en Docker Compose. [Ejecutar las pruebas](docs/Manual_Tecnico_Ritmo.md#verificación-del-entorno)
