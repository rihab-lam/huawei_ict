# Mettre FireSight sur Huawei Cloud

Ces étapes n'ont pas encore été essayées sur un vrai compte. ECS, l'adresse IP et OBS peuvent être payants : vérifiez le prix ou vos crédits avant de valider.

**Avant de commencer :** le dossier FireSight doit être sur GitHub, car le serveur le télécharge de là.

## 1. Bucket OBS

1. Console Huawei Cloud, **Object Storage Service**, **Create Bucket**.
2. Nom : `argan-guard-demo` (s'il est déjà pris, ajoutez un suffixe). Accès : **Private**.
3. Notez l'**Endpoint** affiché sur la page du bucket.
4. Envoyez dans le bucket : `demo_data/*.json`, `figures/`, la vidéo, `detection/resultats/exemples_selection.jpg`.
5. Créez une clé d'accès (**My Credentials**, **Access Keys**). Gardez-la secrète : jamais dans GitHub ni dans une capture.

## 2. Serveur ECS

- Même région que le bucket.
- Image : **Ubuntu 24.04** (Python 3.12 inclus).
- Taille conseillée : 2 vCPU, 8 Go de mémoire, 40 Go de disque. PyTorch et MindSpore sont lourds.
- Adresse IP publique (EIP) : oui.
- Groupe de sécurité, règles entrantes : TCP **7860** depuis `0.0.0.0/0` ; TCP **22** seulement depuis votre adresse IP.

## 3. Installer l'app

Connectez-vous en SSH, puis lancez ces blocs un par un.

```bash
sudo apt update && sudo apt install -y git python3-venv libgl1 libglib2.0-0t64 libgomp1
```
```bash
sudo git clone https://github.com/rihab-lam/huawei_ict /opt/firesight
cd /opt/firesight && sudo python3 -m venv venv
```
```bash
sudo venv/bin/pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
sudo venv/bin/pip install -r requirements.txt esdk-obs-python
```
```bash
sudo venv/bin/python -m pytest tests app
```

Les tests doivent passer avant de continuer.

## 4. Régler OBS et garder l'app allumée

```bash
sudo nano /etc/firesight.env
```

Écrivez ces quatre lignes avec vos valeurs :

```
OBS_AK=votre_cle
OBS_SK=votre_cle_secrete
OBS_ENDPOINT=adresse_du_bucket
OBS_BUCKET=argan-guard-demo
```

Puis :

```bash
sudo chmod 600 /etc/firesight.env
sudo useradd --system --create-home firesight
sudo tee /etc/systemd/system/firesight.service > /dev/null <<'FIN'
[Unit]
Description=FireSight
After=network-online.target

[Service]
User=firesight
WorkingDirectory=/opt/firesight
EnvironmentFile=/etc/firesight.env
ExecStart=/opt/firesight/venv/bin/streamlit run app/app.py --server.address 0.0.0.0 --server.port 7860 --server.headless true
Restart=always

[Install]
WantedBy=multi-user.target
FIN
sudo systemctl enable --now firesight
```

## 5. Vérifier

```bash
curl http://localhost:7860/_stcore/health
```

La réponse doit être `ok`. Ouvrez ensuite `http://ADRESSE_IP:7860` sur un téléphone, en 4G et non en Wi-Fi. Importez une photo, puis vérifiez qu'elle apparaît dans le dossier `images/` du bucket.

- Le serveur répond « ok » mais pas le téléphone : vérifiez le groupe de sécurité.
- Autre erreur : `sudo journalctl -u firesight -n 50`.

## 6. Captures d'écran à prendre

Cachez les clés, l'adresse e-mail et le numéro de compte.

- [ ] Page de l'ECS : nom, région, état « Running »
- [ ] Groupe de sécurité avec le port 7860
- [ ] Terminal : tests réussis, puis réponse `ok`
- [ ] Bucket OBS avec les fichiers de démonstration
- [ ] Bucket OBS : une photo arrivée dans `images/` depuis l'app
- [ ] Navigateur avec l'adresse IP visible : page Détection
- [ ] Navigateur avec l'adresse IP visible : page Simulation
- [ ] Photo du téléphone qui affiche l'app

## 7. Secours

Filmez d'abord la démo sur votre PC avec `3-script-video.md`. Si le cloud ne marche pas à temps, envoyez cette vidéo et n'écrivez pas que l'app est hébergée sur Huawei Cloud.

Après le concours, supprimez l'ECS, son adresse IP et la clé d'accès pour ne plus payer.
