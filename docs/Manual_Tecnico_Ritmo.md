# Manual técnico de Ritmo

Ritmo funciona en el navegador. Docker Compose ejecuta la interfaz, la autenticación y los servicios de datos en la laptop. Este manual explica cómo usar el calendario y el historial, cómo acceder desde Android y cómo comprobar que cada parte esté funcionando.

## Abrir la aplicación

Ejecuta los comandos desde la carpeta que contiene `compose.yaml`, con Docker en ejecución. En Windows y macOS usa la preparación mediante Compose. En Linux puedes usar el script local con OpenSSL.

```sh
docker compose -f compose.setup.yaml run --rm setup --local
docker compose up --build -d --wait
```

En Linux, sustituye el primer comando por `./scripts/setup-local.sh --local`. Importa como autoridad de confianza el certificado público `.local/ca/ritmo-ca.crt` generado por tu propia instalación y abre `https://localhost:8443`. El primer arranque puede tardar varios minutos en descargar imágenes y preparar los servicios. [Guía de certificados para la laptop](Manual_Usuario_Ritmo.docx)

Ritmo también se puede desplegar en un clúster local de Kubernetes con kind. La guía cubre el arranque, el acceso desde Android y el escalado de la API y el worker. [Guía de Kubernetes](Kubernetes.md)

### Acceso desde Android

1. Conecta la laptop y el celular a la misma red Wi-Fi privada. En Windows, ejecuta `ipconfig` y busca la **Dirección IPv4** del adaptador **Wi-Fi**. En macOS, consulta **Ajustes del Sistema → Wi-Fi → Detalles → TCP/IP**. En Linux, puedes consultar `ip -4 addr`.
2. En la carpeta de Ritmo, ejecuta estos comandos. Sustituye `192.168.1.50` por la IPv4 de tu laptop. En Linux, cambia el primer comando por `./scripts/setup-local.sh --lan 192.168.1.50` con tu IP real.

   ```sh
   docker compose -f compose.setup.yaml run --rm setup --lan 192.168.1.50
   docker compose up -d --wait
   ```

3. Copia al Android únicamente el archivo público `.local/ca/ritmo-ca.crt`, por ejemplo, mediante USB. En **Ajustes**, busca **Instalar un certificado**, elige **Certificado de CA** y selecciona el archivo. Usa el certificado de tu propia instalación. Si el teléfono pertenece a otra persona, pídele que complete ese paso.
4. Abre en Chrome la dirección HTTPS que mostró la preparación. Con la IP de ejemplo sería `https://192.168.1.50:8443`. En modo LAN, usa esa misma dirección en la laptop y en el celular. Puedes crear un acceso directo con **Añadir a pantalla de inicio** en Chrome.

Mantén la laptop encendida y Docker en ejecución. Si cambia la IP de tu laptop, repite los comandos de preparación y arranque con la nueva dirección.

## Usar Ritmo en el navegador

### Explorar el modo demo

Al abrir **Tu calendario** aparece **Modo demo** con fechas ficticias. Puedes seleccionar días, cambiar el mes y practicar cómo registrar, editar o eliminar una fecha. Los cambios de la demo se pierden al recargar. Para la exposición o las pruebas académicas, usa datos ficticios también en las cuentas de prueba.

### Crear una cuenta de prueba

1. Pulsa **Iniciar sesión** en la navegación y elige **Crear cuenta**. Completa el formulario de Keycloak y regresa a Ritmo.
2. Si ya tienes una cuenta, elige **Iniciar sesión** dentro del mismo cuadro. Abre la misma dirección HTTPS en cada dispositivo donde quieras consultar esa cuenta.
3. Lee el bloque **Consentimiento para registrar ciclos**, marca la casilla de confirmación y pulsa **Confirmar consentimiento**. La aplicación guarda tus registros después de que confirmas el consentimiento.

### Registrar, editar y consultar fechas

1. En **Calendario** o **Historial**, pulsa **Registrar menstruación**.
2. Selecciona el **primer día de la menstruación**. Puedes indicar la duración habitual del ciclo en días. Se trata del intervalo entre los inicios de dos menstruaciones. Pulsa **Guardar** y verifica que aparezca **Menstruación registrada**.
3. Abre **Historial** para revisar los registros, ordenados del más reciente al más antiguo. Usa el **lápiz** para editar una fecha. El botón con el **cesto** abre una confirmación para eliminar ese registro.
4. En **Configuración**, puedes ajustar la duración habitual o marcar **Mis ciclos suelen ser irregulares**. Pulsa **Guardar cambios** para aplicar las preferencias. En una cuenta, los cambios solicitan un nuevo cálculo.

### Leer las estimaciones

Pulsa un día para ver su detalle debajo del calendario. Usa las flechas para cambiar de mes y **Hoy** para regresar a la fecha actual. El panel **Próximas fechas** muestra la próxima menstruación, la ovulación y la ventana fértil cuando hay una estimación disponible.

| Lo que muestra Ritmo | Qué significa |
| --- | --- |
| Menstruación registrada | La fecha de inicio que se guardó en el historial. |
| Estimación disponible | El cálculo usa una duración habitual indicada o el promedio de hasta seis intervalos recientes. El promedio requiere al menos tres fechas de inicio. |
| Datos insuficientes | Agrega fechas de inicio o guarda una duración habitual junto con al menos una fecha. |
| Ciclos variables | El prototipo omite fechas precisas si se indicó irregularidad, si un intervalo usado queda fuera de 21 a 35 días o si los intervalos difieren por más de siete días. |
| Recálculo en curso | La tarea de recálculo está pendiente. Ritmo consulta el resultado automáticamente. |
| Estimación vencida | La próxima menstruación estimada ya pasó. Un nuevo registro actualiza el cálculo. |

Las fechas son orientativas. Para decisiones médicas o de anticoncepción, consulta a un profesional de salud. [Guía de la ASRM](https://www.asrm.org/practice-guidance/practice-committee-documents/optimizing-natural-fertility-a-committee-opinion-2021/)

### Cerrar sesión y gestionar datos

| Acción | Dónde se realiza | Efecto |
| --- | --- | --- |
| Cerrar sesión | **Mi cuenta → Cerrar sesión** | Finaliza la sesión en el navegador. El historial sigue vinculado a la cuenta. |
| Eliminar un registro | **Historial → cesto → Eliminar** | Borra la fecha seleccionada y solicita el recálculo. |
| Borrar historial | **Configuración → Borrar historial → Eliminar** | Borra las fechas, las estimaciones y las preferencias del ciclo. Conserva la cuenta. |
| Eliminar cuenta | **Configuración → Eliminar cuenta → Eliminar** | Borra los datos del ciclo, cierra la sesión y solicita al worker que elimine la identidad de Keycloak. |

## API y flujo de datos

El navegador se conecta a Kong por HTTPS. Kong dirige las solicitudes de la interfaz al servidor Nginx que entrega React. También enruta las solicitudes de identidad a Keycloak y las de datos a FastAPI. Keycloak autentica al usuario con OpenID Connect y PKCE. FastAPI valida el token de acceso y usa la identidad incluida en él para limitar cada consulta o modificación a su cuenta. [Configuración de rutas](../infra/kong/ritmo.yml) · [Validación de identidad](../backend/app/auth.py)

Cuando se guarda un cambio, FastAPI escribe los datos y la tarea pendiente en una sola transacción de PostgreSQL. El worker publica en RabbitMQ un mensaje que contiene solo el identificador de la tarea. Después consume el mensaje, lee los datos en PostgreSQL y guarda el cálculo actualizado. La interfaz consulta el panel hasta que termina el recálculo. [API FastAPI](../backend/app/main.py) · [Procesamiento de tareas](../backend/app/worker.py)

### Referencia de la API

Abre `https://localhost:8443/api/docs` para consultar Swagger UI o `https://localhost:8443/api/openapi.json` para leer el contrato OpenAPI. Si activaste el modo LAN, abre esas rutas en la dirección HTTPS indicada por la preparación.

Las rutas de datos requieren un token de acceso del cliente `ritmo-web` para la audiencia `ritmo-api`. Envíalo en el encabezado `Authorization: Bearer <token>`. Los campos de fecha usan el formato `AAAA-MM-DD`. [Contratos de la API](../backend/app/main.py)

| Método y ruta | Operación | Respuesta esperada |
| --- | --- | --- |
| `GET /api/v1/dashboard` | Consultar consentimiento, fechas, preferencias y estimación. | `200` con el panel en JSON. |
| `POST /api/v1/consent` | Confirmar el consentimiento con `accepted: true`. | `204`. |
| `POST /api/v1/cycles` | Registrar `start_date` y, de forma opcional, `usual_length`. | `201` con el registro. |
| `PUT /api/v1/cycles/{cycle_id}` | Cambiar `start_date` de un registro propio. | `200` con el registro actualizado. |
| `DELETE /api/v1/cycles/{cycle_id}` | Borrar el registro propio indicado. | `204`. |
| `PUT /api/v1/preferences` | Guardar `usual_length` e `irregular`. | `204`. |
| `DELETE /api/v1/history` | Borrar historial, preferencias y estimaciones. | `204`. |
| `DELETE /api/v1/account` | Borrar datos y solicitar la eliminación de la identidad. | `202` con estado `deletion_pending`. |

## Operación y diagnóstico

Usa `docker compose down` para detener el entorno y conservar los datos. Para reanudarlo con la configuración actual, ejecuta `docker compose up -d --wait`. Para volver al acceso exclusivo desde la laptop, repite la preparación con `--local` y ejecuta el arranque. Conserva `.env` y `.local` en tu laptop, porque contienen credenciales y material del certificado.

```sh
docker compose ps -a
docker compose port gateway 8443
docker compose logs --tail 60 gateway keycloak api worker
```

| Síntoma | Qué revisar |
| --- | --- |
| La dirección no abre en la laptop | Confirma que `gateway` esté en ejecución y que el puerto publicado coincida con el de tu dirección. En el arranque, `identity-setup` puede aparecer como terminado con código `0`. |
| Chrome indica que la conexión no es privada | Verifica que abriste la dirección generada por Ritmo y que el navegador o sistema confíe en el certificado `ritmo-ca.crt` de esa misma instalación. |
| Abre en la laptop, pero el celular se queda cargando | Confirma que el puerto publicado muestre la IPv4 de la Wi-Fi de la laptop. Usa la misma dirección en ambos dispositivos y comprueba que la red permita comunicación entre ellos. |
| Sigue apareciendo el recálculo en curso | Revisa el estado de `worker`, `rabbitmq` y `postgres`. Si persiste, consulta los logs del worker. |
| Aparece «Ya registraste esa fecha» | Busca esa fecha en **Historial** y edita el registro existente. |

### Verificación del entorno

Desde la raíz del repositorio, ejecuta estos comandos para probar el cálculo con Python. La integración requiere el entorno en ejecución y usa cuentas ficticias.

```sh
cd backend
python -m unittest discover -s tests -v
cd ..
python -m pip install -r backend/requirements.txt
python scripts/integration.py
```

Ejecuta la integración con el origen `https://localhost:8443` o define `APP_ORIGIN` con la dirección HTTPS activa si usas otra IP o puerto. GitHub Actions ejecuta la integración en localhost y tras cambiar el origen a una IP privada. [Pruebas del cálculo](../backend/tests/) · [Flujo de CI](../.github/workflows/ci.yml)
