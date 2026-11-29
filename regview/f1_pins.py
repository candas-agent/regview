"""STM32F103 (high density) package pinouts and alternate-function pin tables.

Sources: STM32F103xC/D/E datasheet (DS5792), pinout tables and
"Alternate function remapping" (RM0008, section 9.3).
GD32F103 uses the same pinout and remap scheme.
"""

# Package pin lists, in physical pin order (index 0 = pin 1).
# LQFP pins are numbered counter-clockwise, starting at the top of the left side.
LQFP64 = [
    "VBAT", "PC13", "PC14", "PC15", "PD0", "PD1", "NRST", "PC0",
    "PC1", "PC2", "PC3", "VSSA", "VDDA", "PA0", "PA1", "PA2",
    "PA3", "VSS_4", "VDD_4", "PA4", "PA5", "PA6", "PA7", "PC4",
    "PC5", "PB0", "PB1", "PB2", "PB10", "PB11", "VSS_1", "VDD_1",
    "PB12", "PB13", "PB14", "PB15", "PC6", "PC7", "PC8", "PC9",
    "PA8", "PA9", "PA10", "PA11", "PA12", "PA13", "VSS_2", "VDD_2",
    "PA14", "PA15", "PC10", "PC11", "PC12", "PD2", "PB3", "PB4",
    "PB5", "PB6", "PB7", "BOOT0", "PB8", "PB9", "VSS_3", "VDD_3",
]

LQFP100 = [
    "PE2", "PE3", "PE4", "PE5", "PE6", "VBAT", "PC13", "PC14",
    "PC15", "VSS_5", "VDD_5", "OSC_IN", "OSC_OUT", "NRST", "PC0", "PC1",
    "PC2", "PC3", "VSSA", "VREF-", "VREF+", "VDDA", "PA0", "PA1",
    "PA2", "PA3", "VSS_4", "VDD_4", "PA4", "PA5", "PA6", "PA7",
    "PC4", "PC5", "PB0", "PB1", "PB2", "PE7", "PE8", "PE9",
    "PE10", "PE11", "PE12", "PE13", "PE14", "PE15", "PB10", "PB11",
    "VSS_1", "VDD_1", "PB12", "PB13", "PB14", "PB15", "PD8", "PD9",
    "PD10", "PD11", "PD12", "PD13", "PD14", "PD15", "PC6", "PC7",
    "PC8", "PC9", "PA8", "PA9", "PA10", "PA11", "PA12", "PA13",
    "NC", "VSS_2", "VDD_2", "PA14", "PA15", "PC10", "PC11", "PC12",
    "PD0", "PD1", "PD2", "PD3", "PD4", "PD5", "PD6", "PD7",
    "PB3", "PB4", "PB5", "PB6", "PB7", "BOOT0", "PB8", "PB9",
    "PE0", "PE1", "VSS_3", "VDD_3",
]

PACKAGES = {"LQFP64": LQFP64, "LQFP100": LQFP100}

assert len(LQFP64) == 64 and len(LQFP100) == 100

# Fixed functions of some pins, shown whatever the GPIO configuration says.
SPECIAL_PINS = {
    "PA13": "SWDIO",
    "PA14": "SWCLK",
    "PA15": "JTDI",
    "PB3": "JTDO/SWO",
    "PB4": "NJTRST",
    "PC14": "OSC32_IN",
    "PC15": "OSC32_OUT",
}

# Peripheral signal -> pin, for each value of the peripheral's AFIO_MAPR remap field.
# Remap values missing from a table are "not used" combinations.
_TIM1_CH = {"TIM1_CH1": "PA8", "TIM1_CH2": "PA9", "TIM1_CH3": "PA10", "TIM1_CH4": "PA11", "TIM1_ETR": "PA12"}
AF_PINS = {
    "TIM1": {
        0: {**_TIM1_CH, "TIM1_BKIN": "PB12", "TIM1_CH1N": "PB13", "TIM1_CH2N": "PB14", "TIM1_CH3N": "PB15"},
        1: {**_TIM1_CH, "TIM1_BKIN": "PA6", "TIM1_CH1N": "PA7", "TIM1_CH2N": "PB0", "TIM1_CH3N": "PB1"},
        3: {"TIM1_ETR": "PE7", "TIM1_CH1": "PE9", "TIM1_CH2": "PE11", "TIM1_CH3": "PE13", "TIM1_CH4": "PE14",
            "TIM1_BKIN": "PE15", "TIM1_CH1N": "PE8", "TIM1_CH2N": "PE10", "TIM1_CH3N": "PE12"},
    },
    "TIM8": {
        0: {"TIM8_ETR": "PA0", "TIM8_CH1": "PC6", "TIM8_CH2": "PC7", "TIM8_CH3": "PC8", "TIM8_CH4": "PC9",
            "TIM8_BKIN": "PA6", "TIM8_CH1N": "PA7", "TIM8_CH2N": "PB0", "TIM8_CH3N": "PB1"},
    },
    "TIM2": {
        0: {"TIM2_CH1": "PA0", "TIM2_CH2": "PA1", "TIM2_CH3": "PA2", "TIM2_CH4": "PA3"},
        1: {"TIM2_CH1": "PA15", "TIM2_CH2": "PB3", "TIM2_CH3": "PA2", "TIM2_CH4": "PA3"},
        2: {"TIM2_CH1": "PA0", "TIM2_CH2": "PA1", "TIM2_CH3": "PB10", "TIM2_CH4": "PB11"},
        3: {"TIM2_CH1": "PA15", "TIM2_CH2": "PB3", "TIM2_CH3": "PB10", "TIM2_CH4": "PB11"},
    },
    "TIM3": {
        0: {"TIM3_CH1": "PA6", "TIM3_CH2": "PA7", "TIM3_CH3": "PB0", "TIM3_CH4": "PB1"},
        2: {"TIM3_CH1": "PB4", "TIM3_CH2": "PB5", "TIM3_CH3": "PB0", "TIM3_CH4": "PB1"},
        3: {"TIM3_CH1": "PC6", "TIM3_CH2": "PC7", "TIM3_CH3": "PC8", "TIM3_CH4": "PC9"},
    },
    "TIM4": {
        0: {"TIM4_CH1": "PB6", "TIM4_CH2": "PB7", "TIM4_CH3": "PB8", "TIM4_CH4": "PB9"},
        1: {"TIM4_CH1": "PD12", "TIM4_CH2": "PD13", "TIM4_CH3": "PD14", "TIM4_CH4": "PD15"},
    },
    "TIM5": {
        0: {"TIM5_CH1": "PA0", "TIM5_CH2": "PA1", "TIM5_CH3": "PA2", "TIM5_CH4": "PA3"},
    },
    "USART1": {
        0: {"USART1_TX": "PA9", "USART1_RX": "PA10"},
        1: {"USART1_TX": "PB6", "USART1_RX": "PB7"},
    },
    "USART2": {
        0: {"USART2_TX": "PA2", "USART2_RX": "PA3"},
        1: {"USART2_TX": "PD5", "USART2_RX": "PD6"},
    },
    "USART3": {
        0: {"USART3_TX": "PB10", "USART3_RX": "PB11"},
        1: {"USART3_TX": "PC10", "USART3_RX": "PC11"},
        3: {"USART3_TX": "PD8", "USART3_RX": "PD9"},
    },
    "UART4": {0: {"UART4_TX": "PC10", "UART4_RX": "PC11"}},
    "UART5": {0: {"UART5_TX": "PC12", "UART5_RX": "PD2"}},
    "I2C1": {
        0: {"I2C1_SCL": "PB6", "I2C1_SDA": "PB7"},
        1: {"I2C1_SCL": "PB8", "I2C1_SDA": "PB9"},
    },
    "I2C2": {0: {"I2C2_SCL": "PB10", "I2C2_SDA": "PB11"}},
    "SPI1": {
        0: {"SPI1_NSS": "PA4", "SPI1_SCK": "PA5", "SPI1_MISO": "PA6", "SPI1_MOSI": "PA7"},
        1: {"SPI1_NSS": "PA15", "SPI1_SCK": "PB3", "SPI1_MISO": "PB4", "SPI1_MOSI": "PB5"},
    },
    "SPI2": {0: {"SPI2_NSS": "PB12", "SPI2_SCK": "PB13", "SPI2_MISO": "PB14", "SPI2_MOSI": "PB15"}},
    "SPI3": {0: {"SPI3_NSS": "PA15", "SPI3_SCK": "PB3", "SPI3_MISO": "PB4", "SPI3_MOSI": "PB5"}},
    "CAN": {
        0: {"CAN_RX": "PA11", "CAN_TX": "PA12"},
        2: {"CAN_RX": "PB8", "CAN_TX": "PB9"},
        3: {"CAN_RX": "PD0", "CAN_TX": "PD1"},
    },
}

# ADC channel -> pin. Channels 0-3 and 10-13 exist on ADC1/2/3, the others on ADC1/2 only
# (ADC3 channels 4-8 are on port F, absent from these packages).
ADC_CHANNEL_PINS = {
    0: "PA0", 1: "PA1", 2: "PA2", 3: "PA3", 4: "PA4", 5: "PA5", 6: "PA6", 7: "PA7",
    8: "PB0", 9: "PB1", 10: "PC0", 11: "PC1", 12: "PC2", 13: "PC3", 14: "PC4", 15: "PC5",
}
ADC_INTERNAL_CHANNELS = {16: "Temperature", 17: "Vrefint"}
ADC3_CHANNELS = {0, 1, 2, 3, 10, 11, 12, 13}

DAC_PINS = {"DAC_OUT1": "PA4", "DAC_OUT2": "PA5"}
