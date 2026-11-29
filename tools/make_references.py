"""Write references/*.json: the expected pin functions of known hoverboard boards.

Source: EFeru/hoverboard-firmware-hack-FOC, Inc/defines.h (STM32F103RCT6 boards).
"expect" is matched against the decoded pin:
  - a signal name (TIM8_CH1, TIM1_CH1N, USART2_TX...): that signal must be active on the pin,
  - "ADC": the pin is in an ADC sequence,
  - "GPIO_OUT": the pin is a general purpose output,
  - "INPUT": the pin is an input (any pull, with or without EXTI).
"""

import json
from pathlib import Path

COMMON = [
    ("PC6", "TIM8_CH1", "Gauche phase U haute"),
    ("PA7", "TIM8_CH1N", "Gauche phase U basse"),
    ("PC7", "TIM8_CH2", "Gauche phase V haute"),
    ("PB0", "TIM8_CH2N", "Gauche phase V basse"),
    ("PC8", "TIM8_CH3", "Gauche phase W haute"),
    ("PB1", "TIM8_CH3N", "Gauche phase W basse"),
    ("PA8", "TIM1_CH1", "Droite phase U haute"),
    ("PB13", "TIM1_CH1N", "Droite phase U basse"),
    ("PA9", "TIM1_CH2", "Droite phase V haute"),
    ("PB14", "TIM1_CH2N", "Droite phase V basse"),
    ("PA10", "TIM1_CH3", "Droite phase W haute"),
    ("PB15", "TIM1_CH3N", "Droite phase W basse"),
    ("PB5", "INPUT", "Gauche Hall U"),
    ("PB6", "INPUT", "Gauche Hall V"),
    ("PB7", "INPUT", "Gauche Hall W"),
    ("PC10", "INPUT", "Droite Hall U"),
    ("PC11", "INPUT", "Droite Hall V"),
    ("PC12", "INPUT", "Droite Hall W"),
    ("PC0", "ADC", "Gauche courant DC"),
    ("PA0", "ADC", "Gauche courant U"),
    ("PC3", "ADC", "Gauche courant V"),
    ("PC1", "ADC", "Droite courant DC"),
    ("PC4", "ADC", "Droite courant U"),
    ("PC5", "ADC", "Droite courant V"),
    ("PB2", "GPIO_OUT", "LED"),
]

VARIANTS = {
    0: [
        ("PC2", "ADC", "Tension batterie (DC link)"),
        ("PA4", "GPIO_OUT", "Buzzer"),
        ("PA5", "GPIO_OUT", "Maintien alimentation (OFF)"),
        ("PA1", "INPUT", "Bouton marche"),
        ("PA12", "INPUT", "Détection chargeur"),
    ],
    1: [
        ("PA1", "ADC", "Tension batterie (DC link)"),
        ("PC13", "GPIO_OUT", "Buzzer"),
        ("PC15", "GPIO_OUT", "Maintien alimentation (OFF)"),
        ("PB9", "INPUT", "Bouton marche"),
        ("PA11", "INPUT", "Détection chargeur"),
    ],
}

# Cable connectors to the side boards: used by the original firmware, optional in the FOC firmware.
OPTIONAL = [
    ("PA2", "USART2_TX", "Câble gauche TX"),
    ("PA3", "USART2_RX", "Câble gauche RX"),
    ("PB10", "USART3_TX", "Câble droit TX"),
    ("PB11", "USART3_RX", "Câble droit RX"),
]


def main():
    out_dir = Path(__file__).resolve().parent.parent / "references"
    out_dir.mkdir(exist_ok=True)
    for variant, pins in VARIANTS.items():
        entries = [{"pin": p, "expect": e, "label": l} for p, e, l in COMMON + pins]
        entries += [{"pin": p, "expect": e, "label": l, "optional": True} for p, e, l in OPTIONAL]
        data = {
            "name": f"Hoverboard RCT6, BOARD_VARIANT {variant}",
            "source": "EFeru/hoverboard-firmware-hack-FOC, Inc/defines.h",
            "pins": entries,
        }
        path = out_dir / f"hoverboard-rct6-variant{variant}.json"
        path.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"écrit {path.name}")


if __name__ == "__main__":
    main()
