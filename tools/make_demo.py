"""Write snapshots/demo-rct6.json: a SYNTHETIC snapshot to try the UI without hardware.

The configuration imitates a hoverboard RCT6 board (BOARD_VARIANT 0) running a FOC firmware.
It is not read from a real chip.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from regview import probe, stm32f1 as f1  # noqa: E402

blocks = {addr: [0] * n for addr, n in f1.read_plan()}


def write(addr, value):
    for base, words in blocks.items():
        if base <= addr < base + 4 * len(words):
            words[(addr - base) // 4] = value & 0xFFFFFFFF
            return
    raise KeyError(hex(addr))


def set_bits(addr, value):
    for base, words in blocks.items():
        if base <= addr < base + 4 * len(words):
            words[(addr - base) // 4] |= value
            return
    raise KeyError(hex(addr))


# --- Chip: STM32F103 high density, 256 KB, read protected, core in HardFault after attach
write(f1.DBGMCU_IDCODE, 0x10036414)
write(f1.FLASH_SIZE, 256)
write(f1.FLASH_OBR, 0x03FFFFFE)  # RDPRT = 1, WDG_SW = 1
write(f1.DHCSR, 0x00030000 | (1 << 19))  # lockup
write(f1.ICSR, 3)
write(f1.CFSR + 4, 0x40000000)  # HFSR.FORCED

# --- Clocks: HSE 8 MHz x9 = 72 MHz, APB1 /2, ADC /6
write(f1.RCC, (1 << 0) | (1 << 1) | (1 << 16) | (1 << 17) | (1 << 24) | (1 << 25))
write(f1.RCC + 0x04, (2 << 2) | (2 << 0) | (4 << 8) | (2 << 14) | (1 << 16) | (7 << 18))
for name in ["DMA1", "AFIO", "GPIOA", "GPIOB", "GPIOC", "GPIOD", "ADC1", "ADC2", "TIM1", "TIM8",
             "TIM6", "USART2", "USART3"]:
    reg, bit = f1.CLOCK_ENABLE[name]
    set_bits(f1.RCC + {"AHBENR": 0x14, "APB2ENR": 0x18, "APB1ENR": 0x1C}[reg], 1 << bit)

# --- GPIO: start from the reset state (floating inputs)
for base in f1.GPIO_BASE.values():
    write(base, 0x44444444)
    write(base + 4, 0x44444444)

CFG = {"analog": 0x0, "in_float": 0x4, "in_pull": 0x8, "out_pp": 0x2, "af_pp": 0xB, "af_od": 0xF}


def pin(name, kind, odr=None):
    port, n = name[1], int(name[2:])
    word = blocks[f1.GPIO_BASE[port]]  # CRL, CRH, IDR, ODR
    index = 0 if n < 8 else 1
    shift = 4 * (n % 8)
    word[index] = (word[index] & ~(0xF << shift)) | (CFG[kind] << shift)
    if odr is not None:
        word[3] = (word[3] & ~(1 << n)) | (odr << n)


for p in ["PC6", "PC7", "PC8", "PA7", "PB0", "PB1", "PA8", "PA9", "PA10", "PB13", "PB14", "PB15"]:
    pin(p, "af_pp")
for p in ["PB5", "PB6", "PB7", "PC10", "PC11", "PC12"]:
    pin(p, "in_float")
for p in ["PC0", "PA0", "PC3", "PC1", "PC4", "PC5", "PC2"]:
    pin(p, "analog")
pin("PB2", "out_pp", 1)
pin("PA4", "out_pp", 0)
pin("PA5", "out_pp", 1)
pin("PA1", "in_pull", 0)
pin("PA12", "in_pull", 1)
pin("PA2", "af_pp")
pin("PA3", "in_float")
pin("PB10", "af_pp")
pin("PB11", "in_float")
write(f1.GPIO_BASE["A"] + 8, (1 << 5) | (1 << 12) | (1 << 13) | (1 << 14))
write(f1.GPIO_BASE["B"] + 8, (1 << 2) | (0b011 << 5) | (1 << 11))
write(f1.GPIO_BASE["C"] + 8, 0b101 << 10)

# --- Timers TIM1 / TIM8: 16 kHz center-aligned PWM, PWM1 on CH1-3, dead time 48 ticks
for name, cnt in (("TIM1", 812), ("TIM8", 1530)):
    base = f1.TIMER_BASE[name]
    write(base + 0x00, 1 | (1 << 5) | (1 << 7))             # CEN, CMS=1, ARPE
    write(base + 0x04, 2 << 4)                              # TRGO = update
    write(base + 0x18, (6 << 4) | (1 << 3) | (6 << 12) | (1 << 11))
    write(base + 0x1C, (6 << 4) | (1 << 3) | (6 << 12))
    write(base + 0x20, 0x0555)                              # CC1E/CC1NE .. CC3E/CC3NE
    write(base + 0x24, cnt)
    write(base + 0x28, 0)
    write(base + 0x2C, 2250)
    write(base + 0x30, 1)
    write(base + 0x34, 1125)
    write(base + 0x38, 900)
    write(base + 0x3C, 1350)
    write(base + 0x40, 2249)
    write(base + 0x44, (1 << 15) | 48)                      # MOE, DTG = 48
write(f1.TIMER_BASE["TIM8"] + 0x0C, 1)                      # UIE

# --- TIM6: 4 kHz periodic interrupt, toggles the buzzer GPIO (PA4) -> 2 kHz tone
tim6 = f1.TIMER_BASE["TIM6"]
write(tim6 + 0x00, 1)
write(tim6 + 0x0C, 1)
write(tim6 + 0x2C, 72_000_000 // 4000 - 1)

# --- SysTick: 1 kHz tick from HCLK
write(f1.SYSTICK, 0b111)
write(f1.SYSTICK + 4, 72_000 - 1)

# --- ADC1 + ADC2: dual regular simultaneous, triggered by TIM8 TRGO (remapped EXTI11), DMA
set_bits(f1.AFIO + 0x04, (1 << 18) | (1 << 20))
adc1, adc2 = f1.ADC_BASE["ADC1"], f1.ADC_BASE["ADC2"]
write(adc1 + 0x04, (6 << 16) | (1 << 8))                    # DUALMOD = 6, SCAN
write(adc1 + 0x08, 1 | (1 << 8) | (6 << 17) | (1 << 20))   # ADON, DMA, EXTSEL=6, EXTTRIG
write(adc1 + 0x2C, 4 << 20)                                  # 5 conversions
write(adc1 + 0x34, 10 | (0 << 5) | (13 << 10) | (12 << 15) | (16 << 20))
write(adc1 + 0x0C, (2 << 0) | (2 << 6) | (2 << 9) | (7 << 18))
write(adc1 + 0x10, 2)
write(adc2 + 0x04, 1 << 8)
write(adc2 + 0x08, 1 | (6 << 17) | (1 << 20))
write(adc2 + 0x2C, 4 << 20)
write(adc2 + 0x34, 11 | (14 << 5) | (15 << 10) | (12 << 15) | (12 << 20))
write(adc2 + 0x0C, (2 << 3) | (2 << 12) | (2 << 15) | (2 << 6))

# --- DMA1 channel 1: ADC1_DR -> SRAM, 32-bit, circular, 5 transfers
dma1 = f1.DMA_BASE["DMA1"]
write(dma1 + 0x08, 1 | (1 << 1) | (1 << 5) | (1 << 7) | (2 << 8) | (2 << 10) | (2 << 12))
write(dma1 + 0x0C, 5)
write(dma1 + 0x10, adc1 + 0x4C)
write(dma1 + 0x14, 0x20000A40)
blocks[0x20000A40] = [2048 | (2041 << 16), 2051 | (2046 << 16), 2045 | (2052 << 16),
                      2731 | (2729 << 16), 1890 | (2731 << 16)]

# --- USART2 / USART3: 115200 baud, RX interrupt
for name in ("USART2", "USART3"):
    base = f1.USART_BASE[name]
    write(base + 0x08, 0x138)                                # 36 MHz / 312.5
    write(base + 0x0C, (1 << 13) | (1 << 5) | (1 << 3) | (1 << 2))

# --- NVIC: TIM8 update, DMA1 channel 1, USART2, USART3
for irq, prio in ((44, 0), (11, 1), (54, 2), (38, 3), (39, 3)):
    set_bits(f1.NVIC_ISER + 4 * (irq // 32), 1 << (irq % 32))
    set_bits(f1.NVIC_IPR + (irq & ~3), (prio << 4) << (8 * (irq % 4)))

out = Path(__file__).resolve().parent.parent / "snapshots" / "demo-rct6.json"
probe.save_snapshot(out, blocks, {"label": "DÉMO synthétique (pas une vraie carte)", "package": "LQFP64",
                                  "hse_hz": 8e6, "synthetic": True})
print(f"écrit {out}")
