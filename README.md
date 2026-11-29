# regview

Vue graphique, en direct, de la configuration des périphériques d'un STM32F1 lue par SWD,
même sur une puce protégée en lecture (RDP1) : brochage sur le boîtier, chronogrammes PWM,
séquences ADC, arbre d'horloge, interruptions, registres bruts.

Le firmware n'est jamais lu (impossible en RDP1) : seuls les registres des périphériques,
du cœur et les buffers DMA en SRAM sont lus. Rien n'est écrit dans la puce.

## Installation

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\python.exe" -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Utilisation

Sans matériel (démo synthétique animée) :

```powershell
.\.venv\Scripts\python.exe run.py --demo
```

Sur une carte, via ST-Link :

```powershell
.\.venv\Scripts\python.exe run.py --package LQFP100
```

Options utiles : `--package LQFP64|LQFP100`, `--hse 8e6` (quartz supposé),
`--swd-khz 1000`, `--no-probe` (seulement les snapshots), `--once LABEL` (lit une fois,
enregistre `snapshots/LABEL.json` et quitte).

## Branchement sûr

- **Pas de batterie, moteurs débranchés.** Carte alimentée uniquement par le 3,3 V du ST-Link :
  les drivers de grille ne sont pas alimentés, donc une PWM restée active ne peut rien faire.
- SWDIO, SWCLK, GND, 3,3 V. NRST n'est pas nécessaire : la connexion se fait sans reset
  (`connect_mode=attach`), avec la cible générique `cortex_m` et `auto_unlock` désactivé
  (pyOCD ne fera jamais d'effacement de masse).
- En RDP1, la connexion du debugger bloque l'accès à la flash : le firmware peut partir en
  HardFault juste après. Le bandeau orange l'indique ; la configuration lue est celle du moment.

## Comparer deux cartes

1. Carte A branchée : bouton **Snapshot**, nom par ex. `rct6-carte1`.
2. Carte B branchée : **Comparer avec** → `rct6-carte1.json`. Les broches qui diffèrent
   sont entourées en rouge et listées.

**Comparer avec → Réf. hoverboard-rct6-variant0/1** vérifie le brochage attendu par
hoverboard-firmware-hack-FOC (`Inc/defines.h`) et indique où est parti un signal manquant
(ex. « TIM1_CH1 → trouvé sur PE9 »).

## Limites

- Une entrée flottante utilisée en GPIO simple (capteurs Hall lus par polling, par exemple)
  ressemble à une broche libre : seul son niveau qui change la trahit (repère ⟳, colonne
  « Activité »). Idem pour une sortie basculée dans une interruption (buzzer) : le lien
  entre le timer et la broche ne se lit pas dans les registres, il se déduit de l'activité.
  Si le firmware plante à la connexion (RDP1), ces broches cessent de bouger.
- Les registres qui ont un effet de bord à la lecture ne sont pas lus : ADC_DR, USART_SR/DR,
  TIM_DMAR. Les valeurs ADC viennent des registres injected et des buffers DMA.
- La fréquence du quartz HSE ne se lit pas : elle est supposée (`--hse`).
- Familles prises en charge : STM32F1 haute densité (et GD32F10x, même brochage).
  GD32F1x0 : à venir.

## Fichiers

- `regview/stm32f1.py` : quoi lire, et le décodage des registres.
- `regview/f1_pins.py` : brochages LQFP64/LQFP100, tables de fonctions alternatives et remaps.
- `regview/probe.py` : lecture SWD (pyOCD) et snapshots JSON.
- `regview/server.py` : serveur web local et ligne de commande.
- `web/` : l'interface.
- `tools/make_references.py`, `tools/make_demo.py` : génèrent les références et la démo.
- `tools/verify_pins.py` : compare `f1_pins.py` (brochages, remaps, canaux ADC) aux données
  officielles de ST ([STM32_open_pin_data](https://github.com/STMicroelectronics/STM32_open_pin_data),
  BSD-3-Clause), téléchargées dans `tools/.pindata/`. À relancer après toute modification des tables.
