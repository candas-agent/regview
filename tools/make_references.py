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
    ("PC6", "TIM8_CH1", "Left phase U high"),
    ("PA7", "TIM8_CH1N", "Left phase U low"),
    ("PC7", "TIM8_CH2", "Left phase V high"),
    ("PB0", "TIM8_CH2N", "Left phase V low"),
    ("PC8", "TIM8_CH3", "Left phase W high"),
    ("PB1", "TIM8_CH3N", "Left phase W low"),
    ("PA8", "TIM1_CH1", "Right phase U high"),
    ("PB13", "TIM1_CH1N", "Right phase U low"),
    ("PA9", "TIM1_CH2", "Right phase V high"),
    ("PB14", "TIM1_CH2N", "Right phase V low"),
    ("PA10", "TIM1_CH3", "Right phase W high"),
    ("PB15", "TIM1_CH3N", "Right phase W low"),
    ("PB5", "INPUT", "Left Hall U"),
    ("PB6", "INPUT", "Left Hall V"),
    ("PB7", "INPUT", "Left Hall W"),
    ("PC10", "INPUT", "Right Hall U"),
    ("PC11", "INPUT", "Right Hall V"),
    ("PC12", "INPUT", "Right Hall W"),
    ("PC0", "ADC", "Left current DC"),
    ("PA0", "ADC", "Left current U"),
    ("PC3", "ADC", "Left current V"),
    ("PC1", "ADC", "Right current DC"),
    ("PC4", "ADC", "Right current U"),
    ("PC5", "ADC", "Right current V"),
    ("PB2", "GPIO_OUT", "LED"),
]

VARIANTS = {
    0: [
        ("PC2", "ADC", "Battery voltage (DC link)"),
        ("PA4", "GPIO_OUT", "Buzzer"),
        ("PA5", "GPIO_OUT", "Power latch (OFF)"),
        ("PA1", "INPUT", "Power button"),
        ("PA12", "INPUT", "Charger detection"),
    ],
    1: [
        ("PA1", "ADC", "Battery voltage (DC link)"),
        ("PC13", "GPIO_OUT", "Buzzer"),
        ("PC15", "GPIO_OUT", "Power latch (OFF)"),
        ("PB9", "INPUT", "Power button"),
        ("PA11", "INPUT", "Charger detection"),
    ],
}

# Cable connectors to the side boards: used by the original firmware, optional in the FOC firmware.
OPTIONAL = [
    ("PA2", "USART2_TX", "Left cable TX"),
    ("PA3", "USART2_RX", "Left cable RX"),
    ("PB10", "USART3_TX", "Right cable TX"),
    ("PB11", "USART3_RX", "Right cable RX"),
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
        print(f"wrote {path.name}")


if __name__ == "__main__":
    main()
