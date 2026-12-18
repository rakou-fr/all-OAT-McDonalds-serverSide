# OAT Live Monitor

Dashboard de supervision temps réel des indicateurs opérationnels **OAT (Operational Assessment Tool)** pour un réseau multi-restaurants (conçu pour piloter jusqu'à **15 restaurants simultanément**).

Pensé pour un affichage continu sur écran mural en restaurant (**Mode TV sans scroll**) tout en offrant des outils d'analyse et de comparaison avancés pour les managers (**Mode Groupé** et **Mode Versus**).

## Aperçu

![Aperçu du Dashboard OAT Live Monitor](./doc/1.png)
![Aperçu du Dashboard OAT Live Monitor mode Versus](./doc/2.png)

## Fonctionnalités principales

### 1. Deux modes de visualisation complémentaires

* **Mode Groupé (Haute fidélité OAT)** : Reproduit l'écran OAT officiel de chaque restaurant avec un code couleur dynamique selon les seuils opérationnels (vert / orange / rouge) :

  * **Temps globaux** : OEPE & R2P (`sec` + `produit/cmd`).

  * **Temps cuisine** : Lignes **L1 à L4** (nombre de sandwichs, Initiation, Assemblage).

  * **Canaux de service R2P** : Kiosk, Caisse, Drive Piéton, Click & Collect, LAD, McCafé.

* **Mode Versus (Confrontation)** : Tableau comparatif KPI par KPI entre les restaurants sélectionnés, avec mise en évidence automatique du **meilleur temps**.

### 2. Filtrage dynamique & Mise en page intelligente

* Sélection libre des **restaurants** à afficher (1 à 15) et de chaque **KPI** individuellement.

* **Adaptation automatique des cartes** : masquer un canal ou une ligne supprime la colonne correspondante et réalloue l'espace aux indicateurs restants.

* **Grille auto-scalée sans scroll (`100vh`)** : la disposition (nombre de colonnes/lignes) et la taille des polices s'ajustent en temps réel à la taille de l'écran et au nombre de restaurants actifs grâce aux **CSS Container Queries (`@container` + `cqw`)**.

### 3. Mode TV (Écran restaurant)

* Bascule en plein écran en un clic.

* Masque les filtres et maximise la lisibilité à distance.

* **Persistance complète (`localStorage`)** : les restaurants sélectionnés, les KPI cochés, le mode d'affichage et la configuration API sont mémorisés localement pour que l'écran redémarre directement sur la bonne vue.

## Architecture technique

```
src/
├── constants/
│   └── kpis.js                 # Source de vérité des KPI (groupes, unités, seuils d'alerte)
├── services/
│   └── github.js               # Client API REST GitHub (dépôt privé) + fallback mode démo
├── components/
│   ├── Header.jsx              # Barre de contrôle (Groupé/Versus, Filtres, Mode TV, Refresh)
│   ├── FilterPanel.jsx         # Sélection multi-restaurants et KPI par groupe
│   ├── GroupedView.jsx         # Calcul dynamique de la grille sans scroll
│   ├── RestaurantOatCard.jsx   # Carte OAT responsive via CSS Container Queries (@container)
│   ├── VersusView.jsx          # Tableau comparatif avec détection du meilleur temps
│   ├── KpiCard.jsx             # Composant atomique d'indicateur
│   └── SettingsModal.jsx       # Configuration sécurisée du dépôt GitHub privé
└── App.jsx                     # État global, auto-refresh (3 min) et persistance
```

### Stack utilisée

* **Frontend** : [React](https://react.dev/) + [Vite](https://vite.dev/)

* **Style & Layout** : [Tailwind CSS v4](https://tailwindcss.com/) + CSS Container Queries (`@container`)

* **Icônes** : [`@phosphor-icons/react`](https://phosphoricons.com/)

* **Ingestion de données** : API REST GitHub (Fine-grained Personal Access Token en **lecture seule**)

## Flux de données (GitHub comme backend temps réel léger)

Le dashboard n'utilise pas de serveur backend dédié : il consomme directement un dépôt GitHub privé alimenté par des scripts de collecte.

```
restaurants/
├── 0106/
│   ├── info.json      # Métadonnées du restaurant (nom, ville, zone)
│   ├── latest.json    # Dernier relevé OAT (timestamp + tous les KPI)
│   └── history.json   # Historique des relevés
├── 0107/
│   └── ...
```

1. **Auto-découverte** : l'application liste dynamiquement le dossier `restaurants/` via `GET /repos/{owner}/{repo}/contents/restaurants`. Ajouter un nouveau restaurant ne nécessite aucune modification du code.

2. **Récupération parallèle** : les fichiers `info.json`, `latest.json` et `history.json` sont chargés en parallèle (`Promise.all`) avec l'en-tête `Accept: application/vnd.github.raw+json`.

3. **Auto-refresh** : actualisation automatique toutes les **3 minutes** (optimisé pour rester largement sous la limite GitHub de 5 000 requêtes/heure même avec 15 restaurants).

4. **Mode Démo** : tant qu'aucun token n'est configuré, l'application fonctionne hors ligne avec des données simulées.

## Installation & Démarrage

```bash
# 1. Cloner le dépôt
git clone https://github.com/<owner>/<repo>.git
cd oat-dashboard-client-bigmac

# 2. Installer les dépendances
npm install

# 3. Lancer le serveur de développement
npm run dev
```

### Connexion au dépôt privé (via l'interface)

1. Créer un **Fine-grained Personal Access Token** sur GitHub avec **uniquement** la permission `Contents: Read-only` sur le dépôt de données.

2. Cliquer sur l'icône **Paramètres** en haut à droite du dashboard.

3. Renseigner `Owner`, `Nom du repository` et le `Token` (`github_pat_...`), puis enregistrer.

## Évolutions envisagées

### Administration & Supervision du parc (Dashboard privé)
* **Suivi des versions logicielles** : remontée automatique de la version déployée sur chaque installation (collecteur et client) pour faciliter le contrôle du parc et le déploiement des mises à jour.
* **Monitoring de disponibilité (UP/DOWN)** : suivi en temps réel de l'état de chaque machine pour identifier instantanément les postes hors ligne.
* **Gestion à distance via SSH** : administration, maintenance et diagnostic des machines directement depuis un dashboard d'administration privé.

### Interface & Déploiement
* Thème sombre dédié au Mode TV en environnement lumineux.
* Packaging bureau Windows (`.exe`) via **Tauri** pour un déploiement simplifié sur les écrans restaurants.
* Application mobile compagnon pour la consultation rapide par les managers.