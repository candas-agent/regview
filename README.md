# regview

Live graphical view of an STM32F1's peripheral configuration, read over SWD, even on a
read-protected chip (RDP1): pinout drawn on the package, PWM timing diagrams, ADC sequences,
clock tree, interrupts, raw registers.

The firmware itself is never read (impossible in RDP1): only peripheral and core registers and
the DMA buffers in SRAM are read. Nothing is ever written to the chip.

## Installation

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\python.exe" -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Any Python 3.9+ works; the PlatformIO one is just convenient.

## Usage

Without hardware (animated synthetic demo):

```powershell
.\.venv\Scripts\python.exe run.py --demo
```

On a board, through an ST-Link:

```powershell
.\.venv\Scripts\python.exe run.py --package LQFP100
```

Useful options: `--package LQFP64|LQFP100`, `--hse 8e6` (assumed crystal), `--swd-khz 1000`,
`--no-probe` (saved snapshots only), `--once LABEL` (read once, save `snapshots/LABEL.json`
and exit).

From another computer on the local network (only a browser needed there):

```powershell
.\.venv\Scripts\python.exe run.py --package LQFP100 --host 0.0.0.0
```

The console prints the address to open. The page has no password: anyone on the network can view
it and save snapshots. The first time, Windows asks whether Python may accept connections: allow it
on private networks only.

## Safe wiring

- **No battery, motors disconnected.** Power the board from the ST-Link 3.3 V only: the gate
  drivers are not powered, so a PWM left running cannot do anything.
- SWDIO, SWCLK, GND, 3.3 V. NRST is not needed: the connection is made without reset
  (`connect_mode=attach`), with the generic `cortex_m` target and `auto_unlock` disabled
  (pyOCD never mass-erases the chip).
- In RDP1, connecting the debugger blocks flash access: the firmware may go to HardFault right
  after. The orange banner says so; the configuration shown is the one at that moment.

## Comparing two boards

1. Board A connected: **Snapshot** button, name e.g. `rct6-board1`.
2. Board B connected: **Compare with** → `rct6-board1.json`. Pins that differ are circled in
   red and listed.

**Compare with → Ref. hoverboard-rct6-variant0/1** checks the pinout expected by
hoverboard-firmware-hack-FOC (`Inc/defines.h`) and shows where a missing signal went
(e.g. "TIM1_CH1 → found on PE9").

## Limits

- A floating input used as a plain GPIO (Hall sensors read by polling, for example) looks like
  a free pin: only its level changing gives it away (⟳ mark, "Activity" column). The same goes
  for an output toggled in an interrupt (buzzer): the link between the timer and the pin is not
  in the registers, it is deduced from the activity. If the firmware crashes on connection
  (RDP1), these pins stop moving.
- Registers with read side effects are not read: ADC_DR, USART_SR/DR, TIM_DMAR. ADC values
  come from the injected data registers and the DMA buffers.
- The HSE crystal frequency cannot be read: it is assumed (`--hse`).
- Supported: STM32F1 high density and GD32F10x (same pinout). Tested on a read-protected
  STM32F103VCT6 and a read-protected GD32F103RCT6, both with their stock firmware. A GD32 is
  recognised by its revision ID (0x13xx). GD32F1x0: planned.
- PA13/PA14 always show SWDIO/SWCLK: regview itself uses them. Their GPIO setting is still shown,
  it only matters once the debugger is gone.

## Files

- `regview/stm32f1.py`: what to read, and register decoding.
- `regview/f1_pins.py`: LQFP64/LQFP100 pinouts, alternate function tables and remaps.
- `regview/probe.py`: SWD reading (pyOCD) and JSON snapshots.
- `regview/server.py`: local web server and command line.
- `web/`: the user interface.
- `tools/make_references.py`, `tools/make_demo.py`: generate the references and the demo.
- `tools/verify_pins.py`: compares `f1_pins.py` (pinouts, remaps, ADC channels) with ST's
  official data ([STM32_open_pin_data](https://github.com/STMicroelectronics/STM32_open_pin_data),
  BSD-3-Clause), downloaded into `tools/.pindata/`. Run it again after any change to the tables.
