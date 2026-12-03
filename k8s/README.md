# Référence Kubernetes — AmbuLink ING-06

Ces manifests Kustomize sont une référence, pas un cluster opérationnel. Ils déploient l’API uniquement; PostgreSQL est externe. Les valeurs `.invalid`, `.example`, l’image `ghcr.io/replace-me/ambulink-api:0.0.0`, l’hôte TLS et la classe Ingress sont des placeholders. Les données de test sont exclusivement fictives.

## Architecture et overlays

```mermaid
flowchart LR
  Client --> Ingress[Ingress externe · TLS]
  Ingress --> SVC[Service ClusterIP :80]
  SVC --> API[Pods FastAPI :8000]
  API -->|TLS verify-full| DB[(PostgreSQL managé)]
  Prom[Prometheus · configuration externe] -->|Bearer token restreint| Metrics[/metrics/]
```

- `base/`: Deployment sans nombre de réplicas imposé, Service ClusterIP, ConfigMap non sensible. Pod UID/GID 10001, seccomp par défaut, racine read-only, capacités supprimées, absence de token ServiceAccount, `/tmp` en mémoire. Requests 250m/128Mi, limits 1 CPU/512Mi. L’anti-affinité préférée favorise la répartition sans bloquer un cluster à un nœud.
- `overlays/staging/`: Namespace `ambulink-staging`, une réplique, configuration DB d’exemple, image GHCR de remplacement.
- `overlays/production/`: Namespace `ambulink-production`, HPA autoscaling/v2 (2–10, cible CPU 70 %), Ingress TLS, PDB `maxUnavailable: 1`, image GHCR de remplacement. PDB et HPA n’assurent pas la disponibilité d’un cluster ou d’une base.

Le sélecteur des pods est `app.kubernetes.io/name=ambulink-api`; le Service, HPA et PDB ciblent ce même label. Les probes live et readiness sont séparées; readiness vérifie PostgreSQL. Metrics Server est requis au HPA. Les limites et réglages restent à tester. Les manifests ne déclarent aucune NetworkPolicy: sans CIDR DB, sélecteurs Ingress/Prometheus et flux DNS, une politique pourrait couper du trafic valide. Toute politique future nécessite un CNI qui applique NetworkPolicy.

## Rendu et validation

Depuis la racine du dépôt, ces rendus ne contactent aucun cluster:

```powershell
kubectl kustomize k8s/overlays/staging
kubectl kustomize k8s/overlays/production
```

CI télécharge le binaire précompilé officiel de Kubeconform v0.8.0 et valide strictement les deux rendus avec les schémas Kubernetes 1.31. Go n'est pas nécessaire. Les instructions ci-dessous installent le binaire officiel selon la plateforme; vérifiez son SHA-256 avant de l'exécuter.

### Installation de Kubeconform v0.8.0

Windows x64, dans PowerShell:

```powershell
New-Item -ItemType Directory -Force "$HOME\bin" | Out-Null
Invoke-WebRequest "https://github.com/yannh/kubeconform/releases/download/v0.8.0/kubeconform-windows-amd64.zip" -OutFile "$env:TEMP\kubeconform.zip"
$expected = "e3f56102bcf4f50b034a567e2482a1c5330799983ddd655952310211aef73d93"
$actual = (Get-FileHash "$env:TEMP\kubeconform.zip" -Algorithm SHA256).Hash.ToLowerInvariant()
if ($actual -ne $expected) { throw "Kubeconform archive SHA-256 mismatch: $actual" }
Expand-Archive "$env:TEMP\kubeconform.zip" -DestinationPath "$env:TEMP\kubeconform" -Force
Copy-Item "$env:TEMP\kubeconform\kubeconform.exe" "$HOME\bin\kubeconform.exe" -Force
$env:PATH = "$HOME\bin;$env:PATH"
kubeconform -v
```

Linux x86_64, from a shell with `curl`, `sha256sum`, and `tar`:

```sh
mkdir -p "$HOME/.local/bin" "$HOME/.cache/kubeconform"
cd "$HOME/.cache/kubeconform"
curl -fsSLO https://github.com/yannh/kubeconform/releases/download/v0.8.0/kubeconform-linux-amd64.tar.gz
curl -fsSLO https://github.com/yannh/kubeconform/releases/download/v0.8.0/CHECKSUMS
printf '235fc6d8801ca0b6dba3ff3d49b8751e27c7ec92f4414fe052b283ec50cca0af  CHECKSUMS\n' | sha256sum --check
grep '  kubeconform-linux-amd64.tar.gz$' CHECKSUMS | sha256sum --check
tar -xzf kubeconform-linux-amd64.tar.gz kubeconform
install -m 0755 kubeconform "$HOME/.local/bin/kubeconform"
export PATH="$HOME/.local/bin:$PATH"
kubeconform -v
```

Render and validate both overlays locally:

```powershell
kubectl kustomize k8s/overlays/staging | kubeconform -strict -summary -kubernetes-version 1.31.0
kubectl kustomize k8s/overlays/production | kubeconform -strict -summary -kubernetes-version 1.31.0
```

Ces validations contrôlent le rendu et les schémas statiques. Elles ne prouvent ni l’acceptation par le serveur, ni les droits/ressources externes, ni le démarrage, la connectivité ou le comportement en charge. Un dry-run serveur nécessite un cluster joignable et la configuration préalable:

```powershell
kubectl --context $STAGING_CONTEXT apply --dry-run=server -k k8s/overlays/staging
kubectl --context $PRODUCTION_CONTEXT apply --dry-run=server -k k8s/overlays/production
```

Aucun contexte Kubernetes n’est configuré dans l’environnement de développement courant.

## Configuration externe requise

Pour le workflow CD manuel, définir ces variables dans les GitHub Environments `staging` et `production` (les valeurs DB et réseau restent hors du dépôt):

- `DB_HOST`, `DB_PORT`, `DB_NAME`: endpoint et paramètres non sensibles de PostgreSQL;
- `DB_SSLMODE=verify-full`, `DB_SSLROOTCERT=/etc/ssl/db-ca/ca.crt`: configuration TLS exigée;
- en production, `INGRESS_HOST` et `INGRESS_CLASS_NAME`: DNS et classe Ingress installée;
- `KUBE_CONTEXT`, `EXPECTED_CLUSTER_SERVER`, `KUBE_CONFIG_B64`: cible du cluster et kubeconfig secret; `PRODUCTION_APPROVALS_CONFIGURED=true` uniquement après activation des réviseurs et restrictions de branche;
- `API_SMOKE_URL` est facultatif.

Le workflow injecte ces valeurs dans un rendu temporaire structuré, valide le rendu et les placeholders, puis valide le manifeste final côté serveur. Il ne dépend pas d'une ConfigMap d'application préexistante, ce qui permet un premier déploiement. L'empreinte de la configuration est ajoutée aux annotations du template de pod pour déclencher un rollout lors d'un changement. Les manifests versionnés restent inchangés.

Créer préalablement les namespaces, l’accès à PostgreSQL, le schéma, les credentials, certificats et autorisations d’image. Dans chacun des deux namespaces, fournir:

- `ambulink-db-secret`: clés `DB_USER` et `DB_PASSWORD`, rôle applicatif à privilèges minimaux;
- `ambulink-db-ca`: clé `ca.crt` contenant l’autorité DB approuvée;
- `ambulink-ghcr-pull`: secret docker-registry autorisé à tirer l’image GHCR privée.

Production requiert aussi le Secret TLS `ambulink-api-tls`, un DNS résolu et la classe Ingress configurée via `INGRESS_CLASS_NAME`. HPA requiert Metrics Server. Pour accéder aux métriques applicatives, créer le Secret optionnel `ambulink-metrics-secret` avec `METRICS_TOKEN`; Prometheus doit envoyer `Authorization: Bearer ...` à `/metrics` à travers un réseau restreint et lire son token d’un Secret. Le endpoint répond 404 sans token. Les Secrets Kubernetes seuls ne sont pas un coffre externe; préférer un gestionnaire de secrets et le chiffrement au repos.

Le bootstrap SQL est à exécuter séparément avec une identité de migration contrôlée et TLS vérifié; `database/init.sql` n’est pas un outil de migration de production. Une CI verte n’exécute pas cette étape.

## Publication et déploiement contrôlé

```mermaid
flowchart LR
  CI[CI réussie sur push autorisé] --> Artifact[Archive de l’image testée]
  Artifact --> GHCR[GHCR · sha-commit / vX.Y.Z]
  Operator[workflow_dispatch explicite] --> Gate[GitHub Environment + contrôles]
  GHCR --> Gate
  Gate --> K[Overlay staging ou production]
  K --> Rollout[rollout 180 s · smoke optionnel]
```

`../.github/workflows/ci.yml` construit une seule image, teste cette image avec Compose, valide les overlays et analyse les vulnérabilités CRITICAL via Trivy. Après CI réussie, `../.github/workflows/cd.yml` ne publie que les pushes `main` et les tags Git `vX.Y.Z` du dépôt. Il promeut l’archive testée, inscrit le digest au résumé et n’utilise pas `latest`. Le package GHCR est privé par défaut: après première publication, configurer les droits du package et créer `ambulink-ghcr-pull` dans chaque namespace; la visibilité publique est une décision explicite alternative.

Le déploiement ne se lance que manuellement avec `workflow_dispatch`, cible `staging` ou `production`, et accepte un tag `sha-<40 hex>`, `vX.Y.Z` ou digest `sha256:<64 hex>`. L’overlay est rendu vers un fichier temporaire, l’image est substituée dans ce rendu uniquement et les manifests versionnés restent inchangés. Le workflow contrôle le serveur attendu, le namespace, la configuration DB/CA, le secret de pull et, en production, TLS et l’API de métriques HPA, puis applique et attend le rollout 180 secondes. Smoke test exécuté si `API_SMOKE_URL` est configuré. Les échecs donnent l’état, événements, description et journaux API.

Configuration GitHub avant usage: lancer le workflow depuis `main`; créer les Environments `staging` et `production`; définir les variables `KUBE_CONTEXT`, `EXPECTED_CLUSTER_SERVER`, éventuellement `API_SMOKE_URL`; stocker `KUBE_CONFIG_B64` comme secret externe. Configurer les réviseurs obligatoires et restrictions de branches de `production`, puis définir `PRODUCTION_APPROVALS_CONFIGURED=true` seulement après vérification de ces protections. Le job refuse la production si ce marqueur manque. Restreindre aussi la création des tags `v*.*.*` avec un ruleset aux mainteneurs autorisés. Le secret kubeconfig est une option provisoire neutre en fournisseur; une fois le cloud choisi, préférer OIDC à durée courte. La publication GHCR du commit `346be8f` est vérifiée (`ghcr.io/wejden123cherif/ambulink-api:sha-346be8f4152efe34d68d3595478278eed391387b`, digest `sha256:075e8ff10117ac23cc4ad2fcfa7329d84f177c1e61cac7c771a090300d60f593`). Aucun déploiement réel vers un cluster n'a été exécuté.

## Exploitation et rollback

Les métriques ont des labels bornés par méthode, route et statut; aucune ambulance ni URL brute n’est étiquetée. Prometheus/Grafana, agrégation de logs et alertes sont proposés, mais non fournis. Suivre p95, erreurs, saturation DB et état des pods; la readiness ne remplace pas une alerte DB.

Après vérification de la compatibilité du schéma et sélection d’une révision connue:

```powershell
kubectl --context $KUBE_CONTEXT -n ambulink-production rollout history deployment/ambulink-api
kubectl --context $KUBE_CONTEXT -n ambulink-production rollout undo deployment/ambulink-api
kubectl --context $KUBE_CONTEXT -n ambulink-production rollout status deployment/ambulink-api --timeout=180s
```

Un rollback de Deployment ne restaure pas les données ni le schéma. PostgreSQL HA, sauvegardes chiffrées, PITR, RPO/RTO et tests de restauration relèvent d’une conception/validation ultérieure.
