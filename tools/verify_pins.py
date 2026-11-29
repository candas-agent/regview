"""Check regview/f1_pins.py against ST's official pin data (STM32_open_pin_data, BSD-3-Clause).

Downloads the CubeMX XML files of the STM32F103RC (LQFP64) and STM32F103VC (LQFP100) into
tools/.pindata/ (not committed), then compares:
  1. the package pin order (LQFP64, LQFP100),
  2. the alternate function pins of each remap value (AF_PINS),
  3. the ADC channel pins (ADC_CHANNEL_PINS).
Exit code 0 when everything matches.
"""

import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from regview import f1_pins  # noqa: E402

REPO = "https://raw.githubusercontent.com/STMicroelectronics/STM32_open_pin_data/master/mcu/"
FILES = {
    "LQFP64": "STM32F103R(C-D-E)Tx.xml",
    "LQFP100": "STM32F103V(C-D-E)Tx.xml",
    "GPIO": "IP/GPIO-STM32F103xC_gpio_v1_0_Modes.xml",
}
NS = {"st": "http://dummy.com"}
CACHE = Path(__file__).resolve().parent / ".pindata"

# ST names the remap of a signal with the HAL macro that selects it. Value written in AFIO_MAPR:
REMAP_VALUES = {
    "TIM1_PARTIAL": 1, "TIM1_ENABLE": 3,
    "TIM2_PARTIAL_1": 1, "TIM2_PARTIAL_2": 2, "TIM2_ENABLE": 3,
    "TIM3_PARTIAL": 2, "TIM3_ENABLE": 3,
    "USART3_PARTIAL": 1, "USART3_ENABLE": 3,
    "CAN1_2": 2, "CAN1_3": 3,
}


def fetch(name):
    CACHE.mkdir(exist_ok=True)
    path = CACHE / Path(name).name
    if not path.exists():
        with urllib.request.urlopen(REPO + quote(name)) as response:
            path.write_bytes(response.read())
    return ET.parse(path).getroot()


def remap_value(macro):
    """'__HAL_AFIO_REMAP_TIM1_PARTIAL' -> 1. One-bit remaps (..._ENABLE) are 1."""
    key = macro.replace("__HAL_AFIO_REMAP_", "")
    if key in REMAP_VALUES:
        return REMAP_VALUES[key]
    if key.endswith("_ENABLE"):
        return 1
    raise ValueError(f"remap inconnu : {macro}")


def check_package(package, root):
    errors = 0
    st = {}
    for pin in root.findall("st:Pin", NS):
        position = int(pin.get("Position"))
        name = pin.get("Name").split("-")[0]  # "PD0-OSC_IN" -> "PD0"
        st[position] = (name, pin.get("Type"))
    mine = f1_pins.PACKAGES[package]
    if len(st) != len(mine):
        print(f"  {package} : {len(st)} broches chez ST, {len(mine)} dans f1_pins")
        errors += 1
    for position, name in enumerate(mine, 1):
        st_name, st_type = st.get(position, ("absente", None))
        if st_type == "I/O" or name.startswith("P") and name[1] in "ABCDE":
            ok = st_name == name
        else:  # power and system pins: ST writes "VSS", we write "VSS_4": compare the prefix
            ok = name.split("_")[0].rstrip("-+") == st_name.split("_")[0].rstrip("-+") or name == "NC"
        if not ok:
            print(f"  {package} broche {position} : ST {st_name} ({st_type}), f1_pins {name}")
            errors += 1
    return errors


def st_af_table(gpio_root):
    """(peripheral, remap value, signal) -> set of pins, from ST's GPIO modes file."""
    table = {}
    for pin in gpio_root.findall("st:GPIO_Pin", NS):
        pin_name = pin.get("Name").split("-")[0]  # "PA0-WKUP" -> "PA0"
        for signal in pin.findall("st:PinSignal", NS):
            signal_name = signal.get("Name")
            for block in signal.findall("st:RemapBlock", NS):
                periph = block.get("Name").rsplit("_REMAP", 1)[0]
                if block.get("DefaultRemap") == "true":
                    value = 0
                else:
                    macro = block.find("st:SpecificParameter/st:PossibleValue", NS).text
                    value = remap_value(macro)
                table.setdefault((periph, value, signal_name), set()).add(pin_name)
    return table


def st_signals(package_root):
    """pin -> set of signal names, from the package file (signals without remap included)."""
    return {pin.get("Name").split("-")[0]: {s.get("Name") for s in pin.findall("st:Signal", NS)}
            for pin in package_root.findall("st:Pin", NS)}


def check_af(gpio_root, package_root):
    errors = 0
    remapped = st_af_table(gpio_root)
    signals = st_signals(package_root)
    for periph, remaps in f1_pins.AF_PINS.items():
        for value, table in remaps.items():
            for signal, pin in table.items():
                key = (periph, value, signal)
                st_pins = remapped.get(key)
                if st_pins is None:
                    # Signals without any remap option are only listed in the package file
                    has_remap = any(k[0] == periph and k[2] == signal for k in remapped)
                    if not has_remap and value == 0 and signal in signals.get(pin, set()):
                        continue
                    print(f"  {periph} remap {value} {signal} : f1_pins {pin}, introuvable chez ST")
                    errors += 1
                elif pin not in st_pins:
                    print(f"  {periph} remap {value} {signal} : f1_pins {pin}, ST {sorted(st_pins)}")
                    errors += 1
    return errors


def check_adc(package_root):
    errors = 0
    signals = st_signals(package_root)
    for channel, pin in f1_pins.ADC_CHANNEL_PINS.items():
        names = signals.get(pin, set())
        if not any(s.startswith("ADC") and s.endswith(f"_IN{channel}") for s in names):
            print(f"  ADC IN{channel} : f1_pins {pin}, signaux ST de {pin} : {sorted(names)}")
            errors += 1
    return errors


def main():
    roots = {key: fetch(name) for key, name in FILES.items()}
    errors = 0
    for package in ("LQFP64", "LQFP100"):
        print(f"Brochage {package}")
        errors += check_package(package, roots[package])
    print("Fonctions alternatives et remaps")
    errors += check_af(roots["GPIO"], roots["LQFP100"])
    print("Canaux ADC")
    errors += check_adc(roots["LQFP100"])
    print("OK : tout correspond" if errors == 0 else f"{errors} différence(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
