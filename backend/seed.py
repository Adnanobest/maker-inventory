import argparse
from sqlalchemy import select
from database import Base, SessionLocal, engine
from models import Component, Project, ProjectItem, StorageLocation


def build_locations() -> list[StorageLocation]:
    """Creates 12 deterministic storage locations (3 Cabinets x 4 Drawers)."""
    cabinets = ["Cabinet A", "Cabinet B", "Cabinet C"]
    locations = []
    for cabinet in cabinets:
        for drawer_num in range(1, 5):
            locations.append(
                StorageLocation(
                    cabinet=cabinet,
                    drawer=f"Drawer {drawer_num}",
                    compartment="Bin 1",
                )
            )
    return locations


def build_components(locations: list[StorageLocation]) -> list[Component]:
    """
    Creates 40 deterministic hardware components with exactly 3 low-stock alerts:
      1. 100nF Ceramic Capacitor 0805 (15 / 50)
      2. AMS1117-3.3 LDO Regulator (3 / 10)
      3. BME280 Environmental Sensor (0 / 5)
    """
    # Locations index map:
    # 0..3 -> Cabinet A (Resistors)
    # 4..7 -> Cabinet B (Capacitors & Diodes)
    # 8..11 -> Cabinet C (ICs & Sensors)
    specs = [
        # --- Resistors (16 items, Cabinet A) ---
        ("100Ω Resistor 1/4W 5%", "Resistor", "Through-Hole", 120, 25, 0.02, locations[0]),
        ("220Ω Resistor 1/4W 5%", "Resistor", "Through-Hole", 150, 25, 0.02, locations[0]),
        ("330Ω Resistor 1/4W 5%", "Resistor", "Through-Hole", 110, 25, 0.02, locations[0]),
        ("470Ω Resistor 1/4W 5%", "Resistor", "Through-Hole", 95, 20, 0.02, locations[0]),
        ("1kΩ Resistor 1/4W 5%", "Resistor", "Through-Hole", 200, 30, 0.02, locations[1]),
        ("2.2kΩ Resistor 1/4W 5%", "Resistor", "Through-Hole", 85, 20, 0.02, locations[1]),
        ("4.7kΩ Resistor 1/4W 5%", "Resistor", "Through-Hole", 140, 25, 0.02, locations[1]),
        ("5.1kΩ Resistor 1/4W 1%", "Resistor", "Through-Hole", 90, 20, 0.03, locations[1]),
        ("10kΩ Resistor 1/4W 5%", "Resistor", "Through-Hole", 250, 40, 0.02, locations[2]),
        ("22kΩ Resistor 1/4W 5%", "Resistor", "Through-Hole", 80, 20, 0.02, locations[2]),
        ("47kΩ Resistor 1/4W 5%", "Resistor", "Through-Hole", 75, 20, 0.02, locations[2]),
        ("100kΩ Resistor 1/4W 5%", "Resistor", "Through-Hole", 130, 25, 0.02, locations[2]),
        ("220kΩ Resistor 1/4W 5%", "Resistor", "Through-Hole", 65, 15, 0.02, locations[3]),
        ("470kΩ Resistor 1/4W 5%", "Resistor", "Through-Hole", 60, 15, 0.02, locations[3]),
        ("1MΩ Resistor 1/4W 5%", "Resistor", "Through-Hole", 70, 15, 0.02, locations[3]),
        ("10kΩ SMD Resistor 0805", "Resistor", "SMD 0805", 300, 50, 0.01, locations[3]),
        # --- Capacitors & Diodes (14 items, Cabinet B) ---
        ("100nF Ceramic Capacitor 0805", "Capacitor", "SMD 0805", 15, 50, 0.03, locations[4]),  # Low Stock #1
        ("22pF Ceramic Capacitor 0805", "Capacitor", "SMD 0805", 180, 30, 0.02, locations[4]),
        ("10nF Ceramic Capacitor 0805", "Capacitor", "SMD 0805", 140, 30, 0.02, locations[4]),
        ("1uF Ceramic Capacitor 0805", "Capacitor", "SMD 0805", 110, 25, 0.04, locations[4]),
        ("10uF Ceramic Capacitor 0805", "Capacitor", "SMD 0805", 95, 20, 0.06, locations[5]),
        ("10uF Electrolytic Capacitor 25V", "Capacitor", "Through-Hole", 80, 15, 0.08, locations[5]),
        ("47uF Electrolytic Capacitor 25V", "Capacitor", "Through-Hole", 65, 15, 0.10, locations[5]),
        ("100uF Electrolytic Capacitor 25V", "Capacitor", "Through-Hole", 75, 15, 0.12, locations[6]),
        ("470uF Electrolytic Capacitor 16V", "Capacitor", "Through-Hole", 45, 10, 0.18, locations[6]),
        ("1N4148 Switching Diode", "Diode", "DO-35", 160, 30, 0.03, locations[7]),
        ("1N4007 Rectifier Diode", "Diode", "DO-41", 120, 25, 0.04, locations[7]),
        ("1N5819 Schottky Diode", "Diode", "DO-41", 85, 20, 0.06, locations[7]),
        ("SS34 SMD Schottky Diode", "Diode", "SMA", 70, 15, 0.08, locations[7]),
        ("5.1V Zener Diode 1N4733A", "Diode", "DO-41", 55, 15, 0.05, locations[7]),
        # --- ICs, Regulators & Sensors (10 items, Cabinet C) ---
        ("AMS1117-3.3 LDO Regulator", "IC", "SOT-223", 3, 10, 0.35, locations[8]),  # Low Stock #2
        ("AMS1117-5.0 LDO Regulator", "IC", "SOT-223", 28, 10, 0.35, locations[8]),
        ("LM7805 5V Linear Regulator", "IC", "TO-220", 35, 10, 0.45, locations[8]),
        ("NE555 Precision Timer IC", "IC", "DIP-8", 42, 10, 0.25, locations[9]),
        ("LM358 Dual Op-Amp IC", "IC", "DIP-8", 38, 10, 0.30, locations[9]),
        ("74HC595 Shift Register IC", "IC", "DIP-16", 30, 10, 0.40, locations[9]),
        ("ESP32-WROOM-32 Wi-Fi/BLE Module", "Microcontroller", "SMD Module", 18, 5, 3.80, locations[10]),
        ("BME280 Environmental Sensor", "Sensor", "Breakout", 0, 5, 4.50, locations[11]),  # Low Stock #3 (Shortage)
        ("DHT22 Temperature & Humidity Sensor", "Sensor", "Through-Hole", 14, 5, 2.90, locations[11]),
        ("HC-SR04 Ultrasonic Distance Sensor", "Sensor", "Module", 16, 5, 1.75, locations[11]),
    ]

    return [
        Component(
            name=name,
            category=category,
            package_type=package_type,
            quantity=quantity,
            min_threshold=min_threshold,
            unit_price=unit_price,
            location=location,
        )
        for name, category, package_type, quantity, min_threshold, unit_price, location in specs
    ]


def seed_database(reset: bool = False) -> None:
    if reset:
        print("Resetting database tables...")
        Base.metadata.drop_all(bind=engine)

    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        if not reset:
            existing = db.scalar(select(Component.id).limit(1))
            if existing is not None:
                print("Database already contains seeded components. Use --reset to recreate.")
                return

        locations = build_locations()
        db.add_all(locations)
        db.flush()

        components = build_components(locations)
        db.add_all(components)
        db.flush()

        comp_by_name = {c.name: c for c in components}

        # Project 1: 100% buildable (includes Component ID 1: 100Ω Resistor 1/4W 5%)
        project_regulator = Project(
            name="5V USB-C Regulator",
            description="Regulated 5V power supply module with USB-C CC pull-down resistors and status LED.",
            items=[
                ProjectItem(component_id=comp_by_name["100Ω Resistor 1/4W 5%"].id, quantity_required=1),
                ProjectItem(component_id=comp_by_name["5.1kΩ Resistor 1/4W 1%"].id, quantity_required=2),
                ProjectItem(component_id=comp_by_name["1kΩ Resistor 1/4W 5%"].id, quantity_required=1),
                ProjectItem(component_id=comp_by_name["100nF Ceramic Capacitor 0805"].id, quantity_required=2),
                ProjectItem(component_id=comp_by_name["10uF Ceramic Capacitor 0805"].id, quantity_required=1),
                ProjectItem(component_id=comp_by_name["100uF Electrolytic Capacitor 25V"].id, quantity_required=1),
                ProjectItem(component_id=comp_by_name["1N5819 Schottky Diode"].id, quantity_required=1),
                ProjectItem(component_id=comp_by_name["AMS1117-5.0 LDO Regulator"].id, quantity_required=1),
            ],
        )

        # Project 2: Blocked by BME280 Environmental Sensor shortage (0 in stock)
        project_weather = Project(
            name="ESP32 Weather Station",
            description="Wi-Fi environmental monitoring node measuring temperature, humidity, and barometric pressure.",
            items=[
                ProjectItem(component_id=comp_by_name["ESP32-WROOM-32 Wi-Fi/BLE Module"].id, quantity_required=1),
                ProjectItem(component_id=comp_by_name["BME280 Environmental Sensor"].id, quantity_required=1),
                ProjectItem(component_id=comp_by_name["AMS1117-3.3 LDO Regulator"].id, quantity_required=1),
                ProjectItem(component_id=comp_by_name["100nF Ceramic Capacitor 0805"].id, quantity_required=2),
                ProjectItem(component_id=comp_by_name["10uF Ceramic Capacitor 0805"].id, quantity_required=1),
                ProjectItem(component_id=comp_by_name["4.7kΩ Resistor 1/4W 5%"].id, quantity_required=2),
                ProjectItem(component_id=comp_by_name["10kΩ Resistor 1/4W 5%"].id, quantity_required=1),
            ],
        )

        db.add_all([project_regulator, project_weather])
        db.commit()
        print(
            f"Seeded {len(locations)} storage locations, "
            f"{len(components)} components (3 low-stock alerts), and 2 demo projects."
        )
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed SmartMaker inventory database.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Drop and recreate all tables before seeding.",
    )
    args = parser.parse_args()
    seed_database(reset=args.reset)