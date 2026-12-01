# 🎓 Plateforme de Recrutement, Stages et Opportunités

> Projet ERP **Odoo 19 + n8n** — ISG Sousse · Gestion des Technologies de l'Information

Un site web qui met en relation les étudiants de l'ISG avec des entreprises partenaires :
l'étudiant consulte les offres et postule en ligne, l'entreprise publie ses offres et suit
les candidatures, l'école gère les conventions de stage. Deux **workflows n8n** automatisent
le score de compatibilité des candidatures et la génération des conventions en PDF.

---

## 👩‍💻 L'équipe

| Membre | Rôle |
| --- | --- |
| **Lina Ben Khalifa** (cheffe d'équipe) | Dépôt GitHub, Docker, validation des Pull Requests, diagrammes, rapport, présentation |
| **Fatma Ben Dhaou** | Configuration des modules natifs Odoo, site web, formulaire de candidature |
| **Maryem Boubaker** | Module personnalisé `isg_stage_management` (modèles, vues, portail, sécurité) |
| **Asma Ben Salah** | Workflows n8n n°1 (score) et n°2 (convention PDF) |

## 🧱 Architecture

```mermaid
flowchart LR
    NAV([Navigateur]) -->|8069| ODOO
    NAV -->|5678| N8N
    subgraph DOCKER[Docker Compose]
        ODOO["Odoo 19<br/>odoo:19.0"]
        DB[("PostgreSQL 16<br/>postgres:16")]
        N8N["n8n<br/>n8nio/n8n:1.121.3"]
    end
    ODOO -->|"1 · webhook"| N8N
    N8N -->|"2 · API (JSON-RPC / XML-RPC)"| ODOO
    ODOO -->|"3 · SQL"| DB
```

| Service | Image | Adresse | Rôle |
| --- | --- | --- | --- |
| Odoo | `odoo:19.0` | <http://localhost:8069> | Application ERP, site web, module personnalisé |
| PostgreSQL | `postgres:16` | `db:5432` (réseau Docker uniquement) | Base de données d'Odoo |
| n8n | `n8nio/n8n:1.121.3` | <http://localhost:5678> | Workflows d'automatisation |

> ⚠️ La version de n8n est **figée** sur `1.121.3` pour que toute l'équipe travaille dans
> les mêmes conditions. Ne la changez pas sans l'accord de la cheffe d'équipe.

---

## 🚀 Démarrage rapide

### 1. Prérequis (à installer une seule fois)

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows / macOS) ou Docker Engine + Compose (Linux) — **lancé et actif**
- [Git](https://git-scm.com/downloads)
- [Visual Studio Code](https://code.visualstudio.com/) avec les extensions *Docker* et *Python*

### 2. Récupérer le projet et le lancer

```bash
git clone https://github.com/<COMPTE-GITHUB>/projet-erp-recrutement.git
cd projet-erp-recrutement
docker compose up -d
```

La première fois, Docker télécharge les images (2 à 3 minutes).

### 3. Vérifier que tout marche

```bash
docker compose ps
```

Les trois services (`db`, `odoo`, `n8n`) doivent afficher **running** (ou **Up**).
Puis ouvrez :

- <http://localhost:8069> → la page de création de base de données Odoo
- <http://localhost:5678> → la page de création de compte n8n

### 4. Initialiser Odoo (une seule fois par PC)

Sur <http://localhost:8069>, remplir le formulaire **exactement** ainsi
(les mêmes valeurs pour toute l'équipe, sinon les workflows n8n ne se connecteront pas) :

| Champ | Valeur |
| --- | --- |
| Master Password | `master_password_123` |
| Database Name | `db_projet` |
| Email | `admin@projet.com` |
| Password | `admin` |
| Country | Tunisie |
| Demo data | **décoché** |

Cliquer sur **Create database**, puis installer les applications : **Recrutement**, **Site Web**,
**CRM**, **Employés**, **Contacts** et **Discussion**.

### 5. Initialiser n8n (une seule fois par PC)

1. Sur <http://localhost:5678>, créer un compte administrateur **local** (e-mail et mot de passe au choix).
2. Aller dans **Credentials → Add credential → Odoo API**. Donnez-lui le nom **`Odoo ISG`** (en haut de la fenêtre) : les workflows exportés dans `workflows/` le retrouveront ainsi chez toutes. Puis saisir :

| Champ | Valeur |
| --- | --- |
| Site URL | `http://odoo:8069` *(le nom du service Docker, pas `localhost`)* |
| Database Name | `db_projet` |
| Username | `admin@projet.com` |
| Password | `admin` |

3. Cliquer sur **Save** : le voyant vert confirme que n8n est connecté à Odoo.

### 🔐 Identifiants de test

Ce sont des identifiants **de développement, valables uniquement en local** (`localhost`).
Ils n'ouvrent rien sur Internet. N'y mettez jamais un vrai mot de passe.

---

## 📁 Structure du dépôt

```text
projet-erp-recrutement/
├── docker-compose.yml        # Les 3 services (Odoo, PostgreSQL, n8n)
├── config/
│   └── odoo.conf             # Configuration d'Odoo
├── custom_addons/            # Nos modules Odoo (isg_stage_management...)
├── workflows/                # Exports .json des workflows n8n
├── docs/
│   └── diagrammes/           # Cas d'utilisation et BPMN (SVG + PNG)
├── .github/
│   └── pull_request_template.md
├── .gitignore
├── .gitattributes
└── README.md
```

## 🔀 Travailler en équipe (Git)

**Règle d'or : on ne pousse jamais directement sur `main`.** Chaque tâche = une branche = une Pull Request relue par Lina.

```bash
git pull origin main                       # 1. récupérer le travail des autres
git checkout -b feature/nom-de-ma-tache    # 2. créer sa branche
# ... travailler ...
git add .                                  # 3. préparer
git commit -m "feat: description claire"   #    enregistrer
git push origin feature/nom-de-ma-tache    # 4. envoyer, puis ouvrir la Pull Request sur GitHub
```

Noms de branches conseillés : `feature/odoo-site-web` (Fatma), `feature/module-isg-stage` (Maryem),
`feature/n8n-workflow-1` et `feature/n8n-workflow-2` (Asma), `feature/diagrammes` (Lina).

Messages de commit : `feat:` (nouveauté), `fix:` (correction), `docs:` (documentation), `chore:` (maintenance).

**Workflow n8n** : dans n8n, menu **⋮ → Download** (export) puis enregistrer le `.json` dans `workflows/`. Les identifiants (credentials) ne sont pas exportés : chaque membre recrée le sien, avec le même nom `Odoo ISG`.

**Configuration Odoo** (offres, étapes, site web) : elle est stockée dans la base de données de chaque PC, pas dans Git. Pour la partager, sauvegarder la base depuis <http://localhost:8069/web/database/manager> (*Backup*) et déposer le fichier sur le Drive de l'équipe ; les autres le restaurent (*Restore*).
**Module Odoo** : le code va dans `custom_addons/`, puis `docker compose restart odoo` ou *Applications → Mettre à jour*.

⚠️ **Fichier `config/odoo.conf`** : après avoir utilisé le gestionnaire de bases d'Odoo, Odoo peut réécrire ce fichier (mot de passe chiffré, commentaires supprimés). Avant chaque `git add .`, vérifier avec `git status`. Si `config/odoo.conf` apparaît comme modifié, ne pas l'envoyer : `git restore config/odoo.conf`.

## 🧰 Choix techniques

| Sujet | Choix |
| --- | --- |
| **IA (workflow n°1)** | API **Gemini** (Google AI Studio) pour extraire du CV les compétences, les études, la ville et les langues. Solution de rechange : Mistral. Si l'IA est indisponible, le workflow utilise les compétences saisies dans le formulaire. |
| **Données de test** | **CV fictifs uniquement** (y compris pour la démo) : les requêtes de l'offre gratuite peuvent servir à entraîner les modèles. |
| **Clés et mots de passe** | Clé d'API et mot de passe d'application e-mail : **uniquement dans les credentials de n8n**, jamais dans Git, le README ou un document. |
| **E-mails** | Un compte Gmail dédié au projet (adresse donnée par Lina, mot de passe d'application transmis en message privé), utilisé par n8n en SMTP. |
| **Fuseau horaire** | `Africa/Tunis`, déjà réglé dans `docker-compose.yml` (`GENERIC_TIMEZONE` et `TZ`). |
| **Version de n8n** | `n8nio/n8n:1.121.3`, figée : ne pas la changer sans l'accord de la cheffe d'équipe. |

## 🛠️ Commandes Docker utiles

| Commande | Effet |
| --- | --- |
| `docker compose up -d` | Démarre les services en arrière-plan |
| `docker compose ps` | Affiche l'état des services |
| `docker compose logs -f odoo` | Suit les messages d'Odoo (Ctrl+C pour quitter) |
| `docker compose restart odoo` | Redémarre Odoo (après un changement de code Python) |
| `docker compose stop` | Arrête sans rien supprimer |
| `docker compose down` | Arrête et supprime les conteneurs, **garde les données** |
| `docker compose down -v` | ⚠️ Supprime aussi les données (bases Odoo, comptes n8n) |

## 🩹 Dépannage rapide

| Problème | Solution |
| --- | --- |
| `Cannot connect to the Docker daemon` | Lancer Docker Desktop et attendre qu'il soit actif |
| `port is already allocated` (8069 ou 5678) | Un autre programme utilise ce port : l'arrêter, ou changer le premier nombre (`"8070:8069"`) |
| Odoo affiche une erreur de base de données | `docker compose logs db` puis `docker compose restart odoo` |
| Mon module n'apparaît pas dans Odoo | Activer le mode développeur, puis *Applications → Mettre à jour la liste des applications* |
| n8n n'arrive pas à joindre Odoo | Utiliser `http://odoo:8069` et non `http://localhost:8069` |
| `git status` montre `config/odoo.conf` modifié | Odoo l'a réécrit : ne pas l'envoyer, lancer `git restore config/odoo.conf` |

## 📐 Modélisation

| Diagramme | Aperçu |
| --- | --- |
| Cas d'utilisation | [`docs/diagrammes/01_cas_utilisation.png`](docs/diagrammes/01_cas_utilisation.png) |
| BPMN — vue d'ensemble | [`docs/diagrammes/02_bpmn_vue_ensemble.png`](docs/diagrammes/02_bpmn_vue_ensemble.png) |
| BPMN — candidature et score (workflow n°1) | [`docs/diagrammes/03_bpmn_candidature_score.png`](docs/diagrammes/03_bpmn_candidature_score.png) |
| BPMN — convention de stage (workflow n°2) | [`docs/diagrammes/04_bpmn_convention.png`](docs/diagrammes/04_bpmn_convention.png) |

![Cas d'utilisation](docs/diagrammes/01_cas_utilisation.png)

![BPMN — vue d'ensemble](docs/diagrammes/02_bpmn_vue_ensemble.png)

---

<sub>ISG Sousse — Projet final de Gestion des Technologies de l'Information · Enseignant : M. Wahbi Saied</sub>
