# Horolith — Proof of Time

> Chaque seconde naît une fois. Si personne ne l'attrape, elle est perdue pour toujours.

Contrat pour le réseau **Base**, en Solidity 0.8.26. Aucun administrateur, aucune pause, aucune fonction cachée : une fois déployé, personne ne peut le modifier.

## Contenu du dossier

| Fichier | Rôle |
| --- | --- |
| `src/Horolith.sol` | Le cœur : robinet à secondes, condensation, pionniers, robinets par palier, maturation, file d'ancienneté, Année forgée hors calendrier, part du créateur, paire officielle |
| `src/HorolithUnit.sol` | Les six jetons (hSEC, hMIN, hHOUR, hDAY, hMONTH, HORO) : ERC-20 sans décimales, maturation, refus des envois au contrat |
| `src/HorolithCalendar.sol` | Le calendrier du protocole : 360 jours publics (12 mois de 30 jours) et les jours hors calendrier, en heure UTC |
| `test/test_horolith.py` | 27 tests sur une EVM locale |
| `remix/Horolith_remix.sol` | Version en un seul fichier, pour déployer avec Remix (même code que `src/`) |
| `test/helpers/TestHelpers.sol` | Contrats **réservés aux tests**, jamais déployés |
| `lib/openzeppelin-contracts/` | Les 5 fichiers d'OpenZeppelin 5.1.0 utilisés (licence MIT) |

## Les règles, telles que codées

1. **Robinet à secondes** : à chaque bloc, le premier appel à `catchSeconds()` reçoit les secondes de ce bloc (au plus 2 sur Base). Les secondes plus anciennes ne seront jamais créées, et l'événement `SecondsLost` en garde la trace. Une tentative perdue renvoie 0 sans échouer : ici, c'est une course ouverte, la première transaction exécutée gagne.
2. **Condensation** irréversible avec `condense(palier, nombre, ingrédients)` : 60 Secondes = 1 Minute, 60 Minutes = 1 Heure, 24 Heures = 1 Jour, 30 Jours = 1 Mois, 12 Mois = 1 Année (un Horolith).
3. **Pionniers** : un palier s'ouvre la première fois qu'on le crée à partir du palier juste en dessous. Ensuite, on peut y condenser depuis n'importe quelle unité inférieure et mélanger les unités. Le pionnier est inscrit pour toujours (`tierInfo`).
4. **Robinets par palier, à l'ancienneté** : 1 Minute par heure, 1 Heure par jour, 1 Jour par mois, 1 Mois par an. Toutes les 120 secondes d'un jour public, 21 secondes sont réservées aux paliers actifs (2 Minutes, 5 Heures, 4 Jours, 10 Mois) : le total reste exactement une seconde par seconde. *Les secondes se chassent, les unités s'attendent* : pendant la fenêtre d'un lot (la période qui suit celle qui l'a produit), les détenteurs mûrs s'inscrivent avec `participate(palier)`, quand ils veulent et dans n'importe quel ordre. À la fermeture, le lot va à celui qui détient l'unité depuis le plus longtemps ; `settle(palier)` le verse (n'importe qui peut l'appeler, et `participate` le fait aussi). Gagner remet la maturation à zéro : le gagnant repart en fin de file. Celui qui ne détient plus l'unité au moment du versement perd le lot. Sans candidat, le lot est perdu.
5. **Maturation** : pour s'inscrire à un robinet de palier, il faut détenir l'unité depuis une période de ce robinet (1 heure, 1 jour, 30 jours, 365 jours). Elle démarre quand l'adresse commence à détenir l'unité et repart de zéro après chaque gain. **Recevoir des unités en plus ne la remet pas à zéro** : personne ne peut bloquer un rival en lui envoyant une unité. S'envoyer son propre solde ne la remet pas à zéro non plus. Elle ne bloque jamais les échanges.
6. **Année** : pas de robinet. Elle se forge **seulement pendant les jours hors calendrier**, et **une seule Année dans le monde entier par année civile** (UTC). Le forgeron de chaque année est inscrit pour toujours (`yearForger`).
7. **La seconde du fondateur et le calendrier** : la dernière seconde de chaque minute (UTC) revient au créateur, **pour toujours** : 1 seconde sur 60. Elle n'appartient jamais au robinet à secondes et personne n'a besoin de l'attraper : elle s'accumule toute seule, et `payCreator()` verse au créateur, en hSEC, tout ce qui est dû (n'importe qui peut l'appeler, le créateur seul reçoit, le montant ne peut pas changer). Les secondes 1 à 59 de chaque minute sont pour tout le monde. Le calendrier compte 360 jours publics (12 mois de 30 jours), puis 5 jours hors calendrier (6 les années bissextiles), les seuls où l'Année peut être forgée ; hors la seconde du fondateur, ils vont entièrement au robinet à secondes.
8. **Paire officielle** : la paire hSEC/WETH est créée vide sur Uniswap v2 au déploiement et son adresse est inscrite (`officialPair`). Le contrat n'y met aucune liquidité. Rien n'empêche d'autres marchés d'exister : c'est simplement celle que le contrat reconnaît.

Toutes les règles sont aussi expliquées en commentaires dans le code, en anglais. Une version anglaise de ce README est dans `README.en.md`.

## Lancer les tests

Il faut Node.js et Python 3.

```bash
npm install
pip install "eth-tester[py-evm]" web3
node compile.js src/Horolith.sol test/helpers/TestHelpers.sol
python test/test_horolith.py
```

Résultat attendu : `27/27 tests reussis`.

Avec Foundry, `forge build` compile le projet tel quel. Pour une première analyse de sécurité automatique : `slither .`

## Ce qu'il faut savoir, sans détour

- **Le robinet à secondes est une course, les robinets de palier non.** Les secondes iront surtout à des robots : c'est le minerai. Pour les unités, la vitesse ne sert à rien : seule l'ancienneté compte.
- **Une adresse mûre n'est pas une personne.** Quelqu'un qui répartit 10 Minutes sur 10 adresses a 10 places dans la file. Chaque place immobilise une vraie unité : ça revient à jouer au prorata de ce qu'on tient, dans l'ordre d'ancienneté.
- **Une seconde sur 60 est au créateur, pour toujours** : la dernière de chaque minute, soit environ 1,67 % de tout le temps créé, qu'elle soit attrapée ou non. C'est la seule part réservée ; il n'y a pas d'administrateur, et la règle est écrite dans le code. Le créateur est aussi un détenteur comme les autres dans les files.
- **L'émission dépend de l'activité** : une seconde n'existe que si quelqu'un l'attrape dans son bloc.
- **Aucune promesse de valeur.** Le créateur n'apporte qu'une liquidité symbolique (environ un euro) sur la paire officielle. Toute liquidité supplémentaire vient des participants qui croient au projet. Aucun prix n'est garanti, soutenu ou défendu, et le créateur ne vend rien.

## Déployer

Le constructeur prend trois paramètres : l'adresse du **créateur** (qui recevra la seconde du fondateur), la **fabrique Uniswap v2** et le **WETH**.

**1. D'abord sur le réseau de test Base Sepolia** (gratuit), sans paire (`0x0`) :

```bash
forge create src/Horolith.sol:Horolith --rpc-url https://sepolia.base.org --account <ton-compte-foundry> --broadcast --constructor-args <adresse_createur> 0x0000000000000000000000000000000000000000 0x4200000000000000000000000000000000000006
```

**2. Puis sur Base**, avec la paire officielle :

| Paramètre | Adresse sur Base |
| --- | --- |
| Fabrique Uniswap v2 | `0x8909Dc15e40173Ff4699343b6eB8132c65e18eC6` |
| WETH | `0x4200000000000000000000000000000000000006` |

```bash
forge create src/Horolith.sol:Horolith --rpc-url https://mainnet.base.org --account <ton-compte-foundry> --broadcast --verify --constructor-args <adresse_createur> 0x8909Dc15e40173Ff4699343b6eB8132c65e18eC6 0x4200000000000000000000000000000000000006
```

Utilise un compte chiffré de Foundry (`cast wallet import`) : ne colle jamais ta clé privée en clair dans une commande, et ne la donne à personne.

Après le déploiement, les adresses des six jetons se lisent avec `unit(0)` à `unit(5)`.

## Déploiement réel (Base, mainnet)

Déployé le 5 décembre 2026 sur Base (ID 8453), avec Remix et MetaMask :

- Contrat Horolith : `0x03261fB0a46Bd41da7Ea33af52a94e7100f63eBc`
- Transaction de déploiement : `0xf575ab3a7408adbb27f3c78df200edcabf16046e1b34a08a1e5b6531d58196be` (bloc 66423524)
- Créateur : `0x4Bf25Af80437B2a8c2175B876489d3d9FCE9A802` (inscrit pour toujours)
- Constructeur : fabrique Uniswap v2 = `0x8909Dc15e40173Ff4699343b6eB8132c65e18eC6`, WETH = `0x4200000000000000000000000000000000000006`
- Paire officielle hSEC/WETH (créée vide, sans aucune liquidité) : `0xaEc11BC552e4786b97973027c150e04BCDC66886`
- Compilation : solc 0.8.26, EVM cancun, optimiseur 200 ; fichier unique `remix/Horolith_remix.sol`
- Code vérifié (correspondance exacte) sur Sourcify et Blockscout
- Détails et adresses des six jetons : `Deploiement-Base.md`

Les adresses ci-dessus sont les seules officielles. Toute autre adresse portant le même nom n'est pas liée à ce projet.

## Répétition (Base Sepolia, ancienne règle)

Une répétition a eu lieu sur le réseau de test Base Sepolia (ID 84532), contrat `0x5f05a795B85F89597342D784D9b93Dd410F9b242`. Elle portait l'ancienne règle du créateur, depuis remplacée ; elle n'a aucune valeur. Détails : `Deploiement-Sepolia.md`.

## Ce qui reste à faire

- [ ] Lancer `slither .`
- [ ] Créer, si on le souhaite, la liquidité symbolique (environ un euro) sur la paire officielle.

*Une seconde passée ne revient jamais. Ici, elle laisse une trace.*
