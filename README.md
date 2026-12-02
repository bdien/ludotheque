# site

[https://ludotheque.fly.dev/](https://ludotheque.fly.dev/)

# Developpement

## Prerequisites

- Python: [uv](https://docs.astral.sh/uv/getting-started/installation/)
- TypeScript: [pnpm](https://pnpm.io/fr/)
- Node 16+

## Serveur

Le serveur est en Python 3.15+ avec FastAPI, peewee.

Pour lancer les tests: `uv run pytest`
Pour lancer le serveur: `uv run task api`

## WebUI

La webUI est en React 18+, MaterialUI 5+.

Pour installer les dependances: `pnpm install`
Pour lancer le serveur: `uv run task webui`

### Types des réponses API

Les modèles de réponse Pydantic enregistrés dans `src/scripts/export_types.py` sont
convertis directement en types TypeScript, sans OpenAPI ni serveur en cours
d'exécution.

Après une modification du modèle Python, lancer `uv run task api-types` et
committer le fichier généré `src/webui/src/api/generated.ts`.

`uv run task api-types-check` vérifie que le fichier est à jour sans le modifier.
Cette vérification et le contrôle des types TypeScript sont exécutés en CI.

## Fichiers hors projets

Des fichiers supplémentaires sont nécessaires, notamment les images des jeux.

La base de données sera créée au premier lancement.
