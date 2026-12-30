#!/usr/bin/env bash
# Installe ou met à jour FireSight sur un serveur Ubuntu 24.04 (Huawei Cloud ECS).
#   sudo bash scripts/installer_ecs.sh
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Lancez ce script avec sudo."; exit 1; }
DOSSIER=$(cd "$(dirname "$0")/.." && pwd)
cd "$DOSSIER"

echo "== 1/5 Outils du système"
apt-get update -q
apt-get install -y -q git python3-venv libgl1 libglib2.0-0t64 libgomp1 curl

echo "== 2/5 Outils Python (plusieurs minutes)"
[ -d venv ] || python3 -m venv venv
# PyTorch sans carte graphique : beaucoup plus léger.
venv/bin/pip install -q torch torchvision --index-url https://download.pytorch.org/whl/cpu
venv/bin/pip install -q -r requirements.txt
venv/bin/pip install -q esdk-obs-python || echo "Attention : outil OBS non installé, l'app marchera sans stockage."
venv/bin/pip check

echo "== 3/5 Utilisateur sans droits d'administrateur"
id firesight >/dev/null 2>&1 || useradd --system --create-home firesight
chown -R firesight:firesight "$DOSSIER"

echo "== 4/5 Tests"
sudo -u firesight -H venv/bin/python -m pytest tests app -q -p no:cacheprovider

echo "== 5/5 Service qui redémarre tout seul"
# Le fichier /etc/firesight.env (clés OBS) est facultatif.
cat > /etc/systemd/system/firesight.service <<FIN
[Unit]
Description=FireSight
After=network-online.target

[Service]
User=firesight
WorkingDirectory=$DOSSIER
EnvironmentFile=-/etc/firesight.env
ExecStart=$DOSSIER/venv/bin/streamlit run app/app.py --server.address 0.0.0.0 --server.port 7860 --server.headless true
Restart=always

[Install]
WantedBy=multi-user.target
FIN
systemctl daemon-reload
systemctl enable -q firesight
systemctl restart firesight
for _ in $(seq 30); do
  if [ "$(curl -s http://localhost:7860/_stcore/health)" = ok ]; then
    echo "FireSight fonctionne. Ouvrez http://ADRESSE_IP_PUBLIQUE:7860"
    exit 0
  fi
  sleep 2
done
echo "L'app ne répond pas. Regardez : journalctl -u firesight -n 50"
exit 1
