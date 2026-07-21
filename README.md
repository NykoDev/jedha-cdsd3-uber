# Uber Pickups — Hot Zones NYC

Projet de certification Jedha — module *Machine Learning non supervisé*.

Détection des zones de forte demande ("hot zones") pour les pickups Uber à New York, à partir des données de courses 2014, et dashboard interactif pour visualiser ces zones par jour de semaine et par heure.

## Utilisation

1. Télécharger le dataset [Uber Trip Data](https://full-stack-bigdata-datasets.s3.eu-west-3.amazonaws.com/Machine+Learning+non+Supervis%C3%A9/Projects/uber-trip-data.zip) et l'extraire à la racine du projet (dossier `uber-trip-data/`).
2. Créer l'environnement Python :
   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
3. Lancer `notebooks/1-eda-create-dataset14.ipynb` : analyse des données brutes originales et création du dataset nettoyé (`datasets/uber-dataset-in-nyc.csv` et `uber-dataset-in-nyc-4w.csv`) utilisé par la suite.
4. Lancer `notebooks/2-kmeans-clustering.ipynb`, `3-dbscan-clustering.ipynb` et `4-h3-clustering.ipynb` pour comparer les approches de clustering (voir [Approche](#approche)).
5. Lancer le dashboard :
   ```bash
   streamlit run streamlit/app.py
   ```

## Stack

| Couche | Outils |
|---|---|
| Traitement de données | Pandas |
| Clustering | scikit-learn (KMeans, DBSCAN), HDBSCAN |
| Découpage spatial | H3 (grille hexagonale, développée par Uber) |
| Visualisation | Plotly Express |
| Dashboard | Streamlit |

## Structure

```
├── datasets/                   # Datasets nettoyés produits par le notebook 1 (vide)
├── notebooks/
│   ├── Project_Uber_Pickups.ipynb   # Brief du projet (Jedha)
│   ├── 1-eda-create-dataset14.ipynb # EDA + construction du dataset NYC propre
│   ├── 2-kmeans-clustering.ipynb    # Clustering KMeans
│   ├── 3-dbscan-clustering.ipynb    # Clustering DBSCAN / HDBSCAN
│   └── 4-h3-clustering.ipynb        # Clustering par grille H3 (approche retenue pour le dashboard)
├── streamlit/
│   └── app.py                  # Dashboard interactif des hot zones
└── requirements.txt
```

## Approche

Trois méthodes de clustering sont comparées pour identifier les hot zones à un créneau donné (jour de semaine × heure) :

- **KMeans** — nombre de clusters `k` choisi via la méthode du coude et le score de silhouette ; couvre bien la ville mais impose une forme de zones peu naturelle.
- **DBSCAN / HDBSCAN** — clustering par densité, distance Haversine (les coordonnées GPS sont converties en radians, `eps` exprimé en kilomètres) ; `eps` optimal recherché via un k-distance plot.
- **H3** — grille hexagonale hiérarchique (Uber) : chaque pickup est assigné à une cellule hexagonale d'une résolution donnée. Pas de critère statistique pour choisir la résolution (contrairement au coude ou au k-distance plot) : le choix se fait sur la surface moyenne d'un hexagone (résolution 9 retenue pour le dashboard).

## Dashboard

`streamlit/app.py` affiche les hot zones sur une carte de NYC (grille H3, résolution 9) à partir du dataset `uber-dataset-in-nyc-4w.csv` (4 semaines complètes, pour éviter les biais de mois partiels). Filtres disponibles : jour de la semaine, heure, seuil minimum de pickups par zone.
