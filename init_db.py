# init_db.py

from app import app, db

def initialize_database():
    with app.app_context():
        print("🚀 Connecting to database...")
        db.create_all()
        print("✅ All tables created successfully!")

        # Show what tables exist
        inspector = db.inspect(db.engine)
        print("\n📋 Tables in your database:")
        for table in inspector.get_table_names():
            print(f" - {table}")

if __name__ == "__main__":
    initialize_database()
