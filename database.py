import sqlite3
import os
from datetime import datetime, date

def get_db_connection():
    """Create a database connection"""
    db_path = os.environ.get('DB_PATH', 'blood_donation.db')
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row  # This enables column access by name
    return conn

def init_db():
    """Initialize the database with tables"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Create Donors table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS donors (
            donor_id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            blood_group TEXT NOT NULL CHECK(blood_group IN ('A+', 'A-', 'B+', 'B-', 'O+', 'O-', 'AB+', 'AB-')),
            email TEXT UNIQUE,
            phone TEXT NOT NULL,
            date_of_birth DATE NOT NULL,
            gender TEXT CHECK(gender IN ('Male', 'Female', 'Other')),
            address TEXT,
            registration_date DATE DEFAULT (date('now'))
        )
    ''')
    
    # Create Donations table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS donations (
            donation_id INTEGER PRIMARY KEY AUTOINCREMENT,
            donor_id INTEGER NOT NULL,
            donation_date DATE NOT NULL DEFAULT (date('now')),
            blood_units REAL DEFAULT 1.0,
            hemoglobin_level REAL,
            donation_center TEXT,
            notes TEXT,
            FOREIGN KEY (donor_id) REFERENCES donors(donor_id) ON DELETE CASCADE
        )
    ''')
    
    # Create indexes for better query performance
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_donor_blood_group ON donors(blood_group)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_donation_date ON donations(donation_date)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_donation_donor ON donations(donor_id)')
    
    conn.commit()
    conn.close()
    print("Database initialized successfully!")

def calculate_age(date_of_birth):
    """Calculate age from date of birth"""
    if isinstance(date_of_birth, str):
        dob = datetime.strptime(date_of_birth, '%Y-%m-%d').date()
    else:
        dob = date_of_birth
    
    today = date.today()
    age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
    return age

def days_since_last_donation(donor_id):
    """Calculate days since last donation for a donor"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT donation_date 
        FROM donations 
        WHERE donor_id = ? 
        ORDER BY donation_date DESC 
        LIMIT 1
    ''', (donor_id,))
    
    result = cursor.fetchone()
    conn.close()
    
    if result:
        last_donation = datetime.strptime(result['donation_date'], '%Y-%m-%d').date()
        days = (date.today() - last_donation).days
        return days
    return None  # No previous donations

def is_donor_eligible(donor_id):
    """Check if donor is eligible to donate (56 days rule)"""
    days = days_since_last_donation(donor_id)
    
    if days is None:
        return True, None, "No previous donations"
    elif days >= 56:
        return True, days, "Eligible to donate"
    else:
        days_remaining = 56 - days
        return False, days, f"Not eligible. {days_remaining} days remaining"

def get_next_eligible_date(donor_id):
    """Get the next eligible donation date"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT donation_date 
        FROM donations 
        WHERE donor_id = ? 
        ORDER BY donation_date DESC 
        LIMIT 1
    ''', (donor_id,))
    
    result = cursor.fetchone()
    conn.close()
    
    if result:
        from datetime import timedelta
        last_donation = datetime.strptime(result['donation_date'], '%Y-%m-%d').date()
        next_date = last_donation + timedelta(days=56)
        return next_date
    return None

# Initialize database when this module is run
if __name__ == '__main__':
    init_db()