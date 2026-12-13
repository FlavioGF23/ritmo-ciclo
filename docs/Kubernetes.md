# Ritmo en Kubernetes

Este despliegue usa kind para ejecutar un clúster local con Docker. Incluye el frontend, Kong, FastAPI, el worker, Keycloak, PostgreSQL y RabbitMQ. El entorno de Kubernetes usa sus propios datos. Las cuentas creadas con Docker Compose se pueden seguir usando en ese despliegue, en el puerto habitual `8443`.

## Arranque en Windows

1. Inicia Docker Desktop con contenedores de Linux. Instala Python 3.10 o posterior, `kind` y un `kubectl` compatible con la versión del clúster. El flujo de GitHub Actions usa kind 0.31 y kubectl 1.35. [Instalar kind](https://kind.sigs.k8s.io/docs/user/quick-start/#installation) · [Instalar kubectl en Windows](https://kubernetes.io/docs/tasks/tools/install-kubectl-windows/)
2. Abre PowerShell en la carpeta del repositorio y crea el clúster. Ejecuta `kind create cluster` una vez. En despliegues posteriores, basta con volver a ejecutar el script.

   ```powershell
   kind create cluster --name ritmo --wait 120s
   py -3 scripts/deploy-kubernetes.py
   ```

   En macOS y Linux, usa `python3` en lugar de `py -3`. El script compila las imágenes y las carga en el clúster. Espera a PostgreSQL y RabbitMQ, inicia Keycloak y ejecuta el Job que configura el inicio de sesión. Luego arranca el resto de Ritmo.
3. En Windows, importa el certificado público de esta instalación desde la carpeta del repositorio. Confirma el cuadro de confianza que muestre Windows.

   ```powershell
   certutil -user -addstore Root ".local\kubernetes\ca\ritmo-ca.crt"
   ```

   En macOS o Linux, importa el mismo certificado público en el almacén de confianza del sistema o navegador. Conserva `.local/kubernetes` en tu laptop para reutilizar las credenciales y el certificado. El script guarda los valores sensibles y la clave de Kong como Secrets en el clúster.
4. Ejecuta este comando y deja abierta la terminal. En el navegador, abre **`https://localhost:9443`**.

   ```powershell
   kubectl --context kind-ritmo -n ritmo port-forward svc/gateway 9443:8443
   ```

## Acceso desde Android por Wi-Fi

1. Conecta el teléfono y la laptop a la misma red Wi-Fi privada. En Windows, ejecuta `ipconfig` y copia la IPv4 del adaptador **Wi-Fi**. Si tenías otro `port-forward` de Ritmo en `9443`, detenlo con **Ctrl+C**.
2. Desde el repositorio, ejecuta lo siguiente con la dirección actual de la laptop.

   ```powershell
   $ip = Read-Host "IPv4 del Wi-Fi de la laptop"
   py -3 scripts/deploy-kubernetes.py --lan $ip
   kubectl --context kind-ritmo -n ritmo port-forward --address $ip svc/gateway 9443:8443
   ```

3. En Android, importa **`ritmo-ca.crt` de `.local/kubernetes/ca`** desde **Ajustes → Instalar un certificado → Certificado de CA**. Abre en Chrome la dirección HTTPS de la laptop, por ejemplo `https://192.168.1.25:9443`. Usa la misma dirección al abrir Ritmo en la laptop.

Si la dirección abre en la laptop y el celular queda esperando, comprueba si el firewall de Windows permite TCP `9443` en la red privada y si el Wi-Fi permite el tráfico entre los dos dispositivos. Si cambia la IP, vuelve a ejecutar el paso 2. El certificado de CA se puede reutilizar mientras conserves `.local/kubernetes/ca`.

## Qué administra Kubernetes

| Recurso | Función en Ritmo |
| --- | --- |
| Deployments | Ejecutan frontend, Kong, FastAPI, worker y Keycloak. Kubernetes crea un nuevo Pod si uno falla o se elimina. |
| Services | Dan direcciones internas estables como `api` y `keycloak`. El navegador llega a Kong por el puerto HTTPS reenviado. |
| StatefulSets y PVC | PostgreSQL y RabbitMQ tienen identidad estable y volúmenes que conservan sus datos al recrear un Pod. |
| Job | Configura el origen permitido por Keycloak y los permisos del proceso de borrado de cuentas. |
| ConfigMaps y Secrets | Cargan los archivos de configuración, las credenciales y el par TLS que usa Kong. |

## Verificar y escalar

```powershell
kubectl --context kind-ritmo -n ritmo get pods,svc,pvc,jobs
kubectl --context kind-ritmo -n ritmo logs deployment/gateway --tail=60
kubectl --context kind-ritmo -n ritmo logs job/identity-setup --tail=60
kubectl --context kind-ritmo -n ritmo scale deployment/api deployment/worker --replicas=2
kubectl --context kind-ritmo -n ritmo get deployments
```

Al escalar, FastAPI recibe tráfico a través de su Service y los workers comparten la cola de RabbitMQ. Comprueba que `READY` indique `2/2` en ambos Deployments. Este perfil académico tiene una instancia de PostgreSQL y una de RabbitMQ. Volver a ejecutar el script conserva sus volúmenes. Eliminar el clúster de kind borra los datos guardados en él.

Prometheus se instala con el mismo despliegue. Para revisarlo desde la laptop, abre un reenvío local a su Service. [Comandos y consultas de monitoreo](Prometheus.md)

GitHub Actions despliega el mismo entorno y verifica el certificado HTTPS, el registro y login con Keycloak, la API, el aislamiento entre cuentas, el recálculo, el borrado y la recolección de métricas. [Flujo de verificación](../.github/workflows/ci.yml)
