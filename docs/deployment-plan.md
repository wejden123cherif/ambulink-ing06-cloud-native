# Plan de déploiement — ING-06 | AmbuLink

**Plateforme cloud-native pour une flotte de 500+ ambulances**

## 1. Environnements et déploiement continu

Docker Compose sert au développement local avec PostgreSQL et des données fictives. Kustomize décrit staging et production comme environnements de référence; aucune infrastructure cloud ni aucun cluster n'est provisionné. GitHub Actions est configuré pour valider Compose, tester l'API, vérifier les manifests et scanner les vulnérabilités critiques. Après un workflow réussi sur `main` ou une version autorisée, le workflow CD peut publier l'image testée dans GHCR avec tags commit/version et digest. Le déploiement est manuel, d'abord en staging puis en production protégée par approbation. Les rollouts sont progressifs; rollback si le schéma DB reste compatible. Secrets, accès cluster, TLS et PostgreSQL sont externes. Ces workflows n'ont pas été exécutés dans l'environnement de revue.

## 2. Mise à l’échelle et résilience

FastAPI sans état passe par un Service `ClusterIP` et un Ingress externe. HPA production: 2–10 réplicas, cible CPU 70 %; Metrics Server requis. PDB `maxUnavailable: 1` et anti-affinité préférée soutiennent la distribution; ils ne garantissent pas la haute disponibilité sur un seul nœud. Liveness et readiness sont séparées, readiness vérifiant PostgreSQL. Prévoir PostgreSQL managé HA et pool de connexions. 500 ambulances à un rapport toutes les 10 s représentent 50 requêtes/s en moyenne, hypothèse de charge: le registre actuel n’ingère pas de télémétrie. Requests 250m/128Mi, limites 1 CPU/512Mi, HPA et pics sont des hypothèses à valider par essais.

## 3. Supervision et sécurité

L’API expose `/health/live`, `/health/ready` et des métriques Prometheus protégées par Bearer sur `/metrics`. Prometheus/Grafana, logs centralisés et alertes restent proposés. Suivre latence p95, erreurs HTTP et saturation DB avec seuils actionnables. Les conteneurs sont non-root, read-only et sans capacités; limiter Secrets/RBAC, segmenter les réseaux et vérifier TLS vers PostgreSQL. Trivy scanne les vulnérabilités critiques en CI. Aucune NetworkPolicy n’est activée avant de connaître CIDR DB, Ingress, DNS et accès de supervision; un CNI compatible est requis.

## 4. Sauvegardes et reprise d’activité

Des scripts Bash locaux sauvegardent et restaurent PostgreSQL; ils ne constituent pas une sauvegarde externe. Proposer backups managés chiffrés, PITR, rétention 30 jours et exercices périodiques de restauration. RPO 15 min et RTO 60 min sont des objectifs à valider, non des résultats mesurés.

**État:** Compose, tests et scripts locaux, métriques, workflows CI/CD et manifests Kubernetes de référence sont présents dans le dépôt. GHCR, cluster, secrets, TLS et authentification restent à configurer; aucune infrastructure cloud n'est provisionnée. PostgreSQL managé, monitoring centralisé, sauvegardes/PITR et objectifs de reprise sont proposés; aucune performance, disponibilité ou restauration n’a été mesurée.
