# Horolith — déploiement de répétition sur Base Sepolia (testnet)

Date : 5 décembre 2026

> **Attention** : ce déploiement porte l'**ancienne** règle du créateur (90 061 secondes fermées par an, `payCreator(année)`). Elle a été remplacée le jour même par la **seconde du fondateur** (la dernière seconde de chaque minute, `payCreator()` sans argument). Cette adresse n'est donc plus à jour ; le vrai lancement et la répétition suivante utiliseront le nouveau code (`remix/Horolith_remix.sol`).

- Réseau : Base Sepolia (ID 84532)
- Adresse du contrat Horolith : `0x5f05a795B85F89597342D784D9b93Dd410F9b242`
- Transaction de déploiement : `0x5db8b9f34c2e7ce92b2db1e7f6672ba79d7977c761e3743f80f24533b10b0930`
- Bloc : 67736704
- Déployé depuis (et « créateur » du test) : `0x4Bf25Af80437B2a8c2175B876489d3d9FCE9A802` (portefeuille de test)
- Arguments du constructeur : créateur = l'adresse ci-dessus ; factory Uniswap = `0x0000000000000000000000000000000000000000` (pas de paire sur Sepolia) ; WETH = `0x4200000000000000000000000000000000000006`
- Compilation : solc 0.8.26, EVM cancun, optimiseur 200 runs, OpenZeppelin 5.1.0 (fichier unique `Horolith_remix.sol`)
- Vérification du code : réussie sur Sourcify et Blockscout (pas sur Etherscan/Basescan : clé API non fournie)
- Coût : environ 0,001 ETH de test

## Prochaines étapes de test
1. `catchSeconds()` : attraper des secondes du robinet à secondes.
2. `condense(tier, count, ingredients)` : condenser 60 secondes en 1 minute, etc.
3. Observer `timeSaved`, les événements `SecondsLost`, la maturation, puis `participate` / `settle` sur les robinets de paliers.
4. Noter tout comportement inattendu avant le vrai lancement sur Base.

## Premiers tests (5 décembre 2026)
- `catchSeconds()` appelé 2 fois depuis le portefeuille de test : 2 secondes attrapées à chaque appel, `timeSaved` = 4.
- Jeton hSEC (secondes) : `0xCa91f0D7E7bcF6ae3c4866fBD489C50B2f58275B` (obtenu avec `unit(0)`). À importer dans MetaMask pour voir le solde.
- Les transactions ont été confirmées sans frais visibles pour le portefeuille (solde resté à 0,004 ETH) : elles ont été relayées par un tiers (probablement le service de frais pris en charge de MetaMask).
- Remix ne montre pas toujours l'avancement : la confirmation arrive dans la notification de MetaMask, quelques secondes plus tard.
