# PokéDeal Scanner

Première version de l'application de suivi Pokémon.

## Fonctionnalités
- Liste de cartes et produits scellés à surveiller.
- Saisie manuelle de prix Cardmarket/Vinted avec livraison.
- Alerte Telegram si le total atteint le seuil cible.
- Historique des relevés en base SQLite.
- Interface installable comme PWA sur Android (HTTPS requis).

## Lancer en local
```bash
pip install -r requirements.txt
uvicorn app:app --reload
```
Puis ouvrir http://127.0.0.1:8000.

## Variables Telegram
Configurer côté serveur `TELEGRAM_BOT_TOKEN` et `TELEGRAM_CHAT_ID`.
Ne jamais publier le token dans le dépôt GitHub.

## Important
Cette version ne récupère pas automatiquement les annonces Cardmarket ou Vinted. Les relevés sont saisis manuellement. Prévoir une base persistante et une authentification avant tout déploiement public. Le stockage SQLite local peut être éphémère sur les hébergements gratuits.
