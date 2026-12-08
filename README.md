# Subtitler

Transcription et sous-titrage de vidéos `.mp4` / audios `.wav`, 100 % en
interne. Sortie au choix : vidéo sous-titrée (incrustée), vidéo + piste de
sous-titres, fichier `.srt` ou texte brut. Code dans [`Projet/`](Projet/).

## Avancement par rapport au cahier des charges

Référence : [`Projet Fil rouge.pdf`](Projet/Projet%20Fil%20rouge.pdf).
Avancement global estimé : **~75 %** — le pipeline applicatif (API, traitement,
interface, stats), l'identification du locuteur, le dimensionnement de
performance et les nouvelles demandes fonctionnelles (marquées 🆕) sont
couverts, ainsi que la conteneurisation (Docker, GPU) et la CI ; il reste la
séparation en services demandée par le professeur (FastAPI léger, services IA
et worker, stockage des vidéos), le déploiement
effectif sur un serveur cloud et la mesure de performance sur GPU cloud.

### Besoins fonctionnels obligatoires — Administrateur (100 %)

| Besoin | Avancement | Détail |
|---|---|---|
| Installer via la documentation | 100 % | Section [Installation](#installation-python) ci-dessous |
| Arrêter la solution | 100 % | `Ctrl+C` |
| Relancer après arrêt/crash | 100 % | Avec Docker, `restart: unless-stopped` relance le conteneur après un crash ou un redémarrage de la machine ; les traitements interrompus reprennent automatiquement |
| Statistiques d'usage (temps moyen, nb inférences par type, contenu des réponses, non terminés/échoués par type) | 100 % | `GET /api/stats` + page `admin.html` : tous les indicateurs demandés sont présents |
| 🆕 Identification des utilisateurs (comptes, connexion) | 100 % | Comptes + connexion (voir [Fonctionnalités](#fonctionnalités)) : chacun ne voit que ses traitements, statistiques réservées à l'administrateur ; page « Mon compte » (changement du mot de passe) ; gestion des comptes depuis la page admin (création, réinitialisation du mot de passe, droits admin, désactivation) ; connexion bloquée 15 min après 5 échecs |
| 🆕 Garder une copie interne des fichiers et résultats | 100 % | Tout est conservé dans `data/` : la suppression côté utilisateur ne fait que masquer (voir [Fonctionnalités](#fonctionnalités)) ; l'administrateur voit tous les traitements, y compris retirés, avec le consentement de chacun |
| 🆕 Conservation des données 6 mois maximum | 100 % | Purge automatique au démarrage puis toutes les heures : fichiers, résultats et ligne en base des traitements terminés de plus de 183 jours ; bouton « Purger maintenant » sur la page admin (voir [Fonctionnalités](#fonctionnalités)) |

### Besoins fonctionnels obligatoires — Utilisateur / Data scientist (~99 %)

| Besoin | Avancement | Détail |
|---|---|---|
| Upload vidéo `.mp4` | 100 % | |
| Upload audio `.wav` | 100 % | |
| Choix du type de résultat selon le tableau du besoin | 100 % | Règles appliquées strictement (`ALLOWED_OUTPUTS`) |
| Lancer le traitement puis télécharger le résultat | 100 % | |
| Ajouter un nouveau modèle de transcription | 100 % | Mécanisme d'extension `register()` documenté (nom affiché, description et langues gérées) |
| Faire évoluer la transcription avec l'identification du speaker | 90 % | Implémenté (voir [Fonctionnalités](#fonctionnalités)) ; reste à valider en conditions réelles (jeton Hugging Face requis, non testé sur GPU faute de matériel ici) |
| 🆕 Choix du modèle dans une pop-up + choix de la langue | 100 % | Pop-up « Langue et modèle » : langue parlée (10 langues ou détection automatique), puis modèle parmi ceux qui la gèrent ; la langue est enregistrée avec le traitement |
| 🆕 Plusieurs modèles avec des noms explicites | 100 % | « Rapide », « Équilibré », « Précis », chacun avec une description ; variantes anglaises (`.en`) et multilingues choisies automatiquement selon la langue |
| 🆕 Pagination de l'historique | 100 % | Nombre de traitements par page au choix dans un menu déroulant (5, 10, 50 ou 100, 5 par défaut, mémorisé dans le navigateur), aussi sur la page d'administration, boutons « Précédent » / « Suivant » et compteur « Page 1 / 3 · 25 traitements » ; l'API renvoie le total dans l'en-tête `X-Total-Count` |
| 🆕 Bouton supprimer un téléchargement (masqué pour l'utilisateur seulement) + bouton « tout supprimer » | 100 % | Boutons « Supprimer » et « Tout supprimer » : le traitement disparaît de l'historique de l'utilisateur, les fichiers restent sauvegardés jusqu'à la purge des 6 mois |
| 🆕 Bouton annuler un traitement en attente ou en cours | 100 % | La place se libère aussitôt dans la limite par utilisateur ; une transcription déjà lancée finit son étape avant de s'arrêter |
| 🆕 Case de consentement : conservation de la vidéo à des fins d'analyse et de correction | 100 % | Case facultative à l'envoi (le traitement a lieu dans tous les cas) ; consentement et date enregistrés avec le traitement et visibles par l'administrateur |
| 🆕 Privilégier VLC pour la lecture | 100 % | Recommandé dans l'interface (choix « Vidéo + piste » et sous chaque résultat de ce type, avec lien de téléchargement et marche à suivre) |

### Besoins fonctionnels facultatifs (~35 %)

| Besoin | Avancement | Détail |
|---|---|---|
| Consulter le résultat sur l'interface sans le télécharger | 100 % | Bouton « Aperçu » |
| Interfacer la solution au service de traduction | 0 % | Non traité |
| Autre besoin jugé pertinent | — | Non applicable / non défini avec le client |

### Performance & infrastructure (~70 %)

| Besoin | Avancement | Détail |
|---|---|---|
| Traitement plus rapide que la durée de l'échantillon | 70 % | Démontré sur un seul cas mesuré (voir [Performance et coût](#performance-et-coût)), pas sur l'ensemble des modèles/formats |
| Tenue de la performance jusqu'à 10 utilisateurs en parallèle | 50 % | Architecture de parallélisme prouvée par `tests/test_concurrency.py` et mesurable en conditions réelles avec `scripts/load_test.py` ; pas encore mesuré sur GPU réel à 10 utilisateurs faute de matériel disponible ici |
| Estimation de l'infrastructure nécessaire | 70 % | Dimensionnement chiffré rédigé (techno d'inférence + techno d'infra + ordre de grandeur de coût) ; à affiner avec une vraie mesure `load_test.py` sur l'offre cloud retenue |
| Coût d'infra ≤ 10 000 €/an | 70 % | Estimé largement sous le budget avec une architecture GPU à la demande ; estimation, pas une facture réelle |
| 🆕 Traitements vidéo en parallèle, max 5 demandes simultanées par utilisateur | 100 % | Traitements en parallèle via `SUBTITLER_WORKERS` ; au-delà de 5 traitements en attente ou en cours, un nouvel envoi est refusé (HTTP 429, message explicite) jusqu'à ce qu'un se termine |

### Qualité du code (~45 %)

| Critère | Avancement | Détail |
|---|---|---|
| Testé | 80 % | Tests API, store, sous-titres et diarization (Whisper mocké) + preuve structurelle de parallélisme (`test_concurrency.py`) ; pas de test de charge GPU réel |
| Maintenable | 90 % | Architecture modulaire `api/` `jobs/` `transcription/` `web/` |
| Évolutif | 90 % | Registre de modèles extensible ; CI GitHub Actions (tests + image Docker) à chaque push |
| 🆕 FastAPI réservé aux traitements légers (pas les vidéos) | 0 % | FastAPI reçoit, découpe et transcrit les vidéos ; cible : comptes, création de traitements, historique, liens de téléchargement uniquement |
| 🆕 Pas de compression (ffmpeg) dans FastAPI | 0 % | ffmpeg (extraction audio, incrustation) est lancé par le worker, qui tourne dans le processus FastAPI ; à déplacer dans le service worker |
| 🆕 Pas de modèle d'IA dans FastAPI | 0 % | Whisper est chargé dans le processus FastAPI ; à déplacer dans un service IA dédié (seul à utiliser le GPU) |

### Industrialisation cloud (~55 %)

| Besoin | Avancement | Détail |
|---|---|---|
| Conteneurisation (Docker) | 100 % | `Dockerfile` (GPU CUDA ou CPU), `compose.yaml` avec GPU, volumes et relance automatique ; testé de bout en bout dans le conteneur, sur CPU et sur GPU (voir [Docker](#docker)) |
| Déploiement cloud effectif (IaC, VM/K8s) | 60 % | Configuration de production prête et testée en local : HTTPS automatique (Caddy), cookies sécurisés, marche à suivre sur une VM GPU (voir [Déploiement](#déploiement-vm-gpu)) ; reste à la déployer sur un vrai serveur (compte cloud nécessaire), pas d'IaC (Terraform) |
| CI/CD | 80 % | CI GitHub Actions (`.github/workflows/ci.yml`) : tests + construction et démarrage de l'image Docker à chaque push ; pas de déploiement automatique (CD) |
| 🆕 Au moins deux services en plus de FastAPI : IA et worker | 0 % | Un seul conteneur applicatif ; cible : `api` (FastAPI) + `worker` (file de traitements, ffmpeg) + `ia` (Whisper, `POST /transcribe`), reliés par une file (Redis) |
| 🆕 Stocker les vidéos : définir comment et où | 30 % | Aujourd'hui sur disque local (`data/jobs/<id>/`, volume Docker `subtitler-data`), la vidéo transite par FastAPI ; à faire : stockage objet (MinIO, compatible S3) avec envoi direct depuis le navigateur (URL présignée), choix justifié dans la documentation |

## Installation (Python)

Prérequis : Python 3.11+, [ffmpeg](https://ffmpeg.org/) dans le `PATH` (`winget install ffmpeg`), idéalement un GPU NVIDIA.

```powershell
cd Projet
python -m venv .venv
.venv\Scripts\Activate.ps1                     # Linux/macOS : source .venv/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cu130   # CPU : .../whl/cpu
pip install -r requirements-dev.txt
Copy-Item .env.example .env                    # puis définir le compte admin
python -m subtitler
```

- Interface : <http://127.0.0.1:8000> · Admin : `/admin.html` · Doc API : `/docs`
- `Ctrl+C` pour arrêter. Le modèle Whisper est téléchargé au premier usage.

### Compte administrateur et `.env`

Le compte admin est créé au démarrage à partir de `Projet/.env` (lu en local
**et** par Docker Compose ; une variable du terminal reste prioritaire) :

```env
SUBTITLER_ADMIN_USERNAME=admin
SUBTITLER_ADMIN_PASSWORD=MonMotDePasse123   # 8 caractères minimum
```

- Se connecter avec « Se connecter » (pas « Créer un compte »).
- Le mot de passe ne sert qu'à la **création** : ensuite, le changer depuis « Mon compte ».
- Local (`Projet/data/subtitler.db`) et Docker (volume `subtitler-data`) ont **deux bases distinctes**.

### Variables (`.env` ou environnement)

| Variable | Défaut | Rôle |
|---|---|---|
| `SUBTITLER_HOST` / `SUBTITLER_PORT` | `127.0.0.1` / `8000` | Écoute (`0.0.0.0` pour le réseau) |
| `SUBTITLER_DATA_DIR` | `data` | Fichiers, résultats, base SQLite |
| `SUBTITLER_DEFAULT_MODEL` | `whisper-medium.en` | Modèle par défaut |
| `SUBTITLER_DEFAULT_LANGUAGE` | `en` | Langue par défaut (`fr`, `en`... ou `auto`) |
| `SUBTITLER_DEVICE` | `cuda:0` | `cpu` pour forcer le CPU |
| `SUBTITLER_WORKERS` | `2` | Traitements simultanés (~1,5 Go GPU chacun) |
| `SUBTITLER_MAX_UPLOAD_MB` | `500` | Taille maximale d'un fichier |
| `SUBTITLER_MAX_JOBS_PER_USER` | `5` | Traitements en attente/en cours par utilisateur |
| `SUBTITLER_RETENTION_DAYS` | `183` | Conservation des données (6 mois) |
| `SUBTITLER_ADMIN_USERNAME` / `_PASSWORD` | — | Compte admin créé au démarrage |
| `SUBTITLER_ALLOW_SIGNUP` | `true` | Création de compte depuis l'interface |
| `SUBTITLER_SESSION_DAYS` | `7` | Durée d'une session |
| `SUBTITLER_SECURE_COOKIES` | `false` | `true` derrière HTTPS |
| `SUBTITLER_LOGIN_MAX_ATTEMPTS` / `_LOCKOUT_MINUTES` | `5` / `15` | Blocage après échecs de connexion |
| `SUBTITLER_ENABLE_SPEAKERS` | `false` | Identification du locuteur |
| `SUBTITLER_DIARIZATION_MODEL` | `pyannote/speaker-diarization-3.1` | Modèle de diarization |
| `SUBTITLER_HF_TOKEN` | — | Jeton Hugging Face (diarization) |

## Docker

Prérequis : Docker + Compose ; pour le GPU, pilote NVIDIA + NVIDIA Container
Toolkit (inclus dans Docker Desktop/WSL 2). Depuis `Projet/` :

| Commande | Effet |
|---|---|
| `Copy-Item .env.example .env` | Crée la configuration (une fois) |
| `docker compose up -d --build` | Construit et lance (GPU) |
| `docker compose -f compose.yaml -f compose.cpu.yaml up -d --build` | Idem sans GPU |
| `docker compose up -d` | Recrée le conteneur après modification du `.env` |
| `docker compose stop` / `start` | Pause / reprise |
| `docker compose down` | Supprime le conteneur, **garde** les données |
| `docker compose down -v` | Supprime aussi les volumes : **données perdues** |
| `docker compose ps` / `logs -f` | État / logs en direct |
| `docker images subtitler` / `docker volume ls` | Images / volumes |
| `docker stats` / `docker system df` | Consommation / espace disque |
| `docker image rm subtitler:latest subtitler:ci` | Supprime les images du projet |
| `docker builder prune` | Vide le cache de construction |

Purger **tout Docker sur la machine** (tous projets, irréversible) :

```powershell
docker stop $(docker ps -q)
docker system prune -a             # garde les volumes (données)
docker system prune -a --volumes   # supprime aussi les volumes
```

Fichiers : `Dockerfile` (Python 3.12 + ffmpeg + PyTorch CUDA ou CPU, non-root,
healthcheck), `compose.yaml` (GPU, volumes, relance auto), `compose.cpu.yaml`,
`compose.prod.yaml` (HTTPS Caddy), `.env.example`. Vérifié : extrait de 15 s
traité en 6 s sur GPU (RTX 5070), 66 s sur CPU.

## CI

`.github/workflows/ci.yml`, à chaque push sur `main` touchant `Projet/` :
`pytest` (sans GPU), puis construction de l'image Docker CPU et vérification
qu'elle répond. Résultat dans l'onglet **Actions**.

## Déploiement (VM GPU)

```bash
# VM Ubuntu + GPU NVIDIA, pilote + Docker + NVIDIA Container Toolkit, ports 80/443 ouverts
git clone https://github.com/Murcielago08/IA_dans_le_cloud.git
cd IA_dans_le_cloud/Projet
cp .env.example .env    # mot de passe admin solide
DOMAIN=subtitler.mon-domaine.fr docker compose -f compose.yaml -f compose.prod.yaml up -d --build
```

Caddy gère le certificat HTTPS (Let's Encrypt) et la redirection HTTP → HTTPS ;
l'application n'est plus exposée directement. Mise à jour : `git pull` puis la
même commande. Testé en local (`DOMAIN=localhost`), pas encore sur un vrai serveur.

## API

| Route | Accès | Rôle |
|---|---|---|
| `POST /api/auth/register` · `login` · `logout` | public | Compte, session (cookie + `token`) |
| `GET /api/auth/me` | connecté | Utilisateur connecté |
| `POST /api/auth/password` | connecté | Change son mot de passe |
| `POST /api/jobs` | connecté | Envoi (`file`, `output_kind`, options `model`, `language`, `consent`) |
| `GET /api/jobs` | connecté | Historique (`limit`/`offset`, total dans `X-Total-Count` ; `?all=true` admin) |
| `GET /api/jobs/{id}` · `/result` · `/subtitles.vtt` | propriétaire | État, résultat, WebVTT |
| `POST /api/jobs/{id}/cancel` | propriétaire | Annule |
| `DELETE /api/jobs/{id}` · `DELETE /api/jobs` | propriétaire | Retire de l'historique (fichiers gardés) |
| `GET /api/stats` | admin | Statistiques |
| `GET` · `POST /api/admin/users` | admin | Liste / crée des comptes |
| `PATCH /api/admin/users/{id}` | admin | `is_admin`, `is_active` |
| `POST /api/admin/users/{id}/password` | admin | Réinitialise le mot de passe |
| `POST /api/admin/purge` | admin | Purge immédiate des données expirées |
| `GET /api/info` · `/api/health` | public | Modèles et formats · santé |

`output_kind` : `video_embedded`, `video_track`, `subtitles`, `text`.

```bash
TOKEN=$(curl -s -H "Content-Type: application/json" -d '{"username":"alice","password":"mot-de-passe"}' \
  http://127.0.0.1:8000/api/auth/login | python -c "import json,sys; print(json.load(sys.stdin)['token'])")
curl -H "Authorization: Bearer $TOKEN" -F file=@poc/input.mp4 -F output_kind=subtitles http://127.0.0.1:8000/api/jobs
```

## Architecture

```
subtitler/
├── api/            FastAPI + interface web
├── jobs/           modèle, SQLite, file d'attente, purge
├── transcription/  modèles (interface, Whisper, diarization)
├── media.py        ffmpeg/ffprobe
├── subtitles.py    SRT, WebVTT, texte
├── users.py        comptes, sessions, anti-bruteforce
└── web/            HTML/CSS/JS (sans build)
```

Un envoi est enregistré puis mis en file ; un worker extrait l'audio,
transcrit et génère le résultat. `SUBTITLER_WORKERS` traitements tournent en
parallèle (un exemplaire du modèle chacun) ; la file sert les utilisateurs à
tour de rôle, un traitement actif par utilisateur.

Ajouter un modèle :

```python
from subtitler.transcription import Segment, Transcriber, register

class MonModele(Transcriber):
    def transcribe(self, audio_path, language=None):
        return [Segment(start=0.0, end=1.5, text="Bonjour")]

register("mon-modele", lambda settings: MonModele(),
         label="Expérimental", description="Mon modèle maison.", languages=("fr",))
```

Les titres et descriptions des modèles existants sont dans
`subtitler/transcription/registry.py`.

## Fonctionnalités

- **Modèles** : Rapide (`whisper-small`), Équilibré (`whisper-medium`),
  Précis (`whisper-large-v3-turbo`) ; variantes `.en` pour l'anglais. Langue
  au choix (10 langues ou détection automatique).
- **Comptes** : mots de passe hachés (scrypt), cookie `HttpOnly`/`SameSite`,
  jeton Bearer pour les scripts. Chacun ne voit que ses traitements.
  « Mon compte » pour changer son mot de passe ; la page admin crée,
  réinitialise, désactive les comptes et donne les droits admin. Connexion
  bloquée 15 min après 5 échecs (par IP + identifiant).
- **Limite** : 5 traitements en attente/en cours par utilisateur (HTTP 429 au-delà).
- **Annulation** : immédiate en attente ; en cours, prise en compte entre deux étapes.
- **Historique** : « Supprimer » masque pour l'utilisateur, les fichiers
  restent jusqu'à la purge ; l'admin voit tout.
- **Consentement** : case facultative (conservation pour analyse et
  correction), enregistrée avec sa date.
- **Conservation** : purge à 6 mois au démarrage puis toutes les heures, ou
  bouton « Purger maintenant ».
- **VLC** recommandé pour « Vidéo + piste » (Sous-titres → Piste 1).
- **Locuteurs** (option) : `pyannote.audio`, préfixe `[SPEAKER_XX]`.

## Performance et coût

- Mesuré : RTX 3060 Laptop, `whisper-medium.en`, vidéo de 2 min 29 s
  traitée en 41 s (28 % de la durée).
- Test de charge, serveur lancé : `python scripts/load_test.py poc/input.mp4 --concurrency 10`
- Pistes : `faster-whisper` (3-4x plus rapide, moins de mémoire) ; GPU à la
  demande plutôt qu'une VM 24 h/24 (≈ 8 760 €/an) : ≈ 150 à 300 h/an à
  0,50-1 €/h, soit **≈ 150 à 300 €/an**, loin des 10 000 €/an.
- **Fournisseur conseillé : OVHcloud** (alternative Scaleway) : souveraineté
  (pas de Cloud Act), GPU facturés à la seconde, stockage objet S3 pour les
  vidéos. Cible : `api` sur petite instance, `worker` sur CPU, `ia` sur GPU à
  la demande, vidéos sur Object Storage. Tarifs à relever sur
  [la page des prix](https://www.ovhcloud.com/fr/public-cloud/prices/).

## Tests

```powershell
.venv\Scripts\Activate.ps1
pytest                                  # tous les tests (~15 s, sans GPU)
pytest -v                               # détail
pytest -x                               # stop au premier échec
pytest Projet/tests/test_auth.py        # un fichier
pytest -k cancel                        # par nom
```

Sans environnement activé : `.venv\Scripts\python -m pytest`. Whisper est
remplacé par un faux modèle ; des tests `skipped` = ffmpeg absent. Le test de
charge (`scripts/load_test.py`) n'est pas lancé par `pytest`.
