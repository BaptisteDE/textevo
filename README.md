# textevo — évolution de la température vs historique

Application Dash/Plotly affichant, pour un lieu donné (latitude/longitude),
l'évolution de la température extérieure sur les 12 derniers mois glissants
(pas hebdomadaire), comparée à tout l'historique disponible sur
[Open-Meteo](https://open-meteo.com) (API archive gratuite, depuis 1940).

## Lecture du graphique

- **Lignes fines gris clair** : chaque année historique complète.
- **Ligne noire pleine** : moyenne inter-années, par semaine, du mode d'agrégation
  hebdomadaire choisi (moyenne / minimum / maximum, menu déroulant).
- **Lignes pointillées gris foncé** : percentiles 5 et 95 (par semaine).
- **Ligne rouge épaisse** : les 12 derniers mois glissants (aujourd'hui à droite).

L'axe des semaines est "tourné" pour toujours se terminer sur la semaine en
cours (voir `data/processing.py::rotated_week_order`), ce qui permet de
comparer directement l'année glissante à chaque année civile historique.

## Lancement local

```bash
python -m venv .venv
. .venv/Scripts/activate  # ou source .venv/bin/activate sous Linux/Mac
pip install -r requirements-dev.txt
pytest
python app.py
```

Puis ouvrir http://localhost:8050, saisir une latitude/longitude et cliquer
sur "Afficher / Rafraîchir".

## Lancement avec Docker

```bash
docker compose up --build
```

Le cache des données météo (fichiers Parquet, un par lieu) est persisté dans
un volume Docker nommé (`weather-cache`), monté sur `/data/cache`.

## Configuration

Voir `.env.example` pour les variables d'environnement disponibles
(répertoire de cache, année de début d'historique, seuils de couverture
statistique, etc.).

## Tests

```bash
pytest
```

Tous les tests sont hors-ligne (aucun appel réseau réel vers Open-Meteo,
les fonctions HTTP/cache sont mockées).
