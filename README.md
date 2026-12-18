# CCTP Analyzer

Application Streamlit locale pour gérer des projets, extraire le texte de CCTP PDF/DOCX et produire des analyses assistées par LLM avec références aux passages sources.

## Fonctionnalités

- Comptes locaux avec mots de passe hachés via `scrypt` et projets isolés par propriétaire.
- Création, modification, recherche et suppression de projets.
- Import de PDF/DOCX avec contrôle du format, de la taille et de la structure DOCX.
- Extraction de texte page par page pour les PDF ; pagination inconnue pour les DOCX.
- Détection heuristique de PDF probablement scannés et documents DOCX comportant des images.
- Découpage en sections, historique des analyses, exigences, risques, ambiguïtés et tableau de bord.
- Fournisseurs IA interchangeables : OpenAI, Gemini, Ollama et API compatibles OpenAI.
- Vérification que chaque citation retournée existe exactement dans le passage source.
- Comparaison facultative à une offre/référence ; sans pièce de comparaison, aucun statut de conformité n’est généré.
- Exports PDF, Word et Excel.
- Schéma de données SQLAlchemy et migrations Alembic.

## Installation locale

Python 3.11 ou supérieur est requis.

### Windows (PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
streamlit run app.py
```

### Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
streamlit run app.py
```

La première ouverture applique automatiquement les migrations et crée la base SQLite sous `data/`. Créez ensuite un compte depuis l’écran d’accueil.

## Configuration du LLM

Modifiez `.env`. Ne versionnez jamais ce fichier et ne placez pas de clé API dans le code.

### OpenAI

```dotenv
CCTP_LLM_PROVIDER=openai
CCTP_LLM_MODEL=gpt-4o-mini
CCTP_LLM_API_KEY=votre-cle
```

### Gemini

```dotenv
CCTP_LLM_PROVIDER=gemini
CCTP_LLM_MODEL=gemini-2.0-flash
CCTP_LLM_API_KEY=votre-cle
```

### Ollama local

```dotenv
CCTP_LLM_PROVIDER=ollama
CCTP_LLM_MODEL=llama3.1
CCTP_LLM_BASE_URL=http://localhost:11434/v1
```

Le nom du modèle et la compatibilité JSON dépendent du fournisseur/modèle configuré. Les erreurs de réseau et de format sont signalées dans l’interface. Les documents sont transmis au fournisseur configuré lors d’une analyse : vérifiez les règles de confidentialité applicables avant d’utiliser un service externe.

Autres paramètres : `CCTP_DATA_DIR` (répertoire local des données), `CCTP_MAX_UPLOAD_MB` (limite par fichier, 25 Mo par défaut) et `CCTP_LLM_TIMEOUT_SECONDS`.

## Migrations

L’application exécute `alembic upgrade head` au démarrage. Pour faire évoluer le schéma :

```bash
alembic revision --autogenerate -m "description"
alembic upgrade head
```

Relisez toute migration générée avant de la valider.

## Tests

```bash
python -m pytest -q
```

Les tests utilisent une base SQLite en mémoire et des documents de test générés localement ; aucun appel à un fournisseur IA externe n’est effectué.

## Organisation

```text
app.py                    Entrée Streamlit et authentification locale
pages/                    Projets, analyses et tableau de bord
core/                     Configuration et connexion SQLite
models/                   Entités SQLAlchemy
repositories/             Accès aux données
services/                 Cas d’usage et règles métier
ai/                       Contrat LLM, prompts et fournisseurs
document_processing/      Validation, extraction et découpage PDF/DOCX
exports/                  Génération PDF, DOCX et XLSX
migrations/               Versions Alembic
tests/                    Tests unitaires et d’intégration
data/                     Base et documents locaux (non versionnés)
```

## Limites et précautions

- La détection des scans est heuristique ; l’OCR n’est pas encore intégré. Un document scanné sans couche texte nécessite un OCR externe avant analyse.
- `python-docx` ne fournit pas une pagination fiable ; les références DOCX indiquent la section et l’extrait, sans inventer de numéro de page.
- Les comparaisons trop volumineuses sont tronquées à un contexte limité ; l’absence d’une exigence dans ce contexte devient « À vérifier », jamais « Non spécifié ».
- Les extraits générés par l’IA sont contrôlés par correspondance exacte avec le texte extrait ; tout extrait non retrouvé est écarté et signalé.
- Les résultats sont des aides à la revue, pas une validation juridique ou technique définitive.
- Cette version vise une instance locale ou une petite équipe. Elle ne remplace pas un déploiement multi-instance avec stockage objet, contrôle d’accès d’entreprise, sauvegardes et gestion opérationnelle renforcée.
