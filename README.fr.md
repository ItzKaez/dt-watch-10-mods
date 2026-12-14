# DT Watch 10 mods (français)

Patchs de firmware, méthode d'installation et outils pour créer des applis sur la **DTNO.1 DT Watch 10**
(code interne C182 / T66, SoC Actions ATS3085S, Zephyr RTOS, interface Glyphix, appli compagnon **Wear Pro**).

> [!CAUTION]
> **Tu peux bloquer ta montre ou perdre ses données. Tout se fait à tes risques.**
>
> - Rétro-ingénierie non officielle, sans lien avec DTNO.1. Installer un firmware modifié peut annuler la garantie.
> - Testé sur **une seule** DT Watch 10 en firmware **1.55.13** (Wear Pro sur iPhone). Les autres versions et les montres « qui se ressemblent » ne sont **pas** prises en charge. Le script refuse tout fichier qui n'est pas l'OTA officiel 1.55.13 exact.
> - **N'envoie jamais de commande `AT+WRX=...` au hasard.** `AT+WRX=partUpan` **repartitionne et reformate** le stockage sans prévenir : musique, vidéos et partition système cachée (applis, polices, historique santé) ont été effacées sur la montre de test et récupérées depuis une image brute du disque. À éviter aussi : `hideUpan`, `mergeUpan`, `clearInfo`, `nvram`, `sleepData`. Voir [docs/hardware.md](docs/hardware.md).
> - Avant tout, sauvegarde les deux partitions (voir [docs/hardware.md](docs/hardware.md#backups)).
> - L'installation passe par un proxy « man-in-the-middle » sur ton propre téléphone. Retire le proxy et le certificat du téléphone à la fin.

## Ce qui marche

| Modif | Effet | État |
|---|---|---|
| Réveil vibreur | Aucun son. La vibration démarre doucement, monte pendant 30 s, puis donne des impulsions fortes et irrégulières (pour ne pas s'y habituer) jusqu'à 90 s. L'écran reste allumé. | Utilisé tous les jours |
| Appels silencieux | Les appels entrants font seulement **vibrer**, la montre ne joue plus de sonnerie. | Utilisé tous les jours |
| Arrêt par appui long | Le réveil ne s'arrête qu'en gardant le doigt **1,5 s** sur l'écran ; un toucher bref ou un glissement ne fait rien. Le bouton latéral l'arrête toujours. | Testé |
| Dictée vocale | Appli **Dictation** : on touche, on parle jusqu'à 30 s, on retouche, et le texte s'affiche sur la montre. L'audio passe par Wear Pro vers votre propre relais gratuit (Vercel) puis Whisper (Groq). Voir [dictation-relay/](dictation-relay/README.md). | Testé (≈95 % des mots de près, ≈80 % en parlant vite et de loin) |
| Parler à son agent IA | Appli **Hermes** : elle écoute dès qu'elle s'ouvre, on touche pour envoyer ; la réponse de votre propre [Hermes Agent](https://github.com/NousResearch/hermes-agent) (ou de toute API compatible OpenAI) s'affiche sur la montre, page par page, et la conversation garde son contexte. Même relais, route `/api/hermes`. Voir [dictation-relay/](dictation-relay/README.md#talk-to-your-hermes-agent). | Testé (réponse en 5 à 15 s) |
| Applis maison | Écrire ses propres applis Glyphix (JS + un petit langage Python pour les écrans) et les installer avec son propre identifiant. | Testé (compteur, lampe) |

Pas encore fait : curseurs luminosité / volume dans le centre de contrôle (code natif), réveil intelligent selon les phases de sommeil (essai décrit dans [docs/firmware-notes.md](docs/firmware-notes.md), il n'a pas marché).

## Démarrage rapide

```sh
pip install -r requirements.txt
cd firmware
python fetch_official.py                          # OTA officiel depuis le serveur du fabricant, SHA-256 vérifié
python build.py ota_official_V1_55_13.bin -o ota_mod.bin --version-code 0x10001
```

Options : `--no-alarm`, `--no-calls`, `--no-long-press`. Augmente `--version-code` à chaque nouvelle installation.
Ensuite : [docs/install-ota.md](docs/install-ota.md) (en anglais, commandes identiques).

**Revenir à l'origine :** construire avec `--no-alarm --no-calls --no-long-press` et un `--version-code` plus grand, puis l'installer de la même façon.

Aucun firmware officiel, dump ni sauvegarde n'est inclus : chacun télécharge l'OTA officiel depuis le serveur du fabricant.

Licence MIT. DTNO.1, Wear Pro, Actions et Glyphix sont des marques de leurs propriétaires ; ce projet n'a aucun lien avec eux.
