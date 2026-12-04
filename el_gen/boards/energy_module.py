"""Энергетический модуль CMR.111103.000.0 — два платных узла, одна коллекция.

Sources: pinout sheets (names and pin descriptions are taken from them verbatim),
cross-checked with the schematics and BOMs of both boards:
  48v_24v_can_always_on_connectors_pcb  3111.12040.000  (C4 CAN, C5 24V, C7 48V, X1 2x8 header)
      /Users/doc/projects/comitas/mdb-agvm-gen2/sub/48v_24v_can_always_on_connectors_pcb/doc/pinout/pinout.png
  equpment_connectors_pcb                3111.12030.000  (C11 48V/RS485, C12 LED/BTN/KILL, X1 2x7 header)
      /Users/doc/projects/comitas/mdb-agvm-gen2/sub/equpment_connectors_pcb/doc/pinout/pinout.png

Board-to-board headers X1 are not drawn (not on the pinout sheets, internal to the module).
Note: the C12 sheet lists "BTN2" for both pin 4 and pin 7 — kept as written.

Run from the repository root:
    python3 el_gen/gen_board_connectors.py el_gen/boards/energy_module.py
"""

OUT_DIR = "qlib/elements/comitas/energy_module"
DESCRIPTION = "Энергетический модуль"
DESIGNATION = "CMR.111103.000.0"
MANUFACTURER = "Comitas"

# Bump whenever a drawing, a label or a name changes (uuid derives from it, see CLAUDE.md).
REVISION = "1"

MASTERS = ["C11"]

# ref, file name, element name, {pin: signal}[, {"order": [...], "colors": {...}}]
CONNECTORS = [
    ("C4", "c4_can_bus.elmt", "C4 CAN BUS",
     {1: "SHLD", 2: "CAN H", 3: "GND", 4: "GND", 5: "CAN L", 6: "SHLD"}),
    ("C5", "c5_24v.elmt", "C5 24V / 24V_AON",
     {1: "24V AON", 2: "24V AON", 3: "24V", 4: "24V", 5: "24V",
      6: "GND", 7: "GND", 8: "GND", 9: "GND", 10: "GND"}),
    ("C7", "c7_48v.elmt", "C7 48V",
     {1: "+ 48V", 2: "GND"}),
    ("C11", "c11_48v_rs485.elmt", "C11 48V / RS485",
     {"+": "48V", "-": "GND", 11: "GND", 12: "IN", 13: "RS485 A", 14: "RS485 B"},
     {"order": ["+", "-", 11, 12, 13, 14], "colors": {"+": "red", "-": "blue"}}),
    ("C12", "c12_led_btn_kill.elmt", "C12 LED / BTN / KILL",
     {1: "LED+", 10: "LED-", 2: "BTN+", 9: "BTN-", 5: "KILL1", 6: "KILL2",
      4: "BTN2", 7: "BTN2", 3: "RESERVED", 8: "RESERVED"}),
]
