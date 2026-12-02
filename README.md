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
- `.gitignore` et `.dockerignore` excluent les fichiers `.env*` locaux, caches, sauvegardes et fichiers sans utilité pour la construction. `.env.example` reste versionnable et fictif.
- `PYTHON_IMAGE` est un argument global partagé par les deux étapes du Dockerfile. Son défaut actuel est `python:3.12-slim-trixie`, choisi comme candidat récent de la ligne Python 3.12. Ce choix reste provisoire: les scans comparatifs requis n'ont pas été exécutés dans l'environnement de travail.

Pour comparer les bases, auditer les dépendances et scanner les images (avec Docker Engine actif et Trivy installé):

```bash
docker pull python:3.12-slim-bookworm
docker pull python:3.12-slim-trixie
trivy image python:3.12-slim-bookworm
trivy image python:3.12-slim-trixie
trivy fs --scanners vuln .
docker compose build api
trivy image ambulink-api:0.1.0
trivy image postgres:16-alpine
```

Examiner les quatre niveaux de sévérité, la disponibilité des corrections et la taille sur la même architecture. Le scan doit couvrir l'image finale, y compris les paquets Python, ainsi que l'image PostgreSQL. Ne pas interpréter l'absence de résultat comme une absence de vulnérabilités.

## Tests et CI/CD

Avec Compose démarré:

```powershell
$env:BASE_URL = 'http://127.0.0.1:8000'
python -m unittest discover -s tests -v
```

Le workflow CI configure un environnement Compose isolé, valide la configuration et les overlays, construit l'image API une fois, attend l'état sain des services, lance les tests HTTP et scanne les vulnérabilités critiques de l'image. Les résultats de chaque exécution sont consultables dans GitHub Actions; aucun workflow distant n'a été exécuté pour préparer ce dépôt.

Le workflow CD est configuré pour publier l'artefact testé vers GHCR après une CI réussie sur `main` ou un tag de version. Le déploiement Kubernetes est manuel (`workflow_dispatch`) et exige des environnements protégés ainsi que des prérequis externes. La configuration ne prouve ni publication ni déploiement effectif.

## Kubernetes

`k8s/base` contient le Deployment et le Service; `k8s/overlays/staging` et `k8s/overlays/production` personnalisent les environnements. La production ajoute HPA (2–10 réplicas, cible CPU 70 %), PDB et Ingress TLS. Les conteneurs ont des sondes, limites de ressources, contexte non-root, racine en lecture seule et capacités supprimées. PostgreSQL est externe. Voir le [guide Kubernetes](k8s/README.md) pour les placeholders, prérequis, contrôles et commandes de rendu.

Les manifests sont une référence d'architecture. Aucun cluster cloud n'a été provisionné; le serveur API, l'Ingress, le stockage DB, le CNI et Metrics Server n'ont pas été validés en conditions réelles.

## Sauvegarde et restauration

Les scripts Bash `scripts/backup.sh` et `scripts/restore.sh` utilisent `pg_dump` et `pg_restore` dans le conteneur PostgreSQL. Ils sont des aides locales, pas une stratégie de sauvegarde gérée: stocker les sauvegardes hors machine, définir chiffrement et rétention, puis tester la restauration. Le script de restauration demande une confirmation et peut remplacer les objets du dump dans la base configurée. Voir aussi le [plan de déploiement](docs/deployment-plan.md) pour les objectifs RPO/RTO proposés.

## État, validations et limites

- **Implémenté dans les fichiers:** API, initialisation SQL fictive, Compose, Dockerfile multi-stage, tests d'intégration, scripts, manifests Kustomize, workflows CI/CD et documentation.
- **Validation disponible dans cette session:** `docker compose config --quiet`, l'analyse syntaxique Python, les rendus Kustomize staging/production, le contrôle statique des `FROM` paramétrés et `git diff --check` ont réussi. Le rendu Kustomize a nécessité un accès de lecture élevé; Kubeconform n'est pas installé.
- **Non exécuté:** Docker build, démarrage/health check Compose, tests d'intégration, Kubeconform, scans Trivy/Docker Scout, CI/CD distante, tests de performance et restauration. Docker CLI existe, mais le daemon Docker n'était pas accessible; Trivy n'était pas installé.
- **Vulnérabilités:** le résultat de 19 vulnérabilités HIGH dans Bookworm a été rapporté précédemment par Docker DX, mais n'a pas pu être reproduit ici. Aucun décompte comparable pour Trixie, l'image API finale ou PostgreSQL n'est disponible; la sélection de Trixie doit donc être confirmée par scan.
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
