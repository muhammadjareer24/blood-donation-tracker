from database import get_db_connection, calculate_age, days_since_last_donation, is_donor_eligible

# Donor Operations...
def add_donor(full_name, blood_group, email, phone, date_of_birth, gender, address):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO donors (full_name, blood_group, email, phone, date_of_birth, gender, address)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (full_name, blood_group, email, phone, date_of_birth, gender, address))
    conn.commit()
    conn.close()


def get_all_donors():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM donors ORDER BY donor_id DESC')
    donors = cursor.fetchall()
    conn.close()
    return donors


def get_donor_by_id(donor_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM donors WHERE donor_id = ?', (donor_id,))
    donor = cursor.fetchone()
    conn.close()
    return donor


def delete_donor(donor_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM donors WHERE donor_id = ?', (donor_id,))
    conn.commit()
    conn.close()


# Donation Operations...
def add_donation(donor_id, blood_units, hemoglobin_level=None, donation_center=None, notes=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO donations (donor_id, blood_units, hemoglobin_level, donation_center, notes)
        VALUES (?, ?, ?, ?, ?)
    ''', (donor_id, blood_units, hemoglobin_level, donation_center, notes))
    conn.commit()
    conn.close()


def get_all_donations():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT donations.*, donors.full_name, donors.blood_group
        FROM donations
        JOIN donors ON donations.donor_id = donors.donor_id
        ORDER BY donation_date DESC
    ''')
    donations = cursor.fetchall()
    conn.close()
    return donations


def get_donations_by_donor(donor_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT * FROM donations WHERE donor_id = ? ORDER BY donation_date DESC
    ''', (donor_id,))
    donations = cursor.fetchall()
    conn.close()
    return donations

# Eligibility & Stats...
def get_donor_status(donor_id):
    eligible, days, message = is_donor_eligible(donor_id)
    return {"eligible": eligible, "days_since_last": days, "message": message}
