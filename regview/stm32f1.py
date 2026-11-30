"""STM32F1 (and GD32F10x) register map: what to read, and how to decode it.

Everything is decoded from a "snapshot": a dict {address: [32-bit words]} filled by a reader.
The snapshot is the only input, so a saved snapshot can be replayed and decoded again later.

Only registers without read side effects are read. Skipped on purpose:
  - ADC_DR (reading it clears the EOC flag the firmware may wait for),
  - USART_SR/DR (reading them clears RX flags),
  - TIM_DMAR (reading it triggers a DMA burst access).
"""

from . import f1_pins

# ---------------------------------------------------------------------------
# Addresses
# ---------------------------------------------------------------------------

GPIO_BASE = {"A": 0x40010800, "B": 0x40010C00, "C": 0x40011000, "D": 0x40011400, "E": 0x40011800}
SWD_PINS = ("PA13", "PA14")
TIMER_BASE = {
    "TIM1": 0x40012C00, "TIM8": 0x40013400,
    "TIM2": 0x40000000, "TIM3": 0x40000400, "TIM4": 0x40000800, "TIM5": 0x40000C00,
    "TIM6": 0x40001000, "TIM7": 0x40001400,
}
BASIC_TIMERS = ("TIM6", "TIM7")  # no channels: time base only (periodic interrupt, DAC trigger)
# NVIC interrupts of each timer
TIMER_IRQS = {
    "TIM1": ("TIM1_BRK", "TIM1_UP", "TIM1_TRG_COM", "TIM1_CC"),
    "TIM8": ("TIM8_BRK", "TIM8_UP", "TIM8_TRG_COM", "TIM8_CC"),
    "TIM2": ("TIM2",), "TIM3": ("TIM3",), "TIM4": ("TIM4",), "TIM5": ("TIM5",),
    "TIM6": ("TIM6",), "TIM7": ("TIM7",),
}
ADC_BASE = {"ADC1": 0x40012400, "ADC2": 0x40012800, "ADC3": 0x40013C00}
USART_BASE = {
    "USART1": 0x40013800, "USART2": 0x40004400, "USART3": 0x40004800,
    "UART4": 0x40004C00, "UART5": 0x40005000,
}
I2C_BASE = {"I2C1": 0x40005400, "I2C2": 0x40005800}
SPI_BASE = {"SPI1": 0x40013000, "SPI2": 0x40003800, "SPI3": 0x40003C00}
DMA_BASE = {"DMA1": 0x40020000, "DMA2": 0x40020400}
DMA_CHANNELS = {"DMA1": 7, "DMA2": 5}

RCC = 0x40021000
AFIO = 0x40010000
EXTI = 0x40010400
FLASH_OBR = 0x4002201C
DAC = 0x40007400
DBGMCU_IDCODE = 0xE0042000
FLASH_SIZE = 0x1FFFF7E0
DHCSR = 0xE000EDF0
ICSR = 0xE000ED04
CFSR = 0xE000ED28
NVIC_ISER = 0xE000E100
NVIC_IPR = 0xE000E400
SYSTICK = 0xE000E010  # CSR, RVR, CVR, CALIB

SRAM_START = 0x20000000
SRAM_END = 0x20010000  # 64 KB max on high-density F103

# Clock enable bits: peripheral -> (register name, bit)
CLOCK_ENABLE = {
    "DMA1": ("AHBENR", 0), "DMA2": ("AHBENR", 1),
    "AFIO": ("APB2ENR", 0),
    "GPIOA": ("APB2ENR", 2), "GPIOB": ("APB2ENR", 3), "GPIOC": ("APB2ENR", 4),
    "GPIOD": ("APB2ENR", 5), "GPIOE": ("APB2ENR", 6),
    "ADC1": ("APB2ENR", 9), "ADC2": ("APB2ENR", 10), "TIM1": ("APB2ENR", 11),
    "SPI1": ("APB2ENR", 12), "TIM8": ("APB2ENR", 13), "USART1": ("APB2ENR", 14), "ADC3": ("APB2ENR", 15),
    "TIM2": ("APB1ENR", 0), "TIM3": ("APB1ENR", 1), "TIM4": ("APB1ENR", 2), "TIM5": ("APB1ENR", 3),
    "TIM6": ("APB1ENR", 4), "TIM7": ("APB1ENR", 5), "WWDG": ("APB1ENR", 11),
    "SPI2": ("APB1ENR", 14), "SPI3": ("APB1ENR", 15),
    "USART2": ("APB1ENR", 17), "USART3": ("APB1ENR", 18), "UART4": ("APB1ENR", 19), "UART5": ("APB1ENR", 20),
    "I2C1": ("APB1ENR", 21), "I2C2": ("APB1ENR", 22), "USB": ("APB1ENR", 23), "CAN": ("APB1ENR", 25),
    "PWR": ("APB1ENR", 28), "DAC": ("APB1ENR", 29),
}

# Interrupt numbers of the high-density STM32F103
IRQ_NAMES = [
    "WWDG", "PVD", "TAMPER", "RTC", "FLASH", "RCC", "EXTI0", "EXTI1", "EXTI2", "EXTI3", "EXTI4",
    "DMA1_Ch1", "DMA1_Ch2", "DMA1_Ch3", "DMA1_Ch4", "DMA1_Ch5", "DMA1_Ch6", "DMA1_Ch7", "ADC1_2",
    "USB_HP_CAN_TX", "USB_LP_CAN_RX0", "CAN_RX1", "CAN_SCE", "EXTI9_5", "TIM1_BRK", "TIM1_UP",
    "TIM1_TRG_COM", "TIM1_CC", "TIM2", "TIM3", "TIM4", "I2C1_EV", "I2C1_ER", "I2C2_EV", "I2C2_ER",
    "SPI1", "SPI2", "USART1", "USART2", "USART3", "EXTI15_10", "RTCAlarm", "USBWakeUp", "TIM8_BRK",
    "TIM8_UP", "TIM8_TRG_COM", "TIM8_CC", "ADC3", "FSMC", "SDIO", "TIM5", "SPI3", "UART4", "UART5",
    "TIM6", "TIM7", "DMA2_Ch1", "DMA2_Ch2", "DMA2_Ch3", "DMA2_Ch4_5",
]

# ---------------------------------------------------------------------------
# Read plan: (address, number of 32-bit words)
# ---------------------------------------------------------------------------


def read_plan():
    """Blocks of registers to read for one snapshot."""
    plan = [
        (DBGMCU_IDCODE, 1), (FLASH_SIZE, 1), (FLASH_OBR, 2),
        (DHCSR, 1), (ICSR, 1), (CFSR, 2),
        (RCC, 8), (AFIO, 8), (EXTI, 4), (DAC, 1),
        (NVIC_ISER, 2), (NVIC_IPR, 15), (SYSTICK, 3),
    ]
    plan += [(base, 4) for base in GPIO_BASE.values()]       # CRL, CRH, IDR, ODR
    for name, base in TIMER_BASE.items():
        plan.append((base, 12 if name in BASIC_TIMERS else 18))  # CR1 .. ARR, or CR1 .. BDTR (before DMAR)
    plan += [(base, 19) for base in ADC_BASE.values()]       # SR .. JDR4 (stops before DR)
    plan += [(base + 0x08, 4) for base in USART_BASE.values()]  # BRR, CR1, CR2, CR3
    plan += [(base, 1) for base in I2C_BASE.values()]        # CR1
    plan += [(base, 1) for base in SPI_BASE.values()]        # CR1
    for name, base in DMA_BASE.items():
        plan.append((base, 2 + 5 * DMA_CHANNELS[name]))     # ISR, IFCR, then 5 words per channel
    return plan


def block_names():
    """Address -> readable name of each block of the read plan (for the raw register view)."""
    names = {
        DBGMCU_IDCODE: "DBGMCU_IDCODE", FLASH_SIZE: "FLASH_SIZE", FLASH_OBR: "FLASH_OBR, WRPR",
        DHCSR: "DHCSR", ICSR: "SCB_ICSR", CFSR: "SCB_CFSR, HFSR",
        RCC: "RCC", AFIO: "AFIO", EXTI: "EXTI", DAC: "DAC_CR", NVIC_ISER: "NVIC_ISER", NVIC_IPR: "NVIC_IPR",
        SYSTICK: "SysTick",
    }
    names.update({base: f"GPIO{port}" for port, base in GPIO_BASE.items()})
    for table in (TIMER_BASE, ADC_BASE, I2C_BASE, SPI_BASE, DMA_BASE):
        names.update({base: name for name, base in table.items()})
    names.update({base + 0x08: name for name, base in USART_BASE.items()})
    return names


def dma_buffer_plan(snapshot):
    """Extra blocks to read: the SRAM buffers of the enabled DMA channels (ADC values, ...)."""
    plan = []
    for ch in _dma_channels(snapshot):
        if not ch["enabled"] or not (SRAM_START <= ch["maddr"] < SRAM_END):
            continue
        n_bytes = min(ch["count"], 64) * ch["msize"]
        n_words = max(1, (n_bytes + 3) // 4)
        plan.append((ch["maddr"] & ~3, n_words))
    return plan


# ---------------------------------------------------------------------------
# Snapshot access helpers
# ---------------------------------------------------------------------------


class Regs:
    """Read 32-bit words from a snapshot {address: [words]}. Missing words read as None."""

    def __init__(self, blocks):
        self.blocks = blocks

    def word(self, addr):
        for base, words in self.blocks.items():
            if words is not None and base <= addr < base + 4 * len(words):
                return words[(addr - base) // 4]
        return None

    def __call__(self, addr):
        """Word at addr, or 0 when it could not be read."""
        value = self.word(addr)
        return 0 if value is None else value

    def byte(self, addr):
        value = self.word(addr & ~3)
        return None if value is None else (value >> (8 * (addr & 3))) & 0xFF

    def half(self, addr):
        value = self.word(addr & ~3)
        return None if value is None else (value >> (8 * (addr & 2))) & 0xFFFF


def bits(value, lsb, width=1):
    return (value >> lsb) & ((1 << width) - 1)


# ---------------------------------------------------------------------------
# Decoding
# ---------------------------------------------------------------------------


def decode(blocks, package="LQFP64", hse_hz=8_000_000):
    """Turn a snapshot into a description of the chip configuration (plain dicts, JSON ready)."""
    regs = Regs(blocks)
    enabled = _clock_enables(regs)
    clocks = _clocks(regs, hse_hz)
    timers = [_timer(regs, name, enabled, clocks) for name in TIMER_BASE]
    adcs = [_adc(regs, name, enabled, clocks) for name in ADC_BASE]
    dma = _dma(regs, enabled)
    _attach_dma_values(adcs, dma, regs)
    usarts = [_usart(regs, name, enabled, clocks) for name in USART_BASE]
    exti = _exti(regs)
    remaps = _remaps(regs)
    pins = _pins(regs, package, enabled, remaps, timers, adcs, usarts, exti)
    irqs = _irqs(regs)
    enabled_irqs = {irq["name"]: irq for irq in irqs}
    for tim in timers:
        tim["irqs"] = [enabled_irqs[n] for n in TIMER_IRQS[tim["name"]] if n in enabled_irqs]

    return {
        "chip": _chip(regs),
        "clocks": clocks,
        "enabled": enabled,
        "remaps": remaps,
        "pins": pins,
        "timers": timers,
        "adcs": adcs,
        "dma": dma,
        "usarts": usarts,
        "others": _others(regs, enabled),
        "exti": exti,
        "irqs": irqs,
        "systick": _systick(regs, clocks),
    }


def _systick(regs, clocks):
    csr, reload = regs(SYSTICK), regs(SYSTICK + 4) & 0xFFFFFF
    clock_hz = clocks["hclk"] if bits(csr, 2) else clocks["hclk"] / 8
    return {
        "running": bool(bits(csr, 0)),
        "interrupt": bool(bits(csr, 1)),
        "clock_hz": clock_hz,
        "reload": reload,
        "freq_hz": clock_hz / (reload + 1),
    }


def _chip(regs):
    idcode = regs.word(DBGMCU_IDCODE)
    flash_kb = regs.half(FLASH_SIZE)
    obr = regs.word(FLASH_OBR)
    dhcsr = regs(DHCSR)
    icsr = regs(ICSR)
    cfsr = regs(CFSR)
    hfsr = regs(CFSR + 4)
    active = bits(icsr, 0, 9)
    rev_id = None if idcode is None else bits(idcode, 16, 16)
    return {
        "idcode": idcode,
        "dev_id": None if idcode is None else bits(idcode, 0, 12),
        "rev_id": rev_id,
        # ST revisions are 0x1000..0x2003; GigaDevice GD32F10x chips report 0x13xx (seen: 0x1303, 0x1309)
        "maker": None if rev_id is None else ("GigaDevice" if rev_id >> 8 == 0x13 else "ST"),
        "flash_kb": flash_kb,
        "read_protected": None if obr is None else bool(bits(obr, 1)),
        "hardware_watchdog": None if obr is None else not bits(obr, 2),  # WDG_SW = 0 -> watchdog always on
        "core": {
            "halted": bool(bits(dhcsr, 17)),
            "sleeping": bool(bits(dhcsr, 18)),
            "lockup": bool(bits(dhcsr, 19)),
            "active_exception": active,
            "active_exception_name": _exception_name(active),
            "cfsr": cfsr,
            "hfsr": hfsr,
            "faulted": bool(hfsr or cfsr or active == 3 or bits(dhcsr, 19)),
        },
    }


def _exception_name(number):
    core = {0: "none (thread mode)", 2: "NMI", 3: "HardFault", 4: "MemManage", 5: "BusFault",
            6: "UsageFault", 11: "SVCall", 14: "PendSV", 15: "SysTick"}
    if number in core:
        return core[number]
    irq = number - 16
    return IRQ_NAMES[irq] if 0 <= irq < len(IRQ_NAMES) else f"exception {number}"


def _clock_enables(regs):
    reg_addr = {"AHBENR": RCC + 0x14, "APB2ENR": RCC + 0x18, "APB1ENR": RCC + 0x1C}
    return {name: bool(bits(regs(reg_addr[reg]), bit)) for name, (reg, bit) in CLOCK_ENABLE.items()}


def _clocks(regs, hse_hz):
    cr = regs(RCC)
    cfgr = regs(RCC + 0x04)
    hsi_hz = 8_000_000

    pll_mul = min(bits(cfgr, 18, 4) + 2, 16)
    if bits(cfgr, 16):
        pll_src = "HSE/2" if bits(cfgr, 17) else "HSE"
        pll_in = hse_hz / 2 if bits(cfgr, 17) else hse_hz
    else:
        pll_src, pll_in = "HSI/2", hsi_hz / 2
    pll_hz = pll_in * pll_mul

    sws = bits(cfgr, 2, 2)
    source, sysclk = {0: ("HSI", hsi_hz), 1: ("HSE", hse_hz), 2: ("PLL", pll_hz)}.get(sws, ("?", hsi_hz))

    hpre = bits(cfgr, 4, 4)
    ahb_div = [2, 4, 8, 16, 64, 128, 256, 512][hpre - 8] if hpre >= 8 else 1
    hclk = sysclk / ahb_div
    apb1_div = _apb_div(bits(cfgr, 8, 3))
    apb2_div = _apb_div(bits(cfgr, 11, 3))
    pclk1, pclk2 = hclk / apb1_div, hclk / apb2_div
    adc_div = [2, 4, 6, 8][bits(cfgr, 14, 2)]

    return {
        "hsi_on": bool(bits(cr, 0)), "hse_on": bool(bits(cr, 16)), "pll_on": bool(bits(cr, 24)),
        "hse_hz": hse_hz, "pll_source": pll_src, "pll_mul": pll_mul, "pll_hz": pll_hz,
        "sysclk_source": source, "sysclk": sysclk,
        "ahb_div": ahb_div, "hclk": hclk,
        "apb1_div": apb1_div, "pclk1": pclk1, "tim_apb1": pclk1 * (1 if apb1_div == 1 else 2),
        "apb2_div": apb2_div, "pclk2": pclk2, "tim_apb2": pclk2 * (1 if apb2_div == 1 else 2),
        "adc_div": adc_div, "adcclk": pclk2 / adc_div,
    }


def _apb_div(code):
    return [2, 4, 8, 16][code - 4] if code >= 4 else 1


def _remaps(regs):
    mapr = regs(AFIO + 0x04)
    return {
        "SPI1": bits(mapr, 0), "I2C1": bits(mapr, 1), "USART1": bits(mapr, 2), "USART2": bits(mapr, 3),
        "USART3": bits(mapr, 4, 2), "TIM1": bits(mapr, 6, 2), "TIM2": bits(mapr, 8, 2),
        "TIM3": bits(mapr, 10, 2), "TIM4": bits(mapr, 12), "CAN": bits(mapr, 13, 2),
        "PD01": bits(mapr, 15),
        "ADC1_ETRGINJ": bits(mapr, 17), "ADC1_ETRGREG": bits(mapr, 18),
        "ADC2_ETRGINJ": bits(mapr, 19), "ADC2_ETRGREG": bits(mapr, 20),
    }


# --- Timers ----------------------------------------------------------------

OC_MODES = ["frozen", "active on match", "inactive on match", "toggle",
            "force inactive", "force active", "PWM1", "PWM2"]
TRGO_SOURCES = ["reset", "enable", "update", "compare pulse", "OC1REF", "OC2REF", "OC3REF", "OC4REF"]


def _timer(regs, name, enabled, clocks):
    base = TIMER_BASE[name]
    advanced = name in ("TIM1", "TIM8")
    cr1, cr2 = regs(base), regs(base + 0x04)
    ccmr = [regs(base + 0x18), regs(base + 0x1C)]
    ccer = regs(base + 0x20)
    psc, arr = regs(base + 0x28), regs(base + 0x2C)
    bdtr = regs(base + 0x44) if advanced else 0

    clock_hz = clocks["tim_apb2"] if advanced else clocks["tim_apb1"]
    cms = bits(cr1, 5, 2)
    tick_hz = clock_hz / (psc + 1)
    if arr == 0:
        freq = None
    elif cms:  # center-aligned: counts up to ARR then down to 0
        freq = tick_hz / (2 * arr)
    else:
        freq = tick_hz / (arr + 1)

    channels = []
    n_channels = 0 if name in BASIC_TIMERS else 4
    for n in range(1, n_channels + 1):
        mode_reg = ccmr[(n - 1) // 2] >> (8 * ((n - 1) % 2))
        ccs = bits(mode_reg, 0, 2)
        ccr = regs(base + 0x34 + 4 * (n - 1))
        channels.append({
            "n": n,
            "direction": "output" if ccs == 0 else "input",
            "oc_mode": OC_MODES[bits(mode_reg, 4, 3)] if ccs == 0 else None,
            "ccr": ccr,
            "duty": (ccr / arr) if (arr and ccs == 0) else None,
            "enabled": bool(bits(ccer, 4 * (n - 1))),
            "inverted": bool(bits(ccer, 4 * (n - 1) + 1)),
            "n_enabled": advanced and n < 4 and bool(bits(ccer, 4 * (n - 1) + 2)),
            "n_inverted": advanced and n < 4 and bool(bits(ccer, 4 * (n - 1) + 3)),
        })

    return {
        "name": name,
        "advanced": advanced,
        "basic": name in BASIC_TIMERS,
        "clock_enabled": enabled[name],
        "running": bool(bits(cr1, 0)),
        "clock_hz": clock_hz,
        "psc": psc,
        "arr": arr,
        "cnt": regs(base + 0x24),
        "rcr": regs(base + 0x30) if advanced else None,
        "center_aligned": cms,
        "down": bool(bits(cr1, 4)),
        "freq_hz": freq,
        "trgo": TRGO_SOURCES[bits(cr2, 4, 3)],
        "slave_mode": bits(regs(base + 0x08), 0, 3),
        "hall_mode": bool(bits(cr2, 7)),  # TI1S: CH1, CH2, CH3 XORed onto TI1
        "dier": regs(base + 0x0C),
        "channels": channels,
        "moe": bool(bits(bdtr, 15)),
        "break_enabled": bool(bits(bdtr, 12)),
        "deadtime_ns": _deadtime_ns(bits(bdtr, 0, 8), bits(cr1, 8, 2), clock_hz) if advanced else None,
    }


def _deadtime_ns(dtg, ckd, clock_hz):
    t_dts = [1, 2, 4, 4][ckd] / clock_hz
    if dtg >> 7 == 0:
        ticks = dtg
    elif dtg >> 6 == 0b10:
        ticks = (64 + (dtg & 0x3F)) * 2
    elif dtg >> 5 == 0b110:
        ticks = (32 + (dtg & 0x1F)) * 8
    else:
        ticks = (32 + (dtg & 0x1F)) * 16
    return ticks * t_dts * 1e9


# --- ADC -------------------------------------------------------------------

SAMPLE_CYCLES = [1.5, 7.5, 13.5, 28.5, 41.5, 55.5, 71.5, 239.5]
ADC12_REGULAR_TRIGGERS = ["TIM1_CC1", "TIM1_CC2", "TIM1_CC3", "TIM2_CC2", "TIM3_TRGO", "TIM4_CC4",
                          "EXTI11", "SWSTART"]
ADC12_INJECTED_TRIGGERS = ["TIM1_TRGO", "TIM1_CC4", "TIM2_TRGO", "TIM2_CC1", "TIM3_CC4", "TIM4_TRGO",
                           "EXTI15", "JSWSTART"]
ADC3_REGULAR_TRIGGERS = ["TIM3_CC1", "TIM2_CC3", "TIM1_CC3", "TIM8_CC1", "TIM8_TRGO", "TIM5_CC1",
                         "TIM5_CC3", "SWSTART"]
ADC3_INJECTED_TRIGGERS = ["TIM1_TRGO", "TIM1_CC4", "TIM4_CC3", "TIM8_CC2", "TIM8_CC4", "TIM5_TRGO",
                          "TIM5_CC4", "JSWSTART"]
DUAL_MODES = ["independent", "regular simultaneous + injected simultaneous", "regular simultaneous + alternate trigger",
              "injected simultaneous + fast interleaved", "injected simultaneous + slow interleaved",
              "injected simultaneous only", "regular simultaneous only", "fast interleaved only",
              "slow interleaved only", "alternate trigger only"]


def _adc(regs, name, enabled, clocks):
    base = ADC_BASE[name]
    cr1, cr2 = regs(base + 0x04), regs(base + 0x08)
    smpr = (regs(base + 0x10), regs(base + 0x0C))  # SMPR2: ch 0-9, SMPR1: ch 10-17
    sqr1, sqr2, sqr3 = regs(base + 0x2C), regs(base + 0x30), regs(base + 0x34)
    jsqr = regs(base + 0x38)

    def sample_cycles(channel):
        reg = smpr[0] if channel < 10 else smpr[1]
        return SAMPLE_CYCLES[bits(reg, 3 * (channel % 10), 3)]

    def describe(channel):
        return {
            "channel": channel,
            "pin": f1_pins.ADC_CHANNEL_PINS.get(channel) or f1_pins.ADC_INTERNAL_CHANNELS.get(channel, "?"),
            "sample_cycles": sample_cycles(channel),
        }

    # A sequence left at its reset value (all zeros, no trigger) is considered unused:
    # otherwise every ADC would show a conversion of channel 0.
    regular_used = bool(sqr1 or sqr2 or sqr3 or bits(cr2, 20) or bits(cr2, 1) or bits(cr2, 8))
    injected_used = bool(jsqr or bits(cr2, 15) or bits(cr1, 10))

    # Regular sequence: SQ1..SQ16, 5 bits each, SQ1-6 in SQR3, SQ7-12 in SQR2, SQ13-16 in SQR1
    reg_len = bits(sqr1, 20, 4) + 1
    sq = [bits(r, 5 * i, 5) for r in (sqr3, sqr2, sqr1) for i in range(6)][:16]
    if not bits(cr1, 8):  # no SCAN: only the first channel is converted
        reg_len = 1
    regular = [describe(ch) for ch in sq[:reg_len]] if regular_used else []

    # Injected sequence: the last JL+1 of JSQ1..JSQ4 are used, JDR1.. hold them in order
    inj_len = bits(jsqr, 20, 2) + 1
    jsq = [bits(jsqr, 5 * i, 5) for i in range(4)][4 - inj_len:]
    injected = []
    for i, ch in enumerate(jsq if injected_used else []):
        entry = describe(ch)
        entry["value"] = regs.word(base + 0x3C + 4 * i)
        injected.append(entry)

    remaps = _remaps(regs)
    if name == "ADC3":
        reg_trig = ADC3_REGULAR_TRIGGERS[bits(cr2, 17, 3)]
        inj_trig = ADC3_INJECTED_TRIGGERS[bits(cr2, 12, 3)]
    else:
        reg_trig = ADC12_REGULAR_TRIGGERS[bits(cr2, 17, 3)]
        inj_trig = ADC12_INJECTED_TRIGGERS[bits(cr2, 12, 3)]
        if reg_trig == "EXTI11" and remaps[f"{name}_ETRGREG"]:
            reg_trig = "TIM8_TRGO"
        if inj_trig == "EXTI15" and remaps[f"{name}_ETRGINJ"]:
            inj_trig = "TIM8_CC4"

    dual = bits(cr1, 16, 4) if name == "ADC1" else None
    return {
        "name": name,
        "clock_enabled": enabled[name],
        "on": bool(bits(cr2, 0)),
        "continuous": bool(bits(cr2, 1)),
        "dma": bool(bits(cr2, 8)),
        "left_aligned": bool(bits(cr2, 11)),
        "dual_mode": None if dual is None else (DUAL_MODES[dual] if dual < len(DUAL_MODES) else f"{dual}"),
        "regular": {
            "trigger": reg_trig if bits(cr2, 20) else "software (EXTTRIG off)",
            "channels": regular,
        },
        "injected": {
            "trigger": inj_trig if bits(cr2, 15) else ("auto after regular" if bits(cr1, 10) else "software"),
            "channels": injected,
        },
        "temp_sensor": bool(bits(cr2, 23)),
    }


# --- DMA -------------------------------------------------------------------


def _dma_channels(snapshot_or_regs):
    regs = snapshot_or_regs if isinstance(snapshot_or_regs, Regs) else Regs(snapshot_or_regs)
    channels = []
    for ctrl, base in DMA_BASE.items():
        for n in range(1, DMA_CHANNELS[ctrl] + 1):
            ccr = regs(base + 0x08 + 20 * (n - 1))
            channels.append({
                "controller": ctrl,
                "n": n,
                "enabled": bool(bits(ccr, 0)),
                "from_memory": bool(bits(ccr, 4)),
                "circular": bool(bits(ccr, 5)),
                "psize": [1, 2, 4, 4][bits(ccr, 8, 2)],
                "msize": [1, 2, 4, 4][bits(ccr, 10, 2)],
                "count": regs(base + 0x0C + 20 * (n - 1)) & 0xFFFF,
                "paddr": regs(base + 0x10 + 20 * (n - 1)),
                "maddr": regs(base + 0x14 + 20 * (n - 1)),
                "ccr": ccr,
            })
    return channels


def _dma(regs, enabled):
    channels = []
    for ch in _dma_channels(regs):
        if not enabled[ch["controller"]] or not ch["ccr"]:
            continue
        ch["peripheral"] = peripheral_name(ch["paddr"])
        ch["data"] = _read_buffer(regs, ch["maddr"], min(ch["count"], 64), ch["msize"])
        channels.append(ch)
    return channels


def _read_buffer(regs, addr, count, size):
    values = []
    for i in range(count):
        a = addr + i * size
        value = {1: regs.byte, 2: regs.half, 4: regs.word}[size](a)
        if value is None:
            return None
        values.append(value)
    return values


def peripheral_name(addr):
    """Name of the register at addr, for DMA source/destination addresses."""
    tables = [(ADC_BASE, {0x4C: "DR"}), (USART_BASE, {0x04: "DR"}), (SPI_BASE, {0x0C: "DR"}),
              (TIMER_BASE, {0x34: "CCR1", 0x38: "CCR2", 0x3C: "CCR3", 0x40: "CCR4", 0x4C: "DMAR"}),
              ({f"GPIO{p}": b for p, b in GPIO_BASE.items()}, {0x08: "IDR", 0x0C: "ODR", 0x10: "BSRR"})]
    for bases, offsets in tables:
        for name, base in bases.items():
            if addr - base in offsets:
                return f"{name}_{offsets[addr - base]}"
    if addr == DAC + 0x08:
        return "DAC_DHR12R1"
    return f"0x{addr:08X}"


def _attach_dma_values(adcs, dma, regs):
    """Give each ADC regular channel its last value, found in the DMA buffer filled from ADC_DR."""
    adc1 = adcs[0]
    for adc in adcs:
        dr = ADC_BASE[adc["name"]] + 0x4C
        ch = next((c for c in dma if c["paddr"] == dr and not c["from_memory"]), None)
        if ch is None or ch["data"] is None:
            continue
        sequence = adc["regular"]["channels"]
        for i, value in enumerate(ch["data"][:len(sequence)]):
            sequence[i]["value"] = value & 0xFFFF
        # Dual mode with 32-bit transfers: ADC2 values are in the upper half-words of ADC1's buffer
        if adc is adc1 and adc["dual_mode"] not in (None, "independent") and ch["msize"] == 4:
            adc2_sequence = adcs[1]["regular"]["channels"]
            for i, value in enumerate(ch["data"][:len(adc2_sequence)]):
                adc2_sequence[i]["value"] = value >> 16


# --- USART, I2C, SPI, DAC --------------------------------------------------


def _usart(regs, name, enabled, clocks):
    base = USART_BASE[name]
    brr = regs(base + 0x08)
    cr1 = regs(base + 0x0C)
    pclk = clocks["pclk2"] if name == "USART1" else clocks["pclk1"]
    return {
        "name": name,
        "clock_enabled": enabled[name],
        "on": bool(bits(cr1, 13)),
        "tx": bool(bits(cr1, 3)),
        "rx": bool(bits(cr1, 2)),
        "baud": round(pclk / brr) if brr else None,
        "rx_interrupt": bool(bits(cr1, 5)),
        "dma_rx": bool(bits(regs(base + 0x14), 6)),
        "dma_tx": bool(bits(regs(base + 0x14), 7)),
    }


def _others(regs, enabled):
    result = {}
    for name, base in I2C_BASE.items():
        result[name] = enabled[name] and bool(bits(regs(base), 0))   # PE
    for name, base in SPI_BASE.items():
        result[name] = enabled[name] and bool(bits(regs(base), 6))   # SPE
    dac_cr = regs(DAC)
    result["DAC_OUT1"] = enabled["DAC"] and bool(bits(dac_cr, 0))
    result["DAC_OUT2"] = enabled["DAC"] and bool(bits(dac_cr, 16))
    result["CAN"] = enabled["CAN"]
    return result


# --- EXTI, NVIC ------------------------------------------------------------


def _exti(regs):
    imr, emr = regs(EXTI), regs(EXTI + 0x04)
    rtsr, ftsr = regs(EXTI + 0x08), regs(EXTI + 0x0C)
    lines = []
    for line in range(16):
        exticr = regs(AFIO + 0x08 + 4 * (line // 4))
        port = "ABCDEFG"[bits(exticr, 4 * (line % 4), 4) % 7]
        if bits(imr, line) or bits(emr, line):
            lines.append({
                "line": line,
                "pin": f"P{port}{line}",
                "interrupt": bool(bits(imr, line)),
                "event": bool(bits(emr, line)),
                "rising": bool(bits(rtsr, line)),
                "falling": bool(bits(ftsr, line)),
            })
    return lines


def _irqs(regs):
    irqs = []
    for n, name in enumerate(IRQ_NAMES):
        if bits(regs(NVIC_ISER + 4 * (n // 32)), n % 32):
            prio = regs.byte(NVIC_IPR + n)
            irqs.append({"n": n, "name": name, "priority": None if prio is None else prio >> 4})
    return irqs


# --- Pins ------------------------------------------------------------------


def _pins(regs, package, enabled, remaps, timers, adcs, usarts, exti):
    timers = {t["name"]: t for t in timers}
    usarts = {u["name"]: u for u in usarts}
    exti_by_pin = {e["pin"]: e for e in exti}

    adc_users = {}  # pin -> ["ADC1_IN10 (regular #1)", ...]
    for adc in adcs:
        if not (adc["clock_enabled"] and adc["on"]):
            continue
        for kind in ("regular", "injected"):
            for rank, entry in enumerate(adc[kind]["channels"], 1):
                adc_users.setdefault(entry["pin"], []).append(
                    f"{adc['name']}_IN{entry['channel']} ({kind} #{rank})")

    af_signals = _active_af_signals(enabled, remaps, timers, usarts)

    pins = []
    for number, name in enumerate(f1_pins.PACKAGES[package], 1):
        pin = {"number": number, "name": name}
        if len(name) >= 3 and name[0] == "P" and name[1] in GPIO_BASE and name[2:].isdigit():
            pin.update(_gpio_pin(regs, name, enabled))
            if name == "PD0" and package == "LQFP64" and remaps["PD01"] == 0:
                pin["note"] = "OSC_IN"
            if name == "PD1" and package == "LQFP64" and remaps["PD01"] == 0:
                pin["note"] = "OSC_OUT"
            pin["functions"] = _pin_functions(pin, adc_users, af_signals, exti_by_pin, enabled)
            pin["special"] = f1_pins.SPECIAL_PINS.get(name)
            if name in SWD_PINS:
                # regview reads through SWD, so these pins are in debug use whatever GPIO says
                pin["functions"].insert(0, {"name": pin["special"], "active": True})
                pin["note"] = "Used by the debugger: the GPIO setting has no effect while SWD is connected"
        else:
            pin["kind"] = "power" if name.startswith(("V", "NC")) else "system"
        pins.append(pin)
    return pins


def _gpio_pin(regs, name, enabled):
    port, n = name[1], int(name[2:])
    base = GPIO_BASE[port]
    if not enabled[f"GPIO{port}"]:
        return {"kind": "gpio", "port_clock": False, "mode": "clock_off"}
    cfg = bits(regs(base + (0 if n < 8 else 4)), 4 * (n % 8), 4)
    mode, cnf = cfg & 3, cfg >> 2
    odr = bits(regs(base + 0x0C), n)
    idr = regs.word(base + 0x08)
    if mode == 0:
        kind = ["analog", "input_floating", "input_pullup" if odr else "input_pulldown", "reserved"][cnf]
        speed = None
    else:
        kind = ["output_pp", "output_od", "af_pp", "af_od"][cnf]
        speed = {1: "10 MHz", 2: "2 MHz", 3: "50 MHz"}[mode]
    return {
        "kind": "gpio",
        "port_clock": True,
        "mode": kind,
        "speed": speed,
        "level": None if idr is None else bits(idr, n),
        "out": odr,
    }


def _active_af_signals(enabled, remaps, timers, usarts):
    """pin -> list of (signal, active, is_output) for the enabled peripherals with the current remap."""
    result = {}
    for periph, table in f1_pins.AF_PINS.items():
        if not enabled.get(periph):
            continue
        signals = table.get(remaps.get(periph, 0), {})
        for signal, pin in signals.items():
            active, is_output = _signal_state(signal, timers, usarts)
            result.setdefault(pin, []).append((signal, active, is_output))
    return result


def _signal_state(signal, timers, usarts):
    periph, sig = signal.split("_", 1)
    if periph in timers:
        tim = timers[periph]
        if sig in ("ETR",):
            return False, False
        if sig == "BKIN":
            return tim["break_enabled"], False
        n = int(sig[2])
        ch = tim["channels"][n - 1]
        if sig.endswith("N"):
            return ch["n_enabled"], True
        return ch["enabled"], ch["direction"] == "output"
    if periph in usarts:
        u = usarts[periph]
        return (u["on"] and u["tx"], True) if sig == "TX" else (u["on"] and u["rx"], False)
    return True, sig not in ("MISO", "RX")


def _pin_functions(pin, adc_users, af_signals, exti_by_pin, enabled):
    """Functions that the configuration gives this pin. Each: {name, active}."""
    name, mode = pin["name"], pin["mode"]
    functions = []
    if mode == "analog":
        functions += [{"name": f, "active": True} for f in adc_users.get(name, [])]
        for dac, dac_pin in f1_pins.DAC_PINS.items():
            if dac_pin == name and enabled.get("DAC"):
                functions.append({"name": dac, "active": True})
    elif mode in ("af_pp", "af_od"):
        functions += [{"name": s, "active": a} for s, a, out in af_signals.get(name, []) if out]
    elif mode.startswith("input"):
        functions += [{"name": s, "active": a} for s, a, out in af_signals.get(name, []) if a and not out]
    if name in exti_by_pin:
        e = exti_by_pin[name]
        edges = ("↑" if e["rising"] else "") + ("↓" if e["falling"] else "")
        functions.append({"name": f"EXTI{e['line']} {edges}".strip(), "active": e["interrupt"]})
    return functions
