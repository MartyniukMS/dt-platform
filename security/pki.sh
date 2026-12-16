#!/bin/sh
# Навчальний центр сертифікації: корінь, брокер і клієнти (взаємний TLS).
# Запуск з кореня репозиторію: sh security/pki.sh
# Ключі — RSA 2048 у форматі PKCS#8 (такий клієнтський ключ приймає з’єднання Ditto).
set -e
export MSYS_NO_PATHCONV=1   # Git Bash: не перетворювати -subj на шлях
mkdir -p platform/certs && cd platform/certs

key() {      # закритий ключ RSA 2048 у форматі PKCS#8
  openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 \
    -out "$1.key" 2>/dev/null
}

issue() {    # issue <файл> <CN> <розширення>: сертифікат, підписаний CA
  key "$1"
  openssl req -new -key "$1.key" -subj "/O=PZKS lab/CN=$2" -out "$1.csr"
  printf '%s\n' "$3" > ext.cnf
  openssl x509 -req -in "$1.csr" -CA ca.crt -CAkey ca.key \
    -CAcreateserial -sha256 -days 365 -extfile ext.cnf -out "$1.crt"
}

key ca
openssl req -x509 -new -key ca.key -sha256 -days 365 \
  -subj "/O=PZKS lab/CN=dt-lab-ca" -out ca.crt \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"
issue server mosquitto "subjectAltName=DNS:mosquitto,DNS:localhost
extendedKeyUsage=serverAuth"
PRINTERS=$(seq -f 'printer-%g' 1 10)   # printer-1…10: емулятор, Locust, multi_twin.py
for name in $PRINTERS verifier ditto; do
  issue "$name" "$name" "extendedKeyUsage=clientAuth"
done
chmod 644 server.key   # брокер у контейнері працює від іншого користувача
rm -f ./*.csr ext.cnf

# Ключі HMAC пристроїв (32 випадкові байти); наявні не перезаписуються
cd ../.. && mkdir -p security/keys
for name in $PRINTERS; do
  [ -f "security/keys/$name.key" ] || openssl rand -hex 32 > "security/keys/$name.key"
done
