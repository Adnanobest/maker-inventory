import argparse
import sys
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from database import Base, SessionLocal, engine
from models import Component, Project, ProjectItem, StorageLocation


def get_seed_locations() -> list[dict[str, str]]:
    """Generates 3 cabinets with 4 drawers each (12 total storage locations)."""
    locations: list[dict[str, str]] = []
    cabinets = [
        ("Cabinet A", "Resistors"),
        ("Cabinet B", "Capacitors & Diodes"),
        ("Cabinet C", "ICs, Sensors & Connectors"),
    ]
    for cabinet_name, _desc in cabinets:
        for drawer_num in range(1, 5):
            locations.append(
                {
                    "cabinet": cabinet_name,
                    "drawer": f"D{drawer_num}",
                    "compartment": f"C-0{drawer_num}",
                }
            )
    return locations


def get_seed_components(loc_map: dict[tuple[str, str], int]) -> list[dict[str, object]]:
    """
    Returns 40 deterministic hardware components.
    Exactly 3 items have quantity <= min_threshold to trigger low-stock badges.
    """
    return [
        # --- CABINET A: RESISTORS (12 items across D1-D4) ---
        {"name": "100Ω Resistor 1/4W", "category": "Resistor", "package_type": "Through-Hole", "quantity": 200, "min_threshold": 25, "unit_price": 0.02, "location_id": loc_map[("Cabinet A", "D1")]},
        {"name": "220Ω Resistor 1/4W", "category": "Resistor", "package_type": "Through-Hole", "quantity": 180, "min_threshold": 25, "unit_price": 0.02, "location_id": loc_map[("Cabinet A", "D1")]},
        {"name": "330Ω Resistor 1/4W", "category": "Resistor", "package_type": "Through-Hole", "quantity": 150, "min_threshold": 25, "unit_price": 0.02, "location_id": loc_map[("Cabinet A", "D1")]},
        {"name": "470Ω Resistor 1/4W", "category": "Resistor", "package_type": "Through-Hole", "quantity": 160, "min_threshold": 25, "unit_price": 0.02, "location_id": loc_map[("Cabinet A", "D2")]},
        {"name": "1kΩ Resistor 1/4W", "category": "Resistor", "package_type": "Through-Hole", "quantity": 300, "min_threshold": 50, "unit_price": 0.02, "location_id": loc_map[("Cabinet A", "D2")]},
        {"name": "2.2kΩ Resistor 1/4W", "category": "Resistor", "package_type": "Through-Hole", "quantity": 140, "min_threshold": 25, "unit_price": 0.02, "location_id": loc_map[("Cabinet A", "D2")]},
        {"name": "4.7kΩ Resistor 1/4W", "category": "Resistor", "package_type": "Through-Hole", "quantity": 190, "min_threshold": 30, "unit_price": 0.02, "location_id": loc_map[("Cabinet A", "D3")]},
        {"name": "10kΩ Resistor 1/4W", "category": "Resistor", "package_type": "Through-Hole", "quantity": 250, "min_threshold": 50, "unit_price": 0.02, "location_id": loc_map[("Cabinet A", "D3")]},
        {"name": "47kΩ Resistor 1/4W", "category": "Resistor", "package_type": "Through-Hole", "quantity": 120, "min_threshold": 20, "unit_price": 0.02, "location_id": loc_map[("Cabinet A", "D3")]},
        {"name": "100kΩ Resistor 1/4W", "category": "Resistor", "package_type": "Through-Hole", "quantity": 130, "min_threshold": 20, "unit_price": 0.02, "location_id": loc_map[("Cabinet A", "D4")]},
        {"name": "1MΩ Resistor 1/4W", "category": "Resistor", "package_type": "Through-Hole", "quantity": 85, "min_threshold": 15, "unit_price": 0.02, "location_id": loc_map[("Cabinet A", "D4")]},
        {"name": "5.1kΩ Resistor 0805", "category": "Resistor", "package_type": "SMD 0805", "quantity": 200, "min_threshold": 40, "unit_price": 0.01, "location_id": loc_map[("Cabinet A", "D4")]},

        # --- CABINET B: CAPACITORS, INDUCTORS & DIODES (12 items across D1-D4) ---
        # LOW STOCK #1 (15 <= 50)
        {"name": "100nF Ceramic Capacitor 0805", "category": "Capacitor", "package_type": "SMD 0805", "quantity": 15, "min_threshold": 50, "unit_price": 0.02, "location_id": loc_map[("Cabinet B", "D1")]},
        {"name": "1uF Ceramic Capacitor 0805", "category": "Capacitor", "package_type": "SMD 0805", "quantity": 110, "min_threshold": 30, "unit_price": 0.03, "location_id": loc_map[("Cabinet B", "D1")]},
        {"name": "10uF Tantalum Capacitor", "category": "Capacitor", "package_type": "SMD 1206", "quantity": 80, "min_threshold": 20, "unit_price": 0.18, "location_id": loc_map[("Cabinet B", "D1")]},
        {"name": "22pF Ceramic Disc Capacitor", "category": "Capacitor", "package_type": "Through-Hole", "quantity": 140, "min_threshold": 30, "unit_price": 0.03, "location_id": loc_map[("Cabinet B", "D2")]},
        {"name": "47uF Electrolytic Capacitor", "category": "Capacitor", "package_type": "Through-Hole", "quantity": 75, "min_threshold": 15, "unit_price": 0.08, "location_id": loc_map[("Cabinet B", "D2")]},
        {"name": "100uF Electrolytic Capacitor", "category": "Capacitor", "package_type": "Through-Hole", "quantity": 60, "min_threshold": 15, "unit_price": 0.10, "location_id": loc_map[("Cabinet B", "D2")]},
        {"name": "1N4148 Switching Diode", "category": "Diode", "package_type": "DO-35", "quantity": 200, "min_threshold": 40, "unit_price": 0.03, "location_id": loc_map[("Cabinet B", "D3")]},
        {"name": "1N4007 Rectifier Diode", "category": "Diode", "package_type": "DO-41", "quantity": 150, "min_threshold": 30, "unit_price": 0.04, "location_id": loc_map[("Cabinet B", "D3")]},
        {"name": "1N5819 Schottky Diode", "category": "Diode", "package_type": "DO-41", "quantity": 95, "min_threshold": 20, "unit_price": 0.08, "location_id": loc_map[("Cabinet B", "D3")]},
        {"name": "SS34 SMD Schottky Diode", "category": "Diode", "package_type": "SMA", "quantity": 80, "min_threshold": 20, "unit_price": 0.12, "location_id": loc_map[("Cabinet B", "D4")]},
        {"name": "10uH Power Inductor", "category": "Inductor", "package_type": "SMD CD54", "quantity": 45, "min_threshold": 10, "unit_price": 0.25, "location_id": loc_map[("Cabinet B", "D4")]},
        {"name": "100uH Toroid Inductor", "category": "Inductor", "package_type": "Through-Hole", "quantity": 30, "min_threshold": 10, "unit_price": 0.40, "location_id": loc_map[("Cabinet B", "D4")]},

        # --- CABINET C: ICs, SENSORS, LEDs & CONNECTORS (16 items across D1-D4) ---
        {"name": "AMS1117-5.0 LDO Regulator", "category": "IC", "package_type": "SOT-223", "quantity": 40, "min_threshold": 10, "unit_price": 0.35, "location_id": loc_map[("Cabinet C", "D1")]},
        # LOW STOCK #2 (3 <= 10)
        {"name": "AMS1117-3.3 LDO Regulator", "category": "IC", "package_type": "SOT-223", "quantity": 3, "min_threshold": 10, "unit_price": 0.35, "location_id": loc_map[("Cabinet C", "D1")]},
        {"name": "ESP32-WROOM-32E Module", "category": "Microcontroller", "package_type": "SMD Module", "quantity": 18, "min_threshold": 5, "unit_price": 3.80, "location_id": loc_map[("Cabinet C", "D1")]},
        {"name": "ATmega328P-PU Microcontroller", "category": "Microcontroller", "package_type": "DIP-28", "quantity": 14, "min_threshold": 5, "unit_price": 2.40, "location_id": loc_map[("Cabinet C", "D1")]},
        {"name": "STM32F103C8T6 Minimum System", "category": "Microcontroller", "package_type": "Module", "quantity": 10, "min_threshold": 4, "unit_price": 2.90, "location_id": loc_map[("Cabinet C", "D2")]},
        {"name": "NE555P Timer IC", "category": "IC", "package_type": "DIP-8", "quantity": 55, "min_threshold": 15, "unit_price": 0.25, "location_id": loc_map[("Cabinet C", "D2")]},
        {"name": "LM358 Dual Op-Amp", "category": "IC", "package_type": "DIP-8", "quantity": 48, "min_threshold": 10, "unit_price": 0.22, "location_id": loc_map[("Cabinet C", "D2")]},
        {"name": "2N2222A NPN Transistor", "category": "Transistor", "package_type": "TO-92", "quantity": 120, "min_threshold": 25, "unit_price": 0.05, "location_id": loc_map[("Cabinet C", "D2")]},
        {"name": "IRFZ44N N-Channel MOSFET", "category": "Transistor", "package_type": "TO-220", "quantity": 35, "min_threshold": 10, "unit_price": 0.55, "location_id": loc_map[("Cabinet C", "D3")]},
        # LOW STOCK #3 & PROJECT 2 SHORTAGE (0 <= 5)
        {"name": "BME280 Environmental Sensor", "category": "Sensor", "package_type": "Breakout Module", "quantity": 0, "min_threshold": 5, "unit_price": 4.50, "location_id": loc_map[("Cabinet C", "D3")]},
        {"name": "0.96\" I2C OLED Display", "category": "Display", "package_type": "4-Pin Module", "quantity": 12, "min_threshold": 4, "unit_price": 2.75, "location_id": loc_map[("Cabinet C", "D3")]},
        {"name": "USB-C 16-Pin Receptacle", "category": "Connector", "package_type": "SMD Mid-Mount", "quantity": 25, "min_threshold": 10, "unit_price": 0.45, "location_id": loc_map[("Cabinet C", "D3")]},
        {"name": "Green LED 0805", "category": "LED", "package_type": "SMD 0805", "quantity": 120, "min_threshold": 30, "unit_price": 0.03, "location_id": loc_map[("Cabinet C", "D4")]},
        {"name": "Red LED 5mm", "category": "LED", "package_type": "Through-Hole", "quantity": 160, "min_threshold": 30, "unit_price": 0.03, "location_id": loc_map[("Cabinet C", "D4")]},
        {"name": "Tactile Push Button 6x6mm", "category": "Switch", "package_type": "Through-Hole", "quantity": 90, "min_threshold": 20, "unit_price": 0.06, "location_id": loc_map[("Cabinet C", "D4")]},
        {"name": "40-Pin Male Header Strip", "category": "Connector", "package_type": "2.54mm Pitch", "quantity": 65, "min_threshold": 15, "unit_price": 0.15, "location_id": loc_map[("Cabinet C", "D4")]},
    ]


def seed_database(reset: bool = False) -> None:
    print(f"Target database: {engine.url.render_as_string(hide_password=True)}")

    if reset:
        print("Resetting PostgreSQL schema (dropping and recreating all tables)...")
        Base.metadata.drop_all(bind=engine)

    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        try:
            existing_count = db.scalar(select(func.count()).select_from(Component)) or 0
            if existing_count > 0 and not reset:
                print(
                    f"Database already contains {existing_count} components. "
                    "Run `python seed.py --reset` to wipe and re-seed."
                )
                return

            # 1. Insert 12 Storage Locations (3 Cabinets x 4 Drawers)
            loc_records: list[StorageLocation] = []
            for loc_data in get_seed_locations():
                loc_obj = StorageLocation(**loc_data)
                db.add(loc_obj)
                loc_records.append(loc_obj)
            db.flush()

            loc_map: dict[tuple[str, str], int] = {
                (loc.cabinet, loc.drawer): loc.id for loc in loc_records
            }

            # 2. Insert 40 Hardware Components
            comp_records: list[Component] = []
            for comp_data in get_seed_components(loc_map):
                comp_obj = Component(**comp_data)
                db.add(comp_obj)
                comp_records.append(comp_obj)
            db.flush()

            comp_by_name: dict[str, int] = {c.name: c.id for c in comp_records}

            # 3. Insert Demo Project 1: 100% Buildable
            proj_usb = Project(
                name="5V USB-C Regulator",
                description="Compact USB-C 5V power delivery breakout with CC1/CC2 5.1k pulldown resistors and status LED.",
            )
            db.add(proj_usb)
            db.flush()

            usb_bom = [
                ("USB-C 16-Pin Receptacle", 1),
                ("AMS1117-5.0 LDO Regulator", 1),
                ("5.1kΩ Resistor 0805", 2),
                ("10uF Tantalum Capacitor", 2),
                ("100nF Ceramic Capacitor 0805", 2),
                ("Green LED 0805", 1),
                ("1kΩ Resistor 1/4W", 1),
            ]
            for part_name, qty in usb_bom:
                db.add(
                    ProjectItem(
                        project_id=proj_usb.id,
                        component_id=comp_by_name[part_name],
                        quantity_required=qty,
                    )
                )

            # 4. Insert Demo Project 2: Blocked by 1 Shortage (BME280 has 0 in stock)
            proj_weather = Project(
                name="ESP32 Weather Station",
                description="Wi-Fi environmental telemetry node with OLED display and BME280 temperature/humidity/pressure sensor.",
            )
            db.add(proj_weather)
            db.flush()

            weather_bom = [
                ("ESP32-WROOM-32E Module", 1),
                ("BME280 Environmental Sensor", 1),  # 0 in stock -> triggers shortage!
                ("AMS1117-3.3 LDO Regulator", 1),
                ("0.96\" I2C OLED Display", 1),
                ("10kΩ Resistor 1/4W", 4),
                ("100uF Electrolytic Capacitor", 2),
                ("Tactile Push Button 6x6mm", 2),
            ]
            for part_name, qty in weather_bom:
                db.add(
                    ProjectItem(
                        project_id=proj_weather.id,
                        component_id=comp_by_name[part_name],
                        quantity_required=qty,
                    )
                )

            db.commit()
            _print_summary(db)
        except Exception:
            db.rollback()
            raise


def _print_summary(db: Session) -> None:
    loc_count = db.scalar(select(func.count()).select_from(StorageLocation))
    comp_count = db.scalar(select(func.count()).select_from(Component))
    low_stock_count = db.scalar(
        select(func.count())
        .select_from(Component)
        .where(Component.quantity <= Component.min_threshold)
    )
    proj_count = db.scalar(select(func.count()).select_from(Project))

    print("\n" + "=" * 52)
    print(" MAKER INVENTORY DETERMINISTIC SEED COMPLETE")
    print("=" * 52)
    print(f" Storage Locations : {loc_count} (3 Cabinets x 4 Drawers)")
    print(f" Total Components  : {comp_count}")
    print(f" Low-Stock Alerts  : {low_stock_count} components flagged")
    print(f" BOM Projects      : {proj_count}")
    print("   1. '5V USB-C Regulator'    -> [READY TO BUILD]")
    print("   2. 'ESP32 Weather Station' -> [SHORT 1x BME280]")
    print("=" * 52 + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed the Maker Inventory database.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Drop all existing tables and re-seed from scratch.",
    )
    args = parser.parse_args()

    try:
        seed_database(reset=args.reset)
    except OperationalError as exc:
        print(
            f"Could not connect to PostgreSQL. Verify the server is running and .env matches.\nDetails: {exc}",
            file=sys.stderr,
        )
        sys.exit(1)
    except Exception as exc:
        print(f"Error seeding database: {exc}", file=sys.stderr)
        sys.exit(1)
    finally:
        engine.dispose()