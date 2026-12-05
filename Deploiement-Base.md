# Horolith — déploiement réel sur Base (mainnet)

Date : 5 décembre 2026

- Réseau : Base (ID 8453)
- Contrat Horolith : `0x03261fB0a46Bd41da7Ea33af52a94e7100f63eBc`
- Transaction de déploiement : `0xf575ab3a7408adbb27f3c78df200edcabf16046e1b34a08a1e5b6531d58196be`
- Bloc : 66423524 (statut : réussi)
- Déployé depuis, et créateur à vie : `0x4Bf25Af80437B2a8c2175B876489d3d9FCE9A802`
- Constructeur : créateur = l'adresse ci-dessus ; fabrique Uniswap v2 = `0x8909Dc15e40173Ff4699343b6eB8132c65e18eC6` ; WETH = `0x4200000000000000000000000000000000000006`
- Compilation : solc 0.8.26, EVM cancun, optimiseur 200 runs, OpenZeppelin 5.1.0 (fichier unique `remix/Horolith_remix.sol`)
- Vérification : correspondance exacte sur Sourcify et Blockscout
- Coût du déploiement : environ 0,0007 ETH

## Adresses lues sur le contrat

| Lecture | Jeton | Adresse |
| --- | --- | --- |
| `unit(0)` | hSEC (Seconde) | `0xbAdeF1454AC82889610d629993FAD20DDddd315a` |
| `unit(1)` | hMIN (Minute) | `0x3D1aD178525A2456F826bD1acf67Bb17ed479A03` |
| `unit(2)` | hHOUR (Heure) | `0x9F922C8b23BaE08b3935f7D3Dc382DbAA4F57FA2` |
| `unit(3)` | hDAY (Jour) | `0x913104aa046C24232a6c6AD31D9A43Df06b6C775` |
| `unit(4)` | hMONTH (Mois) | `0x3fb8BbEf83791FcFeFBafd5eCE4B2293b95b9f78` |
| `unit(5)` | HORO (Année) | `0xFe43eC4447FE446aF69B93a0A555ac59E28c2EdB` |
| `officialPair()` | Paire hSEC/WETH (vide) | `0xaEc11BC552e4786b97973027c150e04BCDC66886` |

Les jetons n'ont pas de décimales : 1 hSEC = 1 seconde.

## Règle du créateur (rappel)

La dernière seconde de chaque minute (secondes UTC multiples de 60 moins 1) revient au créateur, pour toujours, soit 1/60. Elle s'accumule d'elle-même ; `payCreator()` (que n'importe qui peut appeler) la crée sur l'adresse du créateur. `creatorDue()` donne le montant dû.

## Aucune promesse de valeur

Le créateur n'apporte qu'une liquidité symbolique d'environ un euro. Aucun prix n'est garanti ni soutenu. Le contrat est immuable : personne ne peut le modifier.

## Liquidité symbolique (5 décembre 2026)

- Paire Uniswap v2 hSEC/WETH `0xaEc11BC552e4786b97973027c150e04BCDC66886` : liquidité initiale de **26 hSEC + 0,000025 ETH** (environ 3 centimes), ajoutée via l'interface Uniswap.
- Prix de départ : environ 1 040 000 hSEC pour 1 ETH, soit un peu plus de 0,001 $ le hSEC, proche du coût de fabrication d'une seconde (les frais de Base). Un prix de départ nettement plus haut aurait permis à des robots de créer des secondes et de vider la paire.
- Jetons LP (25 494 097) gardés dans le portefeuille du créateur ; 1 000 unités sont bloquées pour toujours par Uniswap v2.
- L'autorisation de hSEC donnée au routeur Uniswap (`0x4752ba5DBc23f44D87826276BF6Fd6b1C372aD24`) a été remise à 0 après l'ajout.
- Prévu : ajouter un peu de liquidité chaque jour, au prix de la paire du moment. Aucun prix n'est garanti ni défendu.
- MetaMask peut afficher une alerte « adresse à risque » sur le jeton (jeton neuf, code non reconnu comme open source par les services d'analyse). Le jeton est celui du contrat ci-dessus.
