# Plan de déploiement — ING-06 | AmbuLink

*Plateforme cloud-native pour une flotte de 500+ ambulances*

### Architecture de déploiement proposée

```mermaid
flowchart TB
  A[500+ ambulances connectées<br/>HTTPS · retries · buffer local] --> LB[Load balancer / Ingress]
  LB --> S[Service ClusterIP]

  subgraph K8S["Kubernetes managé — architecture proposée"]
    subgraph Z1["Zone de disponibilité 1"]
      P1[API 1 · Pod]
      P2[API 2 · Pod]
    end
    subgraph Z2["Zone de disponibilité 2"]
      P3[API 3 · Pod]
      P4[API 4 · Pod]
    end
    S --> P1
    S --> P2
    S --> P3
    S --> P4
    H[HPA · PDB · sondes de santé]
    P1 -.-> H
    P2 -.-> H
    P3 -.-> H
    P4 -.-> H
  end

  P1 --> POOL[Pooling de connexions]
  P2 --> POOL
  P3 --> POOL
  P4 --> POOL
  POOL --> DB[(PostgreSQL managé<br/>Primaire · Standby)]
  DB --> BK[Sauvegardes chiffrées · PITR]
  P1 -. métriques .-> MON[Prometheus · Grafana]
```

*Architecture de production proposée, non déployée; les quatre pods illustrent une répartition possible. PostgreSQL, pooling, monitoring, sauvegardes et réplication nécessitent des services et une configuration externes.*

### 01 — Environnements et déploiement continu

Le développement repose sur Docker Compose, avec une API FastAPI conteneurisée via un Dockerfile multi-stage et PostgreSQL. Les manifestes Kubernetes structurés avec Kustomize définissent des environnements distincts de préproduction et de production.

Les workflows GitHub Actions sont configurés pour valider les configurations, exécuter les tests d'intégration et analyser les vulnérabilités. Après validation, les images sont destinées à être publiées dans GHCR et identifiées par un digest immuable. La promotion vers la production nécessite une validation en préproduction et une approbation. Les mises à jour progressives, le rollback et les migrations de schéma rétrocompatibles réduisent les risques d'interruption. Les secrets sont externalisés et les communications sécurisées par TLS. Les workflows restent à exécuter dans GitHub.

### 02 — Mise à l'échelle et résilience

Dans l'architecture cible, l'API stateless serait déployée derrière un Ingress et un Service Kubernetes. Le HPA ajuste initialement le nombre de réplicas de 2 à 10, avec une cible CPU de 70 %. Le PDB, les sondes de santé et la répartition des pods sur plusieurs nœuds et zones de disponibilité renforceraient la résilience; cette distribution multi-zone devra être configurée et vérifiée sur le cluster.

Pour 500 ambulances transmettant une requête toutes les 10 secondes, la charge théorique est de 50 requêtes/s en moyenne, avec un scénario de pointe à 150 requêtes/s. Des tests de charge permettront d'ajuster les ressources et l'autoscaling.

PostgreSQL managé à haute disponibilité et le pooling de connexions sont proposés. Pour une future ingestion de télémétrie, la mise en mémoire tampon côté client, les retries progressifs et l'idempotence permettront de mieux gérer les interruptions de connectivité.

### 03 — Supervision et sécurité

La supervision cible s'appuie sur Prometheus, Grafana et la centralisation des logs. L'API fournit des sondes de santé et des métriques protégées. Les indicateurs prioritaires sont la disponibilité, la latence p95, les erreurs HTTP et la saturation des ressources et connexions PostgreSQL.

Les objectifs initiaux proposés sont une disponibilité de 99,9 %, une latence p95 inférieure à 300 ms et un taux d'erreurs serveur inférieur à 1 %. La sécurité repose sur les conteneurs non-root, le moindre privilège, la segmentation réseau, RBAC et l'analyse des vulnérabilités avec Trivy. Avant toute exposition réelle du registre, prévoir authentification via un fournisseur d'identité, autorisation RBAC, limitation de débit, HTTPS et gestion des certificats, gestion externe des secrets, rôle PostgreSQL minimal et accès Prometheus restreint. Définir les flux réseau et le support CNI avant d'ajouter des NetworkPolicies. Ces contrôles ne sont pas implémentés dans la preuve de concept.

### 04 — Sauvegardes et reprise d'activité

Les scripts locaux illustrent les procédures de sauvegarde et de restauration PostgreSQL. En production, des sauvegardes automatisées, chiffrées et externalisées, une rétention de 30 jours et la restauration à un instant donné (PITR) sont proposées.

Des exercices réguliers de restauration permettront de valider un RPO initial de 15 minutes et un RTO de 60 minutes.

---

**Périmètre :** infrastructure locale, tests, métriques, workflows CI/CD et manifestes Kubernetes de référence. Le provisionnement cloud, les performances, les objectifs de disponibilité et la reprise d'activité restent à valider. Toutes les données utilisées sont fictives.
