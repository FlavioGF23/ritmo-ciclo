#!/bin/sh
set -eu
cd "${RITMO_SETUP_DIR:-$(dirname "$0")/..}"
umask 077

setting() {
  if [ -f .env ]; then
    sed -n "s/^$1=//p" .env | tail -n 1
  fi
}

private_ipv4() {
  printf '%s\n' "$1" | awk -F. '
    NF != 4 {exit 1}
    {
      for (i = 1; i <= 4; i++)
        if ($i !~ /^(0|[1-9][0-9]?[0-9]?)$/ || $i > 255) exit 1
      if ($1 == 10 || ($1 == 172 && $2 >= 16 && $2 <= 31) || ($1 == 192 && $2 == 168)) exit 0
      exit 1
    }'
}

saved_bind=$(setting HTTPS_BIND_ADDRESS)
bind_address=${saved_bind:-127.0.0.1}
case "${1:-}" in
  '') [ "$#" -eq 0 ] || exit 2 ;;
  --local) [ "$#" -eq 1 ] || exit 2; bind_address=127.0.0.1 ;;
  --lan)
    if [ "$#" -ne 2 ] || ! private_ipv4 "$2"; then
      printf '%s\n' "Indica la IPv4 privada de tu laptop. Ejemplo: --lan 192.168.1.50" >&2
      exit 2
    fi
    bind_address=$2
    ;;
  *) printf '%s\n' "Uso: scripts/setup-local.sh [--local | --lan IPv4]" >&2; exit 2 ;;
esac

saved_port=$(setting HTTPS_PORT)
port=${HTTPS_PORT:-${saved_port:-8443}}
case "$port" in ''|0*|*[!0-9]*) printf '%s\n' "HTTPS_PORT debe ser un número." >&2; exit 2 ;; esac
if [ "${#port}" -gt 5 ] || [ "$port" -lt 1024 ] || [ "$port" -gt 65535 ]; then
  printf '%s\n' "HTTPS_PORT debe estar entre 1024 y 65535." >&2
  exit 2
fi

if [ "$bind_address" = 127.0.0.1 ]; then
  host=localhost
  check=-verify_hostname
  san=DNS:localhost,IP:127.0.0.1
else
  if ! private_ipv4 "$bind_address"; then
    printf '%s\n' "HTTPS_BIND_ADDRESS debe ser una IPv4 privada. Usa --local para restaurar el acceso local." >&2
    exit 2
  fi
  host=$bind_address
  check=-verify_ip
  san="IP:$host"
fi

local_dir=${RITMO_LOCAL_DIR:-.local}
mkdir -p "$local_dir/ca" "$local_dir/tls"
chmod 0755 "$local_dir/tls"
ca=$local_dir/ca/ritmo-ca.crt
ca_key=$local_dir/ca/ritmo-ca.key
cert=$local_dir/tls/cert.pem
key=$local_dir/tls/key.pem
temp=$(mktemp -d "$local_dir/setup.XXXXXX")
trap 'rm -rf "$temp"' EXIT
trap 'exit 1' HUP INT TERM

if [ ! -s "$ca" ] || [ ! -s "$ca_key" ]; then
  openssl req -x509 -newkey rsa:3072 -nodes -sha256 -days 1825 \
    -subj "/CN=Ritmo CA local" -addext "basicConstraints=critical,CA:TRUE,pathlen:0" \
    -addext "keyUsage=critical,keyCertSign,cRLSign" -addext "subjectKeyIdentifier=hash" \
    -keyout "$temp/ca.key" -out "$temp/ca.crt" 2>"$temp/openssl.log" || { cat "$temp/openssl.log" >&2; exit 1; }
  mv "$temp/ca.key" "$ca_key"
  mv "$temp/ca.crt" "$ca"
fi

if [ ! -s "$key" ] || [ ! -s "$cert" ] ||
  ! openssl verify -CAfile "$ca" "$check" "$host" "$cert" >/dev/null 2>&1 ||
  ! openssl x509 -checkend 604800 -noout -in "$cert" >/dev/null 2>&1; then
  cat > "$temp/tls.ext" <<EXT
subjectAltName=$san
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
authorityKeyIdentifier=keyid,issuer
EXT
  openssl req -new -newkey rsa:2048 -nodes -sha256 -subj "/CN=$host" \
    -keyout "$temp/server.key" -out "$temp/server.csr" 2>"$temp/openssl.log" || { cat "$temp/openssl.log" >&2; exit 1; }
  openssl x509 -req -in "$temp/server.csr" -CA "$ca" -CAkey "$ca_key" -CAcreateserial \
    -extfile "$temp/tls.ext" -days 180 -sha256 -out "$temp/server.crt"
  chmod 0644 "$temp/server.key" "$temp/server.crt"
  mv "$temp/server.key" "$key"
  mv "$temp/server.crt" "$cert"
fi

if [ -f .env ]; then
  sed '/^HTTPS_PORT=/d; /^HTTPS_BIND_ADDRESS=/d; /^APP_ORIGIN=/d' .env > "$temp/project.env"
else
  cat > "$temp/project.env" <<ENV
POSTGRES_ADMIN_PASSWORD=$(openssl rand -hex 24)
APP_DB_PASSWORD=$(openssl rand -hex 24)
IDENTITY_DB_PASSWORD=$(openssl rand -hex 24)
RABBIT_PASSWORD=$(openssl rand -hex 24)
KEYCLOAK_ADMIN_PASSWORD=$(openssl rand -hex 24)
KEYCLOAK_CLEANUP_SECRET=$(openssl rand -hex 24)
ENV
fi
cat >> "$temp/project.env" <<ENV
HTTPS_PORT=$port
HTTPS_BIND_ADDRESS=$bind_address
APP_ORIGIN=https://$host:$port
ENV
mv "$temp/project.env" .env

printf '\n%s\n' "Dirección de Ritmo: https://$host:$port" \
  "Certificado público local: $ca" \
  "Arranque: docker compose up --build -d --wait"
