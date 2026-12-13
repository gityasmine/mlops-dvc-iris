# TP3 – Data Versioning avec DVC

**Yasmine JAOU** · FIA5 · MLOps · Année universitaire 2026-2027

Dépôt : https://github.com/gityasmine/mlops-dvc-iris
(importé, avec son historique, du dépôt de départ `gitlab.com/tps_mlops/mlops-dvc-iris`)

## Objectif

- Versionner le dataset `iris.csv` avec **DVC** (`add` / `push` / `pull`).
- Utiliser **MinIO** comme remote S3 local pour stocker les données.
- Rendre le projet **reproductible en une commande** grâce à un pipeline DVC (`dvc repro`).

Principe : Git ne stocke qu'un petit **pointeur** (`iris.csv.dvc`, qui contient le hash md5 du fichier). Le fichier lui-même est rangé dans le cache DVC et dans le remote MinIO. Chaque commit Git désigne ainsi une version exacte des données.

## Structure

```text
mlops-dvc-iris/
├── .dvc/config               # configuration DVC (remote MinIO)
├── data/raw/
│   ├── iris.csv              # ignoré par Git, géré par DVC
│   └── iris.csv.dvc          # pointeur versionné dans Git
├── src/train.py              # entraînement RandomForest
├── params.yaml               # hyperparamètres du stage train
├── dvc.yaml                  # pipeline DVC (stage train)
├── dvc.lock                  # hashes exacts des entrées/sorties du pipeline
├── metrics.json              # accuracy sur le jeu de test
├── docker-compose.yml        # MinIO (API S3 :9000, console :9001)
├── requirements.txt
└── docs/captures/            # captures et sorties des commandes
```

Sont versionnés dans Git uniquement : le code, les fichiers `.dvc`, `dvc.yaml`, `dvc.lock`, `params.yaml` et `metrics.json`. Aucune donnée ni aucun modèle.

## Prérequis

- Docker (OrbStack ou Docker Desktop)
- Python 3.11

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt          # inclut dvc[s3]
```

## 1. Lancer MinIO

```bash
docker compose up -d
```

- Console : http://localhost:9001 (identifiants `minio` / `minio12345`, définis dans `docker-compose.yml`)
- Le bucket **`mlops-dvc`** a été créé depuis la console (*Create Bucket*).

Variables d'accès S3 pour DVC :

```bash
export AWS_ACCESS_KEY_ID=minio
export AWS_SECRET_ACCESS_KEY=minio12345
```

## 2. Opérations DVC de base

```bash
dvc init
git rm --cached data/raw/iris.csv        # le CSV était déjà suivi par Git dans le dépôt de départ
dvc add data/raw/iris.csv                # crée iris.csv.dvc et data/raw/.gitignore
git add data/raw/iris.csv.dvc data/raw/.gitignore .dvc
git commit -m "Suivi de data/raw/iris.csv avec DVC"
```

> Le dépôt de départ suivait `iris.csv` directement dans Git. Il faut d'abord le retirer de l'index Git (`git rm --cached`, le fichier reste sur le disque), sinon Git et DVC suivraient le même fichier.

Pointeur généré (`data/raw/iris.csv.dvc`) :

```yaml
outs:
- md5: 013d0da08d6506664ce640459139176b
  size: 3858
  hash: md5
  path: iris.csv
```

### Remote S3 sur MinIO

```bash
dvc remote add -d storage s3://mlops-dvc
dvc remote modify storage endpointurl http://localhost:9000
dvc remote modify storage use_ssl false
dvc remote modify storage region us-east-1
```

Configuration obtenue (`.dvc/config`, versionnée dans Git, sans aucun secret) :

```ini
[core]
    remote = storage
['remote "storage"']
    url = s3://mlops-dvc
    endpointurl = http://localhost:9000
    use_ssl = false
    region = us-east-1
```

### Synchronisation

```bash
dvc push        # envoie les fichiers vers MinIO
dvc pull        # les récupère
```

## 3. Vérifications (livrable)

`dvc status` (local) puis `dvc status --cloud` avant et après `dvc push` :

![dvc status et dvc status --cloud](docs/captures/dvc_status_cloud.png)

- `dvc status` → **`Data and pipelines are up to date.`** : l'espace de travail correspond aux pointeurs.
- `dvc status --cloud` avant push → `new: models/model.pkl` : le fichier est dans le cache local mais pas encore dans MinIO.
- `dvc status --cloud` après push → **`Cache and remote 'storage' are in sync.`**

> Ces images sont un rendu fidèle des sorties réelles des commandes ; le texte brut est dans [`docs/captures/04_dvc_status_push.txt`](docs/captures/04_dvc_status_push.txt).

## 4. Pipeline DVC et reproductibilité

Le `dvc.yaml` fourni ne fonctionnait pas en l'état, et j'ai fait deux corrections :
- il appelait `train.py` à la racine, alors que le script est dans `src/` ;
- le script plantait si le dossier `models/` n'existait pas (ajout de `os.makedirs`).

J'ai aussi externalisé les hyperparamètres dans `params.yaml` et ajouté une métrique (accuracy sur un jeu de test de 20 %) :

```yaml
stages:
  train:
    cmd: python src/train.py data/raw/iris.csv models/model.pkl
    deps: [src/train.py, data/raw/iris.csv]
    params: [train]
    outs: [models/model.pkl]
    metrics:
      - metrics.json: {cache: false}
```

```text
$ dvc repro
Running stage 'train':
Modèle entraîné et sauvegardé dans models/model.pkl (accuracy test = 0.9000)

$ dvc dag
+-----------------------+
| data/raw/iris.csv.dvc |
+-----------------------+
            *
        +-------+
        | train |
        +-------+
```

`dvc repro` ne relance un stage que si l'une de ses dépendances (code, données, paramètres) a changé : c'est la reproductibilité **en une commande**.

## 5. Deux versions des données (tags v1 et v2)

| Tag | Données | md5 de `iris.csv` |
|---|---|---|
| `v1` | `iris.csv` d'origine (150 lignes) | `013d0da0…` |
| `v2` | doublon exact supprimé (149 lignes) | `6980c344…` |

```bash
# après modification du CSV
dvc add data/raw/iris.csv && dvc repro && dvc push
git commit -am "Données v2" && git tag -a v2 -m "..."
```

```text
$ dvc diff v1 v2
Modified:
    data/raw/iris.csv
    models/model.pkl
```

Contenu réel du bucket MinIO : on y retrouve les deux versions du CSV et les deux modèles, rangés par hash ([`07_contenu_bucket_minio.txt`](docs/captures/07_contenu_bucket_minio.txt)) :

```text
    3858 o  s3://mlops-dvc/files/md5/01/3d0da08d6506664ce640459139176b   <- iris.csv v1
   88433 o  s3://mlops-dvc/files/md5/36/48c37a3a894b6132cb0be407e538c1   <- model.pkl
    3832 o  s3://mlops-dvc/files/md5/69/80c3448b097cbbf594992eb6c82756   <- iris.csv v2
   84561 o  s3://mlops-dvc/files/md5/b7/c663cb6fa464f1cb1a6e91c8e8634b   <- model.pkl
```

## 6. Partage / onboarding : clone neuf + `dvc pull`

Pour simuler une autre machine, j'ai cloné le dépôt depuis GitHub dans un dossier vide, sans aucun cache DVC :

![Clone neuf et dvc pull](docs/captures/clone_neuf_dvc_pull.png)

1. Après `git clone`, `data/raw/` ne contient que `iris.csv.dvc` : les données ne sont pas dans Git.
2. `dvc pull` récupère `iris.csv` et `model.pkl` depuis MinIO ; `dvc status` est à jour.
3. `git checkout v1` puis `dvc pull` / `dvc checkout` → retour à la version v1 des données (151 lignes avec l'en-tête).
4. `git checkout main` puis `dvc checkout` → retour à v2.
5. `rm models/model.pkl && dvc repro` → le modèle est reconstruit en une commande.

## Commandes utiles

| Commande | Rôle |
|---|---|
| `dvc add <path>` | Suivre un fichier ou dossier |
| `dvc push` / `dvc pull` | Envoyer / récupérer les données du remote |
| `dvc status` / `dvc status --cloud` | État local / état par rapport au remote |
| `dvc checkout` | Aligner les données sur les pointeurs du commit courant |
| `dvc repro` | Relancer le pipeline (seulement ce qui a changé) |
| `dvc diff v1 v2` | Différences de données entre deux versions |
| `dvc dag` | Graphe du pipeline |
| `dvc metrics show` | Afficher les métriques |
| `dvc doctor` / `dvc gc -n` | Diagnostic / simulation de nettoyage du cache |

Toutes les sorties brutes sont dans [`docs/captures/`](docs/captures).
