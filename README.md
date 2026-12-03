# AmbuLink ING-06 — Plateforme cloud-native

![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL 16](https://img.shields.io/badge/Database-PostgreSQL%2016-4169E1?logo=postgresql&logoColor=white)
![Docker Compose](https://img.shields.io/badge/Local-Docker%20Compose-2496ED?logo=docker&logoColor=white)

> **ING-06 · AmbuLink** — preuve de concept d'une plateforme cloud-native pour une flotte de plus de 500 ambulances. Ce dépôt répond au test technique: API simple, PostgreSQL, déploiement conteneurisé, stratégie d'exploitation et données exclusivement fictives. Il s'agit d'un registre d'ambulances, pas d'une plateforme de télémétrie ni d'un service médical opérationnel.

## Sommaire

- [Aperçu](#aperçu)
- [Architecture](#architecture)
- [Prise en main](#prise-en-main)
- [API](#api)
- [Sécurité des conteneurs](#sécurité-des-conteneurs)
- [Tests et CI/CD](#tests-et-cicd)
- [Kubernetes](#kubernetes)
- [Sauvegarde et restauration](#sauvegarde-et-restauration)
- [État, validations et limites](#état-validations-et-limites)
- [Structure du dépôt](#structure-du-dépôt)

## Aperçu

| Élément | Implémentation |
|---|---|
| API | Python 3.12, FastAPI, Psycopg 3 |
| Persistance | PostgreSQL 16; cinq ambulances fictives au premier démarrage du volume |
| Développement | Docker Compose, API exposée sur `127.0.0.1`, base non publiée sur l'hôte |
| Tests | Tests d'intégration HTTP dans `tests/`; workflow CI configuré pour les exécuter |
| Déploiement cible | Références Kustomize pour staging et production; aucune infrastructure cloud n'est provisionnée |

Le projet fournit une base reproductible pour évaluer la qualité d'infrastructure et les pratiques d'ingénierie. Les manifests Kubernetes, workflows et guides sont des artefacts du dépôt; leur présence ne signifie pas qu'un cluster ou un déploiement a été exécuté.

## Architecture

### Développement local avec Compose

```mermaid
flowchart LR
  Client[Client local] -->|127.0.0.1:8000| API[FastAPI · Python 3.12]
  subgraph Compose
    API -->|réseau backend privé| DB[(PostgreSQL 16)]
    DB --> VOL[(volume postgres_data)]
  end
```

Le réseau `frontend` publie seulement l'API sur loopback; le réseau `backend` est interne. PostgreSQL n'a pas de port hôte. Le volume nommé conserve les données lors d'un `docker compose down` sans option `--volumes`.

### Architecture Kubernetes proposée

```mermaid
flowchart LR
  Client[Clients] --> Ingress[Ingress TLS]
  Ingress --> SVC[Service ClusterIP]
  SVC --> Pods[Pods FastAPI sans état]
  Pods -->|TLS vérifié| DB[(PostgreSQL managé externe)]
  Prom[Prometheus proposé] -. scrape protégé .-> Pods
```

Les overlays séparent staging et production. Base PostgreSQL managée, Ingress, TLS, secrets, supervision et cluster sont des prérequis externes, non provisionnés par ce dépôt.

## Prise en main

Prérequis: Docker Desktop ou Docker Engine avec Docker Compose v2. À la racine du dépôt, créer le fichier local d'environnement à partir des valeurs fictives:

**Windows PowerShell**

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose config --quiet
docker compose up --detach --build --wait
docker compose ps
```

**Linux**

```bash
test -f .env || cp .env.example .env
docker compose config --quiet
docker compose up --detach --build --wait
docker compose ps
```

Documentation interactive: <http://127.0.0.1:8000/docs>. Pour arrêter les services tout en gardant le volume, lancer `docker compose down` (sans `-v`). Les valeurs de `.env.example` sont exclusivement fictives et destinées au développement local.

## API

| Méthode | Route | Résultat |
|---|---|---|
| `GET` | `/health/live` | Vérifie le processus API, sans accès DB |
| `GET` | `/health/ready` | Vérifie PostgreSQL avec `SELECT 1` |
| `GET` | `/ambulances` | Liste les ambulances |
| `POST` | `/ambulances` | Crée une ambulance (`201`); code dupliqué: `409`; entrée invalide: `422` |
| `GET` | `/metrics` | Métriques Prometheus; `404` lorsque le jeton n'est pas configuré ou valide |

Les enregistrements contiennent `id`, `code`, `status`, `zone` et `created_at`. Les statuts autorisés sont `available`, `on_mission` et `maintenance`. Le jeu initial SQL contient cinq exemples fictifs.

## Sécurité des conteneurs

- Image multi-stage: dépendances installées dans un environnement virtuel copié dans l'étape runtime; cache BuildKit pour pip; `pip check` pendant le build.
- Exécution avec UID/GID non-root `10001`, système de fichiers racine en lecture seule, `/tmp` temporaire, toutes les capacités retirées et `no-new-privileges` dans Compose.
- PostgreSQL n'est accessible que depuis le réseau backend; ses identifiants sont injectés par variables d'environnement et ne sont pas codés dans l'application.
- L'image PostgreSQL Compose est construite depuis le digest multi-architecture officiel `postgres:16-alpine@sha256:f2f98726820d0342055351c6e9d36e705f5bfffb3dd53ff556325114b08afb6d` (PostgreSQL 16.16, Alpine 3.24). Le binaire officiel `gosu` embarque Go stdlib 1.24.6, signalé notamment pour `CVE-2025-68121`; il est remplacé par le paquet Alpine officiel `su-exec=0.3-r0`, compatible avec l'appel de changement d'utilisateur de l'entrypoint PostgreSQL et sans dépendance Go. Le Dockerfile teste le passage à l'utilisateur `postgres` (UID/GID 70), puis aplatit le système de fichiers vérifié pour exclure l'ancien binaire de toutes les couches de l'image finale.
- `.gitignore` et `.dockerignore` excluent les fichiers `.env*` locaux, caches, sauvegardes et fichiers sans utilité pour la construction. `.env.example` reste versionnable et fictif.
- `PYTHON_IMAGE` est un argument global partagé par les deux étapes du Dockerfile. Son défaut actuel est `python:3.12-slim-trixie`, choisi comme candidat récent de la ligne Python 3.12. Ce choix reste provisoire: les scans comparatifs requis n'ont pas été exécutés dans l'environnement de travail.

Les routes du registre restent volontairement sans authentification pour cette preuve de concept locale et ses données fictives. Avant toute exposition réelle, ajouter une authentification par fournisseur d'identité, autorisation RBAC, limitation de débit, HTTPS avec gestion des certificats, gestionnaire externe de secrets, accès Prometheus restreint, rôle PostgreSQL aux privilèges minimaux et NetworkPolicies après définition des flux réseau et confirmation du support CNI. Ces contrôles de production ne sont pas implémentés ici.

Pour comparer les variantes officielles, auditer les dépendances et scanner les images (Docker Scout ou Trivy, Docker Engine actif):

```bash
docker pull python:3.12-slim-bookworm
docker pull python:3.12-slim-trixie
trivy image python:3.12-slim-bookworm
trivy image python:3.12-slim-trixie
trivy fs --scanners vuln .
docker compose build api
docker compose build db
trivy image ambulink-api:0.1.0
docker compose up --detach --no-build --wait
db_container="$(docker compose ps -q db)"
db_image="$(docker inspect --format '{{.Config.Image}}' "$db_container")"
trivy image "$db_image"
```

Comparaison Docker Scout des images officielles du registre, linux/amd64, le 2 décembre 2026 (les tags ont été résolus au scan; les tailles sont celles du rapport Scout):

| Image officielle PostgreSQL 16 | Digest linux/amd64 (préfixe) | Critiques | Hautes | Moyennes | Faibles | Taille |
|---|---|---:|---:|---:|---:|---:|
| `postgres:16-alpine` (16.16, Alpine 3.24) | `9d9e487c1bd6` | 4 | 42 | 0 | 0 | 116 MB |
| `postgres:16-trixie` | `e8a7960781a4` | 4 | 30 | 0 | 0 | 166 MB |
| `postgres:16-bookworm` | `d755a91aff87` | 4 | 49 | 0 | 0 | 161 MB |

Les trois variantes contiennent le même binaire `gosu` construit avec Go stdlib 1.24.6: un changement de distribution seul ne corrige donc pas le problème. Alpine est retenue pour sa taille et son nombre de vulnérabilités hautes plus faible que Bookworm; `su-exec` supprime le binaire Go vulnérable au lieu d'ignorer les CVE. Le digest complet du manifeste multi-architecture Alpine est épinglé dans `database/Dockerfile`. Les chiffres ci-dessus décrivent les images officielles candidates, pas l'image dérivée finale. Ils proviennent de Docker Scout; les résultats finaux ci-dessous sont ceux de Trivy et peuvent différer selon les bases de vulnérabilités et l'analyse des packages.

La CI réussie du commit `303fe84` a scanné les images exactes testées avec Trivy 0.70.0. Les valeurs sont « total (corrigibles / sans correctif) »:

| Image | Critical | High | Medium | Low | Unknown |
|---|---:|---:|---:|---:|---:|
| PostgreSQL dérivée | 0 (0 / 0) | 14 (14 / 0) | 15 (15 / 0) | 11 (11 / 0) | 0 (0 / 0) |
| API | 0 (0 / 0) | 57 (4 / 53) | 96 (13 / 83) | 89 (5 / 84) | 9 (0 / 9) |

La porte zéro CRITICAL a réussi. Le runner GitHub a indiqué 115 278 573 octets pour l'image PostgreSQL et 57 440 528 octets pour l'API. Voir le [rapport CI](https://github.com/wejden123cherif/ambulink-ing06-cloud-native/actions/runs/46960422298).

Examiner les quatre niveaux de sévérité et la disponibilité des corrections. Le scan CI porte sur l'identité exacte de chaque image des conteneurs Compose qui ont exécuté les tests d'intégration. Ne pas interpréter l'absence de résultat comme une absence de vulnérabilités.

## Tests et CI/CD

Avec Compose démarré:

```powershell
$env:BASE_URL = 'http://127.0.0.1:8000'
python -m unittest discover -s tests -v
```

Le workflow CI configure un environnement Compose isolé, valide la configuration et les overlays avec Kubeconform strict (binaire précompilé, archive contrôlée par SHA-256), construit une fois les images API et PostgreSQL dérivée, attend l'état sain des services et lance les tests HTTP. Il exerce aussi la liveness/readiness pendant un arrêt DB, vérifie la reprise, la persistance et la restauration d'une sauvegarde vers une base temporaire. Il résout l'identité des conteneurs Compose testés et scanne les mêmes images avec Trivy. Les deux scans s'exécutent même si l'un échoue; une étape finale vérifie les rapports, rejette toute erreur de scan et conserve la porte zéro CRITICAL. Les nombres avec/sans correctif et tailles d'images sont publiés dans le résumé. CI est également lançable manuellement depuis Actions; CD ne publie que si CI réussit sur un push de confiance.

Le workflow CD publie l'artefact testé vers GHCR après une CI réussie issue d'un push de confiance sur `main` ou un tag sémantique de version; il ne reconstruit pas l'image. Le déploiement Kubernetes est manuel (`workflow_dispatch`), résout la référence publiée en digest, et injecte les variables non sensibles de l'environnement dans un rendu temporaire Kustomize avec patches JSON structurés. Les secrets, TLS, DB et configuration ingress sont validés avant application. Promouvoir le même digest après validation staging vers production. Les protections GitHub Environment et les prérequis de cluster sont nécessaires; la configuration ne prouve ni publication ni déploiement effectif.

Le run CD [46961244699](https://github.com/wejden123cherif/ambulink-ing06-cloud-native/actions/runs/46961244699), sur `886b156`, a échoué avant la création de jobs. L'API Actions confirme zéro job et zéro check run/annotation pour cette exécution; l'endpoint de logs renvoie 404. La validation locale avec actionlint v1.7.12 a isolé la cause de validation: `runner.temp` était référencé dans `jobs.deploy.env`, où le contexte `runner` est interdit. Le chemin du kubeconfig est maintenant défini au niveau d'une étape, puis transmis aux suivantes par `GITHUB_ENV`. Les références d'actions épinglées dans CI/CD ont été vérifiées comme des commits existants du dépôt amont. L'actionlint doit rester sans erreur avant toute publication.

La correction a été poussée sur `main` dans `346be8f`. [CI](https://github.com/wejden123cherif/ambulink-ing06-cloud-native/actions/runs/47120547908) a réussi: les 7 tests HTTP, la validation Kubeconform, la récupération/persistance DB, la restauration et les scans Trivy complets se sont terminés sans erreur; la porte zéro CRITICAL est passée. [CD](https://github.com/wejden123cherif/ambulink-ing06-cloud-native/actions/runs/47120914750) a ensuite exécuté `publish` avec succès à partir de l'artefact `tested-api-image` du run CI `47120547908`; `deploy` a été ignoré, comme attendu pour un push.

L'image testée est publiée sous `ghcr.io/wejden123cherif/ambulink-api:sha-346be8f4152efe34d68d3595478278eed391387b`, digest immuable `ghcr.io/wejden123cherif/ambulink-api@sha256:075e8ff10117ac23cc4ad2fcfa7329d84f177c1e61cac7c771a090300d60f593`. Le push Docker vers GHCR a retourné ce digest. Tailles observées sur le runner CI: API 57 440 427 octets; PostgreSQL 115 278 607 octets. Derniers résultats Trivy (corrigibles / sans correctif):

| Image du run CI `47120547908` | Critical | High | Medium | Low | Unknown |
|---|---:|---:|---:|---:|---:|
| AmbuLink API | 0 (0 / 0) | 57 (4 / 53) | 96 (13 / 83) | 89 (5 / 84) | 9 (0 / 9) |
| PostgreSQL dérivée | 0 (0 / 0) | 14 (14 / 0) | 15 (15 / 0) | 11 (11 / 0) | 0 (0 / 0) |
| Python 3.12 Bookworm | 2 (0 / 2) | 100 (6 / 94) | 162 (10 / 152) | 121 (1 / 120) | 9 (0 / 9) |
| Python 3.12 Trixie | 0 (0 / 0) | 54 (1 / 53) | 88 (5 / 83) | 87 (3 / 84) | 9 (0 / 9) |

La comparaison CI confirme le choix de Trixie: mêmes Python 3.12 et variantes slim, aucun Critical détecté contre deux non corrigibles sur Bookworm, et moins de vulnérabilités High/Medium; le pipeline fonctionne avec cette base. Les comptes restent liés à la base Trivy et au digest analysé et peuvent changer. Une publication vérifiée n'est pas un déploiement Kubernetes: aucun cluster n'a été ciblé. Les environnements GitHub, protections de tags `v*.*.*`, approbation de production, secrets/variables, base TLS et secret de pull GHCR dans chaque namespace doivent être préparés avant un déploiement manuel.

## Kubernetes

`k8s/base` contient le Deployment et le Service; `k8s/overlays/staging` et `k8s/overlays/production` personnalisent les environnements. La production ajoute HPA (2–10 réplicas, cible CPU 70 %), PDB et Ingress TLS. Les conteneurs ont des sondes, limites de ressources, contexte non-root, racine en lecture seule et capacités supprimées. PostgreSQL est externe. Voir le [guide Kubernetes](k8s/README.md) pour les placeholders, prérequis, contrôles et commandes de rendu.

Les manifests sont une référence d'architecture. Aucun cluster cloud n'a été provisionné; le serveur API, l'Ingress, le stockage DB, le CNI et Metrics Server n'ont pas été validés en conditions réelles.

La validation Kubernetes utilise Kubeconform v0.8.0 précompilé pour Windows x64 et Linux x86_64; Go n'est pas requis. Téléchargez l'archive correspondante depuis la [release officielle](https://github.com/yannh/kubeconform/releases/tag/v0.8.0), vérifiez son SHA-256 avant extraction, puis suivez les commandes d'installation du [guide Kubernetes](k8s/README.md). La CI vérifie l'archive Linux AMD64 à l'aide du fichier officiel `CHECKSUMS` avant de lancer la validation stricte.

## Sauvegarde et restauration

Les scripts Bash `scripts/backup.sh` et `scripts/restore.sh` utilisent `pg_dump` et `pg_restore` dans le conteneur PostgreSQL. Les restaurations vérifient d'abord l'archive, demandent une confirmation explicite et utilisent `--single-transaction` pour annuler les changements en cas d'erreur ordinaire. La transaction ne protège pas contre une panne de serveur ou une perte de connexion pendant le commit; les objets absents du dump peuvent aussi subsister. Ces scripts locaux ne remplacent pas une stratégie de sauvegarde gérée: stocker les sauvegardes hors machine, définir chiffrement et rétention, puis tester la restauration. Voir aussi le [plan de déploiement](docs/deployment-plan.md) pour les objectifs RPO/RTO proposés.

## État, validations et limites

- **Implémenté dans les fichiers:** API, initialisation SQL fictive, Compose, Dockerfile multi-stage, tests d'intégration, scripts, manifests Kustomize, workflows CI/CD et documentation.
- **Validation locale de cette correction:** Docker Scout a comparé les images officielles PostgreSQL 16 sur linux/amd64 le 2 décembre 2026; détails des comptes ci-dessus. Le paquet Alpine `su-exec=0.3-r0` a été installé et exécuté directement avec l'utilisateur PostgreSQL (UID/GID 70). Les images API et DB ont été construites; les deux conteneurs Compose isolés sont sains; les 7 tests HTTP réussissent; l'arrêt DB donne liveness 200/readiness 503, puis la readiness revient et le record demeure après recréation du conteneur. Une archive custom-format a été restaurée dans une base temporaire: 8 enregistrements restaurés, dont `AMB-CI-RECOVERY`. Le scan local n'était pas disponible; la CI réussie a réalisé les scans finaux de tous les niveaux.
- **Limites de validation locale:** Trivy n'est pas installé et le téléchargement de sa base de vulnérabilités a été interrompu à cause du débit réseau; Docker Scout n'a pas pu indexer une copie locale faute d'espace disque. Les comparaisons des images officielles candidates ont été exécutées depuis le registre par Docker Scout. Les scans finaux Trivy sont confirmés par la CI, pas par l'environnement local.
- **Résultats sécurité finaux:** les comptes CI complets par sévérité sont dans le tableau ci-dessus; aucune Critical n'a été signalée et les deux scans ont réussi. Les résultats pourront changer avec les mises à jour d'images ou de Trivy; la porte Critical reste à zéro.
- **Actions distantes:** CI a échoué sur les commits `3302705` (restore stdin invalide et 1 CRITICAL PostgreSQL), puis réussi sur `a7356c6` après l'aplatissement du système de fichiers. Le commit `303fe84` a réussi avec des rapports couvrant toutes les sévérités. Voir le [rapport CI final](https://github.com/wejden123cherif/ambulink-ing06-cloud-native/actions/runs/46960422298). La publication CD dépend d'une conclusion CI réussie; le run CD observé pour le commit en échec n'avait aucun job exécuté.
- **À valider avant usage réel:** versions/digests d'images, audit complet des dépendances transitives, résultats de scan, capacités du cluster, TLS/secrets, sauvegarde/restauration et charge attendue. Les hypothèses de disponibilité et de performance ne sont pas mesurées.

## Structure du dépôt

```text
app/                         API FastAPI et accès PostgreSQL
database/init.sql            Schéma et cinq données fictives initiales
tests/                       Tests d'intégration HTTP
scripts/                     Sauvegarde et restauration PostgreSQL
compose.yaml                 Environnement local API + PostgreSQL
Dockerfile                   Build multi-stage de l'image API
.github/workflows/           CI et publication/déploiement conditionnels
.env.example                 Valeurs locales fictives
.gitignore                   Exclusions Git locales
k8s/base/                    Ressources Kubernetes communes
k8s/overlays/                Configurations staging et production
docs/deployment-plan.md      Plan de déploiement synthétique
k8s/README.md                Guide d'exploitation Kubernetes
requirements.txt             Dépendances Python épinglées
```
