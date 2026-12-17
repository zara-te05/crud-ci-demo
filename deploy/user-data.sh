#!/bin/bash
# User data para EC2 (Amazon Linux 2023).
# Deja la instancia revisando S3 cada minuto: si hay un build nuevo en
# s3://$S3_BUCKET/$S3_PREFIX/ lo instala y reinicia la API.
# Requisitos: rol de instancia con ec2-s3-read-policy.json y puerto 8000 abierto.
set -euxo pipefail

S3_BUCKET="narvalla-demos"
S3_PREFIX="crud-ci-demo/latest"
AWS_REGION="us-east-2"
APP_DIR="/opt/crud-api"
APP_USER="ec2-user"

# Python 3.11 (el python3 por defecto de AL2023 es 3.9 y la app pide >=3.10)
dnf install -y python3.11

mkdir -p "$APP_DIR"/{data,dist}
python3.11 -m venv "$APP_DIR/venv"
chown -R "$APP_USER:$APP_USER" "$APP_DIR/data"

# ---------- Script que sincroniza desde S3 ----------
cat > "$APP_DIR/pull.sh" <<EOF
#!/bin/bash
set -euo pipefail
export AWS_DEFAULT_REGION="$AWS_REGION"

changes=\$(aws s3 sync "s3://$S3_BUCKET/$S3_PREFIX/" "$APP_DIR/dist/" \\
  --delete --exclude "*" --include "*.whl" --no-progress)

# Nada nuevo y la API ya corre: no hacer nada
if [ -z "\$changes" ] && systemctl is-active --quiet crud-api; then
  exit 0
fi

whl=\$(ls -t "$APP_DIR"/dist/*.whl | head -n1)
"$APP_DIR/venv/bin/pip" install --quiet "\$whl"                               # dependencias
"$APP_DIR/venv/bin/pip" install --quiet --force-reinstall --no-deps "\$whl"   # misma versión, código nuevo
systemctl restart crud-api
echo "Desplegado \$(basename "\$whl")"
EOF
chmod +x "$APP_DIR/pull.sh"

# ---------- Servicio de la API ----------
cat > /etc/systemd/system/crud-api.service <<EOF
[Unit]
Description=crud-ci-demo API (FastAPI)
After=network-online.target
Wants=network-online.target

[Service]
User=$APP_USER
WorkingDirectory=$APP_DIR
Environment=HOST=0.0.0.0
Environment=PORT=8000
Environment=CRUD_DB_PATH=$APP_DIR/data/tasks.db
ExecStart=$APP_DIR/venv/bin/crud-api
Restart=on-failure
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

# ---------- Sincronización periódica ----------
cat > /etc/systemd/system/crud-api-pull.service <<EOF
[Unit]
Description=Sincroniza crud-api desde S3
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
ExecStart=$APP_DIR/pull.sh
EOF

cat > /etc/systemd/system/crud-api-pull.timer <<EOF
[Unit]
Description=Revisa S3 cada minuto por un build nuevo de crud-api

[Timer]
OnBootSec=30s
OnUnitActiveSec=60s

[Install]
WantedBy=timers.target
EOF

systemctl daemon-reload
systemctl enable crud-api
systemctl enable --now crud-api-pull.timer

# Primer despliegue inmediato
"$APP_DIR/pull.sh"
