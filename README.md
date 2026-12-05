# Ritmo

Ritmo es una aplicación web en español para registrar el inicio de la menstruación, consultar el historial y obtener estimaciones orientativas para la planificación del embarazo. El repositorio contiene un proyecto académico y ejemplos ficticios.

## Material del proyecto

- [Manual Word de instalación y uso](docs/Manual_Usuario_Ritmo.docx)
- [PowerPoint con capturas en laptop y Android](docs/Ritmo_Web_y_Android.pptx)
- [Prompt de la actualización](docs/Prompt_Ritmo.md)

## Arranque en la laptop

En Windows y macOS, instala e inicia [Docker Desktop](https://docs.docker.com/get-docker/desktop/). En Linux, usa Docker con Compose y OpenSSL. Descarga el repositorio, abre una terminal en la carpeta con `compose.yaml` y ejecuta:

```sh
docker compose -f compose.setup.yaml run --rm setup --local
docker compose up --build -d --wait
```

En Linux, reemplaza el primer comando por `./scripts/setup-local.sh --local`. El primer arranque descarga las imágenes y puede tardar varios minutos.

Importa el certificado público `.local/ca/ritmo-ca.crt` como autoridad raíz de confianza de tu navegador o sistema. Usa únicamente el certificado creado por tu propia instalación. Después, abre [Ritmo en la laptop](https://localhost:8443). En el modo demo puedes explorar el calendario con datos ficticios. Crea una cuenta de prueba para guardar el historial.

## Abrir Ritmo en Android

1. Conecta la laptop y el teléfono a la misma red Wi-Fi privada. Identifica la dirección IPv4 de la laptop en esa red. `192.168.1.50` es un ejemplo.
2. Ejecuta estos comandos con tu IPv4 real en la carpeta del proyecto:

   ```sh
   docker compose -f compose.setup.yaml run --rm setup --lan 192.168.1.50
   docker compose up -d --wait
   ```

   Si usas Linux, el primer comando es `./scripts/setup-local.sh --lan 192.168.1.50`.
3. Transfiere al teléfono solo el archivo público `.local/ca/ritmo-ca.crt`. En Ajustes de Android, busca **Instalar un certificado** y elige **Certificado de CA**. Los nombres pueden variar según el fabricante. Abre Chrome y usa la dirección HTTPS que mostró la preparación, por ejemplo `https://192.168.1.50:8443`.
4. Usa esa misma dirección en la laptop mientras esté habilitado el modo LAN. Si quieres un acceso directo en el teléfono, en el menú de Chrome elige **Añadir a pantalla de inicio**. La laptop debe permanecer encendida y Docker debe estar en ejecución.

En modo LAN, Kong escucha en la IPv4 indicada y los demás servicios permanecen en la red interna de Compose. Si Android no conecta, confirma la IP, el puerto y que la red permita comunicación entre dispositivos. Si el firewall requiere una regla, permite solo el puerto de Ritmo en la red privada. Si cambia la IP, repite la preparación con la nueva dirección y vuelve a arrancar Compose.

Para regresar al acceso exclusivo desde la laptop, vuelve a ejecutar la preparación con `--local` y después `docker compose up -d --wait`. Para detener Ritmo y conservar los datos, usa `docker compose down`. Conserva `.env` y `.local` en la laptop. Ahí están las credenciales y los certificados de la instalación, y ambos quedan fuera de Git.

## Arquitectura del curso

```mermaid
flowchart LR
    User[Navegador] -->|HTTPS| Kong[Kong · API Gateway]
    Kong -->|Interfaz| Web[React y TypeScript]
    Kong -->|OpenID Connect PKCE| KC[Keycloak]
    Kong -->|REST y JSON con JWT| API[API FastAPI]
    API -->|Transacción| DB[(PostgreSQL · ciclos y bandeja de salida)]
    KC --> IdentityDB[(PostgreSQL · base de identidad)]
    Worker[Consumidor Python] -->|Lee y confirma publicación| DB
    Worker -->|Publica un UUID| Queue[RabbitMQ]
    Queue -->|Entrega persistente| Worker
    Worker -->|Guarda estimaciones| DB
    Worker -->|Completa el borrado de cuenta| KC
```

- Kong recibe HTTPS, enruta a los servicios, limita solicitudes y bloquea la administración pública de Keycloak. Los servicios internos quedan en la red de Compose.
- Keycloak autentica con OpenID Connect y PKCE. La API valida la firma RS256, el emisor, la audiencia y el cliente del token. Cada consulta y modificación de registros está acotada al identificador del usuario autenticado.
- FastAPI valida el consentimiento y guarda el registro junto al evento en una transacción. El consumidor publica la fila pendiente en RabbitMQ con confirmación del broker. El mensaje contiene solo un UUID opaco. Al recibirlo, consulta la versión actual del historial, guarda la estimación y confirma la entrega. Si se repite un mensaje, la versión y la fila de salida permiten procesarlo sin duplicar el efecto.
- Borrar el historial elimina fechas, preferencias y estimaciones. Borrar una cuenta elimina esos datos en la misma transacción y encola la eliminación de la identidad en Keycloak. El consumidor reintenta las tareas pendientes. El cliente no almacena el historial ni los tokens en almacenamiento persistente del navegador.

Los registros de acceso de Kong, Nginx y Uvicorn están desactivados. Las fechas se reciben en el cuerpo JSON y se excluyen de RabbitMQ. Compose publica HTTPS en la interfaz local de forma predeterminada. El modo LAN habilita exclusivamente la IPv4 privada configurada y mantiene una autoridad local de desarrollo. Usa datos ficticios con esta configuración.

## API

La documentación interactiva está en [Swagger UI](https://localhost:8443/api/docs) y el contrato en [OpenAPI JSON](https://localhost:8443/api/openapi.json). Las rutas bajo `/api/v1` requieren un token de acceso de `ritmo-web`.

| Método | Ruta | Operación |
| --- | --- | --- |
| GET | `/dashboard` | Consentimiento, historial, preferencias y estimación |
| POST | `/consent` | Confirmar el uso de datos |
| POST | `/cycles` | Registrar la fecha y, opcionalmente, la duración habitual |
| PUT, DELETE | `/cycles/{id}` | Editar o borrar una fecha propia |
| PUT | `/preferences` | Actualizar duración y regularidad |
| DELETE | `/history` | Eliminar registros y estimaciones |
| DELETE | `/account` | Eliminar los datos y solicitar el borrado de la identidad |

## Cómo se estiman las fechas

Con al menos tres registros, Ritmo promedia hasta los últimos seis intervalos. Con menos registros necesita al menos una fecha y la duración habitual declarada. En un ciclo de 28 días estima la ovulación en el día 14, contando el inicio de la menstruación como día 1. La ventana orientativa abarca ese día y los cinco anteriores. No muestra fechas precisas si el ciclo se declara irregular, si un intervalo usado queda fuera de 21 a 35 días o si la diferencia entre el mayor y el menor supera siete días. Estos umbrales son criterios de este prototipo. Si la menstruación estimada ya pasó, el calendario pide actualizar el historial.

Las estimaciones no confirman la ovulación ni diagnostican la fertilidad. La aplicación no sirve como anticonceptivo. [Orientación clínica de ASRM](https://www.asrm.org/practice-guidance/practice-committee-documents/optimizing-natural-fertility-a-committee-opinion-2021/)

## Pruebas

```sh
(cd backend && python -m unittest discover -s tests -v)
python -m pip install -r backend/requirements.txt
python scripts/integration.py
```

GitHub Actions compila el stack y ejecuta las pruebas de cálculo y de integración en localhost y después de cambiar el origen a una IP privada. La integración crea cuentas ficticias y verifica HTTPS, el registro y el inicio de sesión con PKCE, el consentimiento, el aislamiento entre cuentas, el recálculo y el borrado.
