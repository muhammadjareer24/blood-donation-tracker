from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from database import (
    get_db_connection, init_db, calculate_age, is_donor_eligible, 
    days_since_last_donation, get_next_eligible_date
)
from datetime import date, datetime
import os
import sqlite3

app = Flask(__name__)
app.secret_key = 'secret-key'

init_db()

@app.route('/')
def index():
    """Dashboard - Home page with statistics"""
    conn = get_db_connection()
    
    total_donors = conn.execute('SELECT COUNT(*) as count FROM donors').fetchone()['count']

    total_donations = conn.execute('SELECT COUNT(*) as count FROM donations').fetchone()['count']

    
    
    blood_group_stats = conn.execute('''
        SELECT d.blood_group, COUNT(don.donation_id) as donation_count
        FROM donors d
        LEFT JOIN donations don ON d.donor_id = don.donor_id
        GROUP BY d.blood_group
        ORDER BY d.blood_group
    ''').fetchall()
    
    recent_donations = conn.execute('''
        SELECT don.donation_id, don.donation_date, don.blood_units, 
               d.full_name, d.blood_group
        FROM donations don
        JOIN donors d ON don.donor_id = d.donor_id
        ORDER BY don.donation_date DESC
        LIMIT 10
    ''').fetchall()
    
    conn.close()

    eligible_count = 0
    eligible_count = 0
    conn = get_db_connection()
    all_donors = conn.execute('SELECT donor_id FROM donors').fetchall()
    conn.close()
    
    for donor in all_donors:
        eligible, _, _ = is_donor_eligible(donor['donor_id'])
        if eligible:
            eligible_count += 1
    
    return render_template('index.html', 
                         total_donors=total_donors,
                         total_donations=total_donations,
                         eligible_count=eligible_count,
                         blood_group_stats=blood_group_stats,
                         recent_donations=recent_donations)

@app.route('/donors')
def donors():
    """View all donors with optional filtering"""
    blood_group_filter = request.args.get('blood_group', '')
    search_query = request.args.get('search', '')
    
    conn = get_db_connection()
    
    query = 'SELECT * FROM donors WHERE 1=1'
    params = []
    
    if blood_group_filter:
        query += ' AND blood_group = ?'
        params.append(blood_group_filter)
    
    if search_query:
        query += ' AND full_name LIKE ?'
        params.append(f'%{search_query}%')
    
    query += ' ORDER BY registration_date DESC'
    
    donors_list = conn.execute(query, params).fetchall()
    conn.close()
    
    donors_with_eligibility = []
    for donor in donors_list:
        donor_dict = dict(donor)
        eligible, days, message = is_donor_eligible(donor['donor_id'])
        donor_dict['eligible'] = eligible
        donor_dict['days_since_last'] = days
        donor_dict['eligibility_message'] = message
        donor_dict['age'] = calculate_age(donor['date_of_birth'])
        donors_with_eligibility.append(donor_dict)
    
    return render_template('donors.html', donors=donors_with_eligibility, 
                         blood_group_filter=blood_group_filter,
                         search_query=search_query)

@app.route('/donors/add', methods=['GET', 'POST'])
def add_donor():
    """Add a new donor"""
    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        blood_group = request.form.get('blood_group', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()
        date_of_birth = request.form.get('date_of_birth', '').strip()
        gender = request.form.get('gender', '').strip()
        address = request.form.get('address', '').strip()
        if not full_name or not blood_group or not email or not date_of_birth or not phone:
            flash('Please fill in all required fields (name, email, phone, blood group, date of birth).', 'error')
            return redirect(url_for('add_donor'))
        
        try:
            age = calculate_age(date_of_birth)
        except Exception:
            flash('Invalid date of birth format. Use YYYY-MM-DD.', 'error')
            return redirect(url_for('add_donor'))

        if age < 18:
            flash('Donor must be at least 18 years old.', 'error')
            return redirect(url_for('add_donor'))

        conn = get_db_connection()
        try:
            conn.execute('''
                INSERT INTO donors (full_name, blood_group, email, phone, date_of_birth, gender, address)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (full_name, blood_group, email, phone or '', date_of_birth, gender or None, address or None))
            conn.commit()
            flash('Donor registered successfully!', 'success')
            return redirect(url_for('donors'))
        except sqlite3.IntegrityError as e:
            err = str(e)
            if 'UNIQUE constraint failed' in err and 'donors.email' in err:
                flash('Email already exists. Please use a different email.', 'error')
            else:
                flash(f'Error registering donor: {err}', 'error')
        finally:
            conn.close()
    
    return render_template('add_donor.html')

@app.route('/donors/delete/<int:donor_id>', methods=['POST'])
def delete_donor(donor_id):
    """Delete a donor"""
    conn = get_db_connection()
    conn.execute('DELETE FROM donors WHERE donor_id = ?', (donor_id,))
    conn.commit()
    conn.close()
    flash('Donor deleted successfully!', 'success')
    return redirect(url_for('donors'))

@app.route('/donations')
def donations():
    """View all donations"""
    date_from = request.args.get('date_from', '')
    date_to = request.args.get('date_to', '')
    
    conn = get_db_connection()
    
    query = '''
        SELECT don.*, d.full_name, d.blood_group
        FROM donations don
        JOIN donors d ON don.donor_id = d.donor_id
        WHERE 1=1
    '''
    params = []
    
    if date_from:
        query += ' AND don.donation_date >= ?'
        params.append(date_from)
    
    if date_to:
        query += ' AND don.donation_date <= ?'
        params.append(date_to)
    
    query += ' ORDER BY don.donation_date DESC'
    
    donations_list = conn.execute(query, params).fetchall()
    conn.close()
    
    return render_template('donations.html', donations=donations_list,
                         date_from=date_from, date_to=date_to)

@app.route('/donations/add', methods=['GET', 'POST'])
def add_donation():
    """Record a new donation"""
    if request.method == 'POST':
        donor_id_raw = request.form.get('donor_id', '').strip()
        donation_date = request.form.get('donation_date', '').strip()
        blood_units = request.form.get('blood_units', '').strip()
        hemoglobin_level = request.form.get('hemoglobin_level', '')
        donation_center = request.form.get('donation_center', '')
        notes = request.form.get('notes', '')

        try:
            donor_id = int(donor_id_raw)
        except (ValueError, TypeError):
            flash('Please select a valid donor.', 'error')
            return redirect(url_for('add_donation'))
        conn = get_db_connection()
        donor_row = conn.execute('SELECT donor_id FROM donors WHERE donor_id = ?', (donor_id,)).fetchone()
        if not donor_row:
            conn.close()
            flash('Selected donor does not exist.', 'error')
            return redirect(url_for('add_donation'))

        eligible, days, message = is_donor_eligible(donor_id)
        if not eligible:
            conn.close()
            flash(f'Donor is not eligible to donate. {message}', 'error')
            return redirect(url_for('add_donation'))

        conn.execute('''
            INSERT INTO donations (donor_id, donation_date, blood_units, hemoglobin_level, donation_center, notes)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (donor_id, donation_date, blood_units, hemoglobin_level or None, donation_center or None, notes or None))
        conn.commit()
        conn.close()

        flash('Donation recorded successfully!', 'success')
        return redirect(url_for('donations'))
    
    conn = get_db_connection()
    donors_list = conn.execute('SELECT donor_id, full_name, blood_group FROM donors ORDER BY full_name').fetchall()
    conn.close()
    return render_template('add_donations.html', donors=donors_list)

@app.route('/eligibility')
def eligibility():
    """Check donor eligibility status"""
    conn = get_db_connection()
    donors_list = conn.execute('SELECT * FROM donors ORDER BY full_name').fetchall()
    conn.close()
    
    eligibility_data = []
    for donor in donors_list:
        donor_dict = dict(donor)
        eligible, days, message = is_donor_eligible(donor['donor_id'])
        next_date = get_next_eligible_date(donor['donor_id'])
        
        donor_dict['eligible'] = eligible
        donor_dict['days_since_last'] = days if days is not None else 'N/A'
        donor_dict['eligibility_message'] = message
        donor_dict['next_eligible_date'] = next_date if next_date else 'Eligible now'
        eligibility_data.append(donor_dict)
    
    return render_template('eligibility.html', donors=eligibility_data)

if __name__ == '__main__':
    app.run(debug=True)