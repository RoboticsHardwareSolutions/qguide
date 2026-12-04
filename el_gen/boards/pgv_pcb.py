"""PGV PCB, drawing number 3111.10010.000 (HW 0.0.2) — connector table.

Sources used for the pins (all three agree):
  * schematic  /Users/doc/projects/comitas/mdb-agvm-gen2/sub/pgv_pcb/doc/pcb/Schematic Prints.PDF
                (readable with `pdftotext -layout`; "x" at a pin = not connected)
  * BOM        .../doc/pcb/ext_bom.csv — connector types (6p 3.5, 10p 3.5, 4p 3.5, 8p 3.5, XT60, 3p 3.81)
  * pinout sheet .../doc/pinout/pinout.png — green pin numbers + PCB silkscreen under each connector

Signal names follow the PCB silkscreen (H/L, GND, 24V, QST, SNS, A/B, SHLD);
the regulator / always-on rails are spelled as on the schematic nets
(REG1..REG3, AON1, AON2). Connector names follow the callouts on the pinout sheet.

Run from the repository root:
    python3 el_gen/gen_board_connectors.py el_gen/boards/pgv_pcb.py
"""

OUT_DIR = "qlib/elements/comitas/pgv_pcb"
DESCRIPTION = "PGV PCB"
DESIGNATION = "3111.10010.000"
MANUFACTURER = "Comitas"

# Bump whenever a drawing, a label or a name changes. The uuid of every
# element is derived from this value: QET caches pictures and panel icons by
# uuid, so an element that keeps its uuid after a change is shown stale.
REVISION = "1"

# References that are masters (one per board, normally the main power input);
# every other connector is a slave (type=simple, state=Other, number=1).
MASTERS = ["C21"]

CAN6 = {1: "CAN H", 2: "CAN GND", 3: "CAN H", 4: "CAN L", 5: "CAN GND", 6: "CAN L"}
XT60 = {1: "+ 48V", 2: "GND"}
SERVO_IO_REG2 = {1: "GND REG2", 2: "GND REG2", 3: "QST", 4: "24V REG2"}

# ref, file name, element name, {pin number: signal}
CONNECTORS = [
    ("C1", "c1_can_from_pmu.elmt", "C1 POWER MODULE CAN",
     {1: "CAN SHIELD", 2: "CAN H", 3: "CAN GND", 4: "CAN GND", 5: "CAN L", 6: "CAN SHIELD"}),
    ("C2", "c2_24v_regular.elmt", "C2 POWER MODULE 24V SUPPLY",
     {1: "GND AON2", 2: "GND AON1", 3: "GND REG3", 4: "GND REG2", 5: "GND REG1",
      6: "24V REG1", 7: "24V REG2", 8: "24V REG3", 9: "24V AON1", 10: "24V AON2"}),
    ("C3", "c3_servo_io.elmt", "C3 SERVO LEFT INPUT/OUTPUT", SERVO_IO_REG2),
    ("C4", "c4_pgv_connector.elmt", "C4 PGV CAN",
     {1: "GND REG1", 2: "CAN L", 3: "CAN H", 4: "24V REG1"}),
    ("C5", "c5_motor_kinco_right.elmt", "C5 SERVO LEFT CAN", CAN6),
    ("C6", "c6_can_payload.elmt", "C6 SERVO TIPPER CAN", CAN6),
    ("C7", "c7_can_bus.elmt", "C7 SAFETY CONTROLLER CAN",
     {1: "CAN SHIELD", 2: "CAN H", 3: "CAN GND", 4: "CAN GND", 5: "CAN L", 6: "CAN SHIELD"}),
    ("C8", "c8_imu_connector.elmt", "C8 IMU CONNECTOR",
     {1: "GND REG1", 2: "CAN L", 3: "CAN GND", 4: "CAN L",
      5: "CAN H", 6: "CAN GND", 7: "CAN H", 8: "24V REG1"}),
    ("C10", "c10_can_bus_connector.elmt", "C10 SERVO RIGHT CAN", CAN6),
    ("C11", "c11_servo_io_connector.elmt", "C11 SERVO RIGHT INPUT/OUTPUT", SERVO_IO_REG2),
    ("C12", "c12_qst_payload.elmt", "C12 SERVO TIPPER INPUT/OUTPUT",
     {1: "GND REG1", 2: "GND REG1", 3: "SNS PAY", 4: "24V REG1"}),
    ("C14", "c14_sensor_payload.elmt", "C14 SERVO TIPPER PAY SENSE",
     {1: "GND REG1", 2: "NC", 3: "SNS PAY", 4: "24V REG1"}),
    ("C20", "c20_pgv_rs485.elmt", "C20 PGV RS485",
     {1: "GND REG1", 2: "RS485 B", 3: "RS485 A", 4: "24V REG1"}),
    ("C21", "c21_power_module_connector_48.elmt", "C21 48 POWER MODULE SUPPLY", XT60),
    ("C23", "c23_servo_left_supply.elmt", "C23 SERVO LEFT SUPPLY", XT60),
    ("C24", "c24_servo_tipper_supply.elmt", "C24 SERVO TIPPER SUPPLY", XT60),
    ("C25", "c25_servo_right_supply.elmt", "C25 SERVO RIGHT SUPPLY", XT60),
    ("C26", "c26_robocontroller_supply_io.elmt", "C26 ROBOCONTROLLER SUPPLY+IO",
     {1: "GND AON1", 2: "24V REG2", 3: "QST", 4: "24V AON1"}),
    ("C28", "c28_ipc_supply.elmt", "C28 IPC SUPPLY",
     {1: "+ 24V AON2", 2: "NC", 3: "GND AON2"}),
    ("C29", "c29_pay.elmt", "C29 PAY",
     {1: "GND REG3", 2: "GND 48V", 3: "48V", 4: "24V REG3"}),
    ("C30", "c30_robocontroller_interfaces.elmt", "C30 ROBOCONTROLLER INTERFACES",
     {1: "CAN L", 2: "CAN L", 3: "CAN SHIELD", 4: "RS485 B",
      5: "RS485 A", 6: "CAN SHIELD", 7: "CAN H", 8: "CAN H"}),
]
