#!/bin/sh
# Create local HTTPS material for Compose when missing.
# openssl.cnf stays in git; localhost.crt / localhost.key do not.
set -eu

CERT_DIR="${CERT_DIR:-/certs}"
cd "$CERT_DIR"

if [ ! -f openssl.cnf ]; then
  echo "error: openssl.cnf not found in ${CERT_DIR}" >&2
  exit 1
fi

if [ -f localhost.crt ] && [ -f localhost.key ]; then
  echo "TLS certs already present in ${CERT_DIR}."
  exit 0
fi

openssl req -x509 -nodes -newkey rsa:2048 \
  -keyout localhost.key \
  -out localhost.crt \
  -days 825 \
  -config openssl.cnf

echo "Generated localhost TLS certs in ${CERT_DIR}."