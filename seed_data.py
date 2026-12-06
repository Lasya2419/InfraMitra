"""
Seed script to initialize database and populate realistic sample locations
for railway stations and bus stands, along with an initial administrator account.
"""
from config import Config
from database import init_db, insert_location, create_admin_user, get_db
from qr_generator import generate_location_qr

def seed():
    print("Initializing SQLite database schemas...")
    Config.init_app()
    init_db()
    
    # 1. Create Initial Admin User (credentials sourced from Config / .env)
    admin_user = Config.INITIAL_ADMIN_USERNAME
    admin_pass = Config.INITIAL_ADMIN_PASSWORD
    conn = get_db()
    if not admin_pass:
        print("[INFO] INITIAL_ADMIN_PASSWORD is not set. Skipping automatic admin creation.")
        print("       Set INITIAL_ADMIN_PASSWORD in .env or run 'python create_admin.py' to provision an admin user.")
    else:
        print(f"Provisioning administrative account '{admin_user}'...")
        existing_admin = conn.execute("SELECT id FROM admin_users WHERE username = ?", (admin_user,)).fetchone()
        if not existing_admin:
            create_admin_user(admin_user, admin_pass, role="admin")
            print(f"  + Administrator '{admin_user}' provisioned.")
        else:
            print(f"  * Administrator '{admin_user}' already exists.")
    
    # 2. Sample Transit Locations
    locations_data = [
        {
            "location_id": "ST01-P01-T01",
            "facility_type": "railway",
            "facility_name": "KSR Central Railway Station",
            "platform_area": "Platform 1 (North End near Coach S3)",
            "asset_id": "Water Tap 01 - Drinking Fountain"
        },
        {
            "location_id": "ST01-P01-T02",
            "facility_type": "railway",
            "facility_name": "KSR Central Railway Station",
            "platform_area": "Platform 1 (Mid-Section near Waiting Hall)",
            "asset_id": "Water Tap 02 - Stainless Steel Cooler"
        },
        {
            "location_id": "ST01-P02-T01",
            "facility_type": "railway",
            "facility_name": "KSR Central Railway Station",
            "platform_area": "Platform 2 (South End Escalator)",
            "asset_id": "Water Tap 01 - General Hydrant"
        },
        {
            "location_id": "BS01-WP01",
            "facility_type": "bus",
            "facility_name": "Majestic Central Bus Terminal",
            "platform_area": "Bay 4 (Interstate Express Platform)",
            "asset_id": "Water Point 01 - Twin Faucet"
        },
        {
            "location_id": "BS01-DR01",
            "facility_type": "bus",
            "facility_name": "Majestic Central Bus Terminal",
            "platform_area": "Bay 7 (Suburban Arrivals Track)",
            "asset_id": "Drainage Grate & Culvert Area 01"
        },
        {
            "location_id": "ST02-P03-T01",
            "facility_type": "railway",
            "facility_name": "Yeshwantpur Junction Railway Station",
            "platform_area": "Platform 3 (Main Foot Overbridge)",
            "asset_id": "Water Tap 01 - Public RO Cooler"
        }
    ]
    
    for loc in locations_data:
        existing = conn.execute("SELECT id FROM locations WHERE location_id = ?", (loc["location_id"],)).fetchone()
        if not existing:
            qr_file = generate_location_qr(
                loc["location_id"],
                asset_name=loc["asset_id"],
                facility_name=loc["facility_name"],
                base_url=Config.APP_BASE_URL
            )
            insert_location(
                loc["location_id"],
                loc["facility_type"],
                loc["facility_name"],
                loc["platform_area"],
                loc["asset_id"],
                qr_file
            )
            print(f"  + Added Location: {loc['location_id']} - {loc['asset_id']}")
        else:
            print(f"  * Location {loc['location_id']} already exists.")
            
    conn.close()
    print("Database seeding completed successfully.")

if __name__ == "__main__":
    seed()
