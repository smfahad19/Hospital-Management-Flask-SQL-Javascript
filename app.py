from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from flask_mysqldb import MySQL
from datetime import datetime, timedelta
import hashlib
import re
import os
from functools import wraps

app = Flask(__name__)
app.secret_key = 'hospital_secret_key_12345'

# MySQL Configuration
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = 'fahad497'
app.config['MYSQL_DB'] = 'hospital_db'
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'

mysql = MySQL(app)

# Login required decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'loggedin' not in session:
            flash('Please log in first!', 'danger')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Role-based access control
def role_required(*roles):
    def wrapper(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'role' not in session or session['role'] not in roles:
                flash('You do not have permission to access this page!', 'danger')
                return redirect(url_for('login'))
            return f(*args, **kwargs)
        return decorated_function
    return wrapper

# Hash password
def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

# Initialize database
def init_db():
    try:
        with app.app_context():
            cur = mysql.connection.cursor()
            
            # Drop existing tables (in correct order to avoid foreign key constraints)
            cur.execute('DROP VIEW IF EXISTS DoctorStatistics')
            cur.execute('DROP VIEW IF EXISTS AppointmentDetails')
            cur.execute('DROP TRIGGER IF EXISTS create_billing_after_appointment')
            
            tables = [
                'Billing', 'Medicines', 'Prescriptions', 'MedicalRecords',
                'Appointments', 'Patients', 'Doctors', 'Departments',
                'UserProfiles', 'Users'
            ]
            
            for table in tables:
                try:
                    cur.execute(f'DROP TABLE IF EXISTS {table}')
                except:
                    pass
            
            mysql.connection.commit()
            
            # Create Users table
            cur.execute('''
                CREATE TABLE Users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(50) UNIQUE NOT NULL,
                    email VARCHAR(100) UNIQUE NOT NULL,
                    password VARCHAR(255) NOT NULL,
                    role ENUM('admin', 'doctor', 'patient') NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    is_active BOOLEAN DEFAULT TRUE
                )
            ''')
            
            # Create UserProfiles table
            cur.execute('''
                CREATE TABLE UserProfiles (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT UNIQUE,
                    full_name VARCHAR(100) NOT NULL,
                    date_of_birth DATE,
                    gender ENUM('Male', 'Female', 'Other'),
                    phone VARCHAR(20),
                    address TEXT,
                    profile_picture VARCHAR(255),
                    FOREIGN KEY (user_id) REFERENCES Users(id) ON DELETE CASCADE
                )
            ''')
            
            # Create Doctors table WITH DEFAULT VALUES
            cur.execute('''
                CREATE TABLE Doctors (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT UNIQUE,
                    specialization VARCHAR(100) NOT NULL DEFAULT 'General Physician',
                    qualifications TEXT,
                    experience_years INT DEFAULT 0,
                    consultation_fee DECIMAL(10,2) DEFAULT 1000.00,
                    available_days TEXT,
                    available_time TIME,
                    is_available BOOLEAN DEFAULT TRUE,
                    FOREIGN KEY (user_id) REFERENCES Users(id) ON DELETE CASCADE
                )
            ''')
            
            # Create Patients table
            cur.execute('''
                CREATE TABLE Patients (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT UNIQUE,
                    blood_group VARCHAR(5),
                    height DECIMAL(5,2),
                    weight DECIMAL(5,2),
                    emergency_contact VARCHAR(20),
                    insurance_provider VARCHAR(100),
                    insurance_number VARCHAR(50),
                    FOREIGN KEY (user_id) REFERENCES Users(id) ON DELETE CASCADE
                )
            ''')
            
            # Create Departments table
            cur.execute('''
                CREATE TABLE Departments (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100) UNIQUE NOT NULL,
                    description TEXT,
                    head_doctor_id INT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (head_doctor_id) REFERENCES Doctors(id) ON DELETE SET NULL
                )
            ''')
            
            # Create Appointments table
            cur.execute('''
                CREATE TABLE Appointments (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    patient_id INT NOT NULL,
                    doctor_id INT NOT NULL,
                    department_id INT,
                    appointment_date DATE NOT NULL,
                    appointment_time TIME NOT NULL,
                    reason TEXT,
                    status ENUM('Scheduled', 'Confirmed', 'Completed', 'Cancelled', 'No-show') DEFAULT 'Scheduled',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    notes TEXT,
                    FOREIGN KEY (patient_id) REFERENCES Patients(id) ON DELETE CASCADE,
                    FOREIGN KEY (doctor_id) REFERENCES Doctors(id) ON DELETE CASCADE,
                    FOREIGN KEY (department_id) REFERENCES Departments(id) ON DELETE SET NULL
                )
            ''')
            
            # Create Prescriptions table
            cur.execute('''
                CREATE TABLE Prescriptions (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    appointment_id INT UNIQUE,
                    doctor_id INT NOT NULL,
                    patient_id INT NOT NULL,
                    diagnosis TEXT,
                    prescription_details TEXT,
                    prescribed_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    follow_up_date DATE,
                    FOREIGN KEY (appointment_id) REFERENCES Appointments(id) ON DELETE CASCADE,
                    FOREIGN KEY (doctor_id) REFERENCES Doctors(id) ON DELETE CASCADE,
                    FOREIGN KEY (patient_id) REFERENCES Patients(id) ON DELETE CASCADE
                )
            ''')
            
            # Create Medicines table
            cur.execute('''
                CREATE TABLE Medicines (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    prescription_id INT NOT NULL,
                    medicine_name VARCHAR(100) NOT NULL,
                    dosage VARCHAR(50),
                    frequency VARCHAR(50),
                    duration VARCHAR(50),
                    instructions TEXT,
                    FOREIGN KEY (prescription_id) REFERENCES Prescriptions(id) ON DELETE CASCADE
                )
            ''')
            
            # Create Billing table
            cur.execute('''
                CREATE TABLE Billing (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    patient_id INT NOT NULL,
                    appointment_id INT UNIQUE,
                    consultation_fee DECIMAL(10,2),
                    medicine_charges DECIMAL(10,2) DEFAULT 0,
                    lab_charges DECIMAL(10,2) DEFAULT 0,
                    other_charges DECIMAL(10,2) DEFAULT 0,
                    total_amount DECIMAL(10,2) GENERATED ALWAYS AS (consultation_fee + medicine_charges + lab_charges + other_charges) STORED,
                    payment_status ENUM('Paid', 'Pending', 'Partial') DEFAULT 'Pending',
                    payment_date DATE,
                    payment_method VARCHAR(50),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (patient_id) REFERENCES Patients(id) ON DELETE CASCADE,
                    FOREIGN KEY (appointment_id) REFERENCES Appointments(id) ON DELETE CASCADE
                )
            ''')
            
            # Create MedicalRecords table
            cur.execute('''
                CREATE TABLE MedicalRecords (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    patient_id INT NOT NULL,
                    record_type VARCHAR(50),
                    record_date DATE,
                    description TEXT,
                    file_path VARCHAR(255),
                    uploaded_by INT,
                    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (patient_id) REFERENCES Patients(id) ON DELETE CASCADE,
                    FOREIGN KEY (uploaded_by) REFERENCES Users(id) ON DELETE SET NULL
                )
            ''')
            
            mysql.connection.commit()
            
            # Create triggers
            cur.execute('''
                CREATE TRIGGER create_billing_after_appointment
                AFTER UPDATE ON Appointments
                FOR EACH ROW
                BEGIN
                    IF NEW.status = 'Completed' AND OLD.status != 'Completed' THEN
                        INSERT INTO Billing (patient_id, appointment_id, consultation_fee)
                        SELECT NEW.patient_id, NEW.id, COALESCE(d.consultation_fee, 1000.00)
                        FROM Doctors d
                        WHERE d.id = NEW.doctor_id;
                    END IF;
                END
            ''')
            
            mysql.connection.commit()
            
            # Create admin user
            hashed_password = hash_password('admin123')
            cur.execute(
                "INSERT INTO Users (username, email, password, role) VALUES (%s, %s, %s, %s)",
                ('admin', 'admin@hospital.com', hashed_password, 'admin')
            )
            
            mysql.connection.commit()
            
            cur.execute("SELECT id FROM Users WHERE username = 'admin'")
            admin_id = cur.fetchone()['id']
            
            cur.execute(
                "INSERT INTO UserProfiles (user_id, full_name) VALUES (%s, %s)",
                (admin_id, 'System Administrator')
            )
            
            # Insert sample doctors
            doctors_data = [
                ('dr_smith', 'smith@hospital.com', 'doctor123', 'Dr. John Smith', '03011234567', 'Cardiologist', 2000.00, 10),
                ('dr_johnson', 'johnson@hospital.com', 'doctor123', 'Dr. Sarah Johnson', '03021234567', 'Neurologist', 2500.00, 15),
                ('dr_williams', 'williams@hospital.com', 'doctor123', 'Dr. Michael Williams', '03031234567', 'Orthopedic', 1500.00, 8)
            ]
            
            for username, email, password, full_name, phone, specialization, fee, exp in doctors_data:
                hashed_pw = hash_password(password)
                cur.execute(
                    "INSERT INTO Users (username, email, password, role) VALUES (%s, %s, %s, %s)",
                    (username, email, hashed_pw, 'doctor')
                )
                mysql.connection.commit()
                
                cur.execute("SELECT id FROM Users WHERE username = %s", (username,))
                user_id = cur.fetchone()['id']
                
                cur.execute(
                    "INSERT INTO UserProfiles (user_id, full_name, phone) VALUES (%s, %s, %s)",
                    (user_id, full_name, phone)
                )
                
                cur.execute(
                    "INSERT INTO Doctors (user_id, specialization, consultation_fee, experience_years) VALUES (%s, %s, %s, %s)",
                    (user_id, specialization, fee, exp)
                )
                mysql.connection.commit()
            
            # Insert sample patients
            patients_data = [
                ('patient1', 'patient1@email.com', 'patient123', 'Ali Ahmed', '03041234567', 'A+'),
                ('patient2', 'patient2@email.com', 'patient123', 'Fatima Khan', '03051234567', 'B+'),
                ('patient3', 'patient3@email.com', 'patient123', 'Usman Malik', '03061234567', 'O+')
            ]
            
            for username, email, password, full_name, phone, blood_group in patients_data:
                hashed_pw = hash_password(password)
                cur.execute(
                    "INSERT INTO Users (username, email, password, role) VALUES (%s, %s, %s, %s)",
                    (username, email, hashed_pw, 'patient')
                )
                mysql.connection.commit()
                
                cur.execute("SELECT id FROM Users WHERE username = %s", (username,))
                user_id = cur.fetchone()['id']
                
                cur.execute(
                    "INSERT INTO UserProfiles (user_id, full_name, phone) VALUES (%s, %s, %s)",
                    (user_id, full_name, phone)
                )
                
                cur.execute(
                    "INSERT INTO Patients (user_id, blood_group) VALUES (%s, %s)",
                    (user_id, blood_group)
                )
                mysql.connection.commit()
            
            # Insert departments
            cur.execute("SELECT id FROM Doctors WHERE user_id = (SELECT id FROM Users WHERE username = 'dr_smith')")
            cardio_doc = cur.fetchone()['id']
            
            cur.execute("SELECT id FROM Doctors WHERE user_id = (SELECT id FROM Users WHERE username = 'dr_johnson')")
            neuro_doc = cur.fetchone()['id']
            
            cur.execute("SELECT id FROM Doctors WHERE user_id = (SELECT id FROM Users WHERE username = 'dr_williams')")
            ortho_doc = cur.fetchone()['id']
            
            departments_data = [
                ('Cardiology', 'Heart and cardiovascular diseases', cardio_doc),
                ('Neurology', 'Brain and nervous system disorders', neuro_doc),
                ('Orthopedics', 'Bones and joints treatment', ortho_doc)
            ]
            
            for name, desc, head_id in departments_data:
                cur.execute(
                    "INSERT INTO Departments (name, description, head_doctor_id) VALUES (%s, %s, %s)",
                    (name, desc, head_id)
                )
            mysql.connection.commit()
            
            # Get patient and doctor IDs for appointments
            cur.execute("SELECT id FROM Patients WHERE user_id = (SELECT id FROM Users WHERE username = 'patient1')")
            patient1_id = cur.fetchone()['id']
            
            cur.execute("SELECT id FROM Patients WHERE user_id = (SELECT id FROM Users WHERE username = 'patient2')")
            patient2_id = cur.fetchone()['id']
            
            cur.execute("SELECT id FROM Patients WHERE user_id = (SELECT id FROM Users WHERE username = 'patient3')")
            patient3_id = cur.fetchone()['id']
            
            cur.execute("SELECT id FROM Doctors WHERE user_id = (SELECT id FROM Users WHERE username = 'dr_smith')")
            doctor1_id = cur.fetchone()['id']
            
            cur.execute("SELECT id FROM Doctors WHERE user_id = (SELECT id FROM Users WHERE username = 'dr_johnson')")
            doctor2_id = cur.fetchone()['id']
            
            cur.execute("SELECT id FROM Doctors WHERE user_id = (SELECT id FROM Users WHERE username = 'dr_williams')")
            doctor3_id = cur.fetchone()['id']
            
            cur.execute("SELECT id FROM Departments WHERE name = 'Cardiology'")
            dept1_id = cur.fetchone()['id']
            
            cur.execute("SELECT id FROM Departments WHERE name = 'Neurology'")
            dept2_id = cur.fetchone()['id']
            
            cur.execute("SELECT id FROM Departments WHERE name = 'Orthopedics'")
            dept3_id = cur.fetchone()['id']
            
            # Insert sample appointments
            appointments_data = [
                (patient1_id, doctor1_id, dept1_id, datetime.now().date(), '10:00:00', 'Regular checkup', 'Completed'),
                (patient2_id, doctor2_id, dept2_id, (datetime.now() + timedelta(days=1)).date(), '11:00:00', 'Headache consultation', 'Scheduled'),
                (patient3_id, doctor3_id, dept3_id, (datetime.now() + timedelta(days=2)).date(), '14:00:00', 'Knee pain', 'Confirmed')
            ]
            
            for patient_id, doctor_id, dept_id, date, time, reason, status in appointments_data:
                cur.execute('''
                    INSERT INTO Appointments (patient_id, doctor_id, department_id, appointment_date, appointment_time, reason, status)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                ''', (patient_id, doctor_id, dept_id, date, time, reason, status))
            mysql.connection.commit()
            
            # Create views after data is inserted
            cur.execute('''
                CREATE OR REPLACE VIEW AppointmentDetails AS
                SELECT 
                    a.*,
                    up_patient.full_name as patient_name,
                    up_patient.phone as patient_phone,
                    up_doctor.full_name as doctor_name,
                    d.name as department_name
                FROM Appointments a
                JOIN Patients p ON a.patient_id = p.id
                JOIN Users u_patient ON p.user_id = u_patient.id
                JOIN UserProfiles up_patient ON u_patient.id = up_patient.user_id
                JOIN Doctors doc ON a.doctor_id = doc.id
                JOIN Users u_doctor ON doc.user_id = u_doctor.id
                JOIN UserProfiles up_doctor ON u_doctor.id = up_doctor.user_id
                LEFT JOIN Departments d ON a.department_id = d.id
            ''')
            
            cur.execute('''
                CREATE OR REPLACE VIEW DoctorStatistics AS
                SELECT 
                    doc.id,
                    up.full_name,
                    doc.specialization,
                    COUNT(DISTINCT a.id) as total_appointments,
                    COUNT(DISTINCT CASE WHEN a.status = 'Completed' THEN a.id END) as completed_appointments,
                    COUNT(DISTINCT p.id) as total_patients,
                    AVG(b.total_amount) as avg_billing_amount
                FROM Doctors doc
                JOIN Users u ON doc.user_id = u.id
                JOIN UserProfiles up ON u.id = up.user_id
                LEFT JOIN Appointments a ON doc.id = a.doctor_id
                LEFT JOIN Patients p ON a.patient_id = p.id
                LEFT JOIN Billing b ON a.id = b.appointment_id
                GROUP BY doc.id, up.full_name, doc.specialization
            ''')
            
            mysql.connection.commit()
            cur.close()
            print("Database initialized successfully!")
            
    except Exception as e:
        print(f"Error initializing database: {str(e)}")
        import traceback
        traceback.print_exc()

# Make timedelta available in templates
@app.context_processor
def utility_processor():
    return dict(timedelta=timedelta)

# Helper function to get patient_id safely
def get_patient_id():
    cur = mysql.connection.cursor()
    cur.execute('SELECT id FROM Patients WHERE user_id = %s', (session['user_id'],))
    patient = cur.fetchone()
    cur.close()
    
    if patient:
        return patient['id']
    else:
        # If patient record doesn't exist, create one
        cur = mysql.connection.cursor()
        cur.execute(
            'INSERT INTO Patients (user_id) VALUES (%s)',
            (session['user_id'],)
        )
        mysql.connection.commit()
        
        cur.execute('SELECT id FROM Patients WHERE user_id = %s', (session['user_id'],))
        patient = cur.fetchone()
        cur.close()
        
        if patient:
            return patient['id']
        else:
            return None

# Helper function to get doctor_id safely
def get_doctor_id():
    cur = mysql.connection.cursor()
    cur.execute('SELECT id FROM Doctors WHERE user_id = %s', (session['user_id'],))
    doctor = cur.fetchone()
    cur.close()
    
    if doctor:
        return doctor['id']
    else:
        return None

# Routes
@app.route('/')
def index():
    if 'loggedin' in session:
        return redirect(url_for(f"{session['role']}_dashboard"))
    return render_template('auth/login.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        cur = mysql.connection.cursor()
        cur.execute('SELECT * FROM Users WHERE username = %s', (username,))
        user = cur.fetchone()
        
        if user and user['password'] == hash_password(password):
            if user['is_active']:
                session['loggedin'] = True
                session['user_id'] = user['id']
                session['username'] = user['username']
                session['role'] = user['role']
                
                # Get user profile
                cur.execute('SELECT full_name FROM UserProfiles WHERE user_id = %s', (user['id'],))
                profile = cur.fetchone()
                if profile:
                    session['full_name'] = profile['full_name']
                
                flash('Login successful!', 'success')
                return redirect(url_for(f"{user['role']}_dashboard"))
            else:
                flash('Account is deactivated. Please contact administrator.', 'danger')
        else:
            flash('Invalid username or password!', 'danger')
        
        cur.close()
    
    return render_template('auth/login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        role = request.form['role']
        full_name = request.form['full_name']
        phone = request.form['phone']
        
        # Validation
        if password != confirm_password:
            flash('Passwords do not match!', 'danger')
            return redirect(url_for('register'))
        
        if len(password) < 6:
            flash('Password must be at least 6 characters long!', 'danger')
            return redirect(url_for('register'))
        
        if not re.match(r'^[a-zA-Z0-9]+$', username):
            flash('Username must contain only letters and numbers!', 'danger')
            return redirect(url_for('register'))
        
        if not re.match(r'^[^@]+@[^@]+\.[^@]+$', email):
            flash('Invalid email address!', 'danger')
            return redirect(url_for('register'))
        
        cur = mysql.connection.cursor()
        
        try:
            # Check if username exists
            cur.execute('SELECT id FROM Users WHERE username = %s', (username,))
            if cur.fetchone():
                flash('Username already exists!', 'danger')
                cur.close()
                return redirect(url_for('register'))
            
            # Check if email exists
            cur.execute('SELECT id FROM Users WHERE email = %s', (email,))
            if cur.fetchone():
                flash('Email already exists!', 'danger')
                cur.close()
                return redirect(url_for('register'))
            
            # Create user
            hashed_password = hash_password(password)
            cur.execute(
                'INSERT INTO Users (username, email, password, role) VALUES (%s, %s, %s, %s)',
                (username, email, hashed_password, role)
            )
            mysql.connection.commit()
            
            # Get user id
            cur.execute('SELECT id FROM Users WHERE username = %s', (username,))
            user = cur.fetchone()
            user_id = user['id']
            
            # Create user profile
            cur.execute(
                'INSERT INTO UserProfiles (user_id, full_name, phone) VALUES (%s, %s, %s)',
                (user_id, full_name, phone)
            )
            
            # Create role-specific record
            if role == 'patient':
                cur.execute(
                    'INSERT INTO Patients (user_id) VALUES (%s)',
                    (user_id,)
                )
            elif role == 'doctor':
                cur.execute(
                    'INSERT INTO Doctors (user_id, specialization, consultation_fee) VALUES (%s, %s, %s)',
                    (user_id, 'General Physician', 1000.00)
                )
            
            mysql.connection.commit()
            
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
            
        except Exception as e:
            mysql.connection.rollback()
            flash(f'Registration failed: {str(e)}', 'danger')
            
        finally:
            cur.close()
    
    return render_template('auth/register.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

# Admin Routes
@app.route('/admin/dashboard')
@login_required
@role_required('admin')
def admin_dashboard():
    cur = mysql.connection.cursor()
    
    try:
        # Get statistics
        cur.execute('SELECT COUNT(*) as total FROM Users')
        total_users = cur.fetchone()['total']
        
        cur.execute('SELECT COUNT(*) as total FROM Users WHERE role = "doctor"')
        total_doctors = cur.fetchone()['total']
        
        cur.execute('SELECT COUNT(*) as total FROM Users WHERE role = "patient"')
        total_patients = cur.fetchone()['total']
        
        cur.execute('SELECT COUNT(*) as total FROM Appointments WHERE DATE(appointment_date) = CURDATE()')
        today_appointments = cur.fetchone()['total']
        
        cur.execute('''
            SELECT COUNT(*) as total 
            FROM Appointments 
            WHERE status = 'Scheduled' 
            AND appointment_date BETWEEN CURDATE() AND DATE_ADD(CURDATE(), INTERVAL 7 DAY)
        ''')
        upcoming_appointments = cur.fetchone()['total']
        
        cur.execute('SELECT SUM(total_amount) as total FROM Billing WHERE payment_status = "Paid" AND MONTH(payment_date) = MONTH(CURDATE())')
        monthly_revenue = cur.fetchone()['total'] or 0
        
        # Recent appointments
        cur.execute('SELECT * FROM AppointmentDetails ORDER BY appointment_date DESC, appointment_time DESC LIMIT 5')
        recent_appointments = cur.fetchall()
        
    except Exception as e:
        flash(f'Error loading dashboard: {str(e)}', 'danger')
        total_users = total_doctors = total_patients = today_appointments = upcoming_appointments = monthly_revenue = 0
        recent_appointments = []
    
    finally:
        cur.close()
    
    return render_template('admin/dashboard.html',
                         total_users=total_users,
                         total_doctors=total_doctors,
                         total_patients=total_patients,
                         today_appointments=today_appointments,
                         upcoming_appointments=upcoming_appointments,
                         monthly_revenue=monthly_revenue,
                         recent_appointments=recent_appointments)

@app.route('/admin/manage-users')
@login_required
@role_required('admin')
def manage_users():
    cur = mysql.connection.cursor()
    cur.execute('''
        SELECT u.*, up.full_name, up.phone 
        FROM Users u 
        LEFT JOIN UserProfiles up ON u.id = up.user_id
        ORDER BY u.created_at DESC
    ''')
    users = cur.fetchall()
    cur.close()
    return render_template('admin/manage_users.html', users=users)

@app.route('/admin/manage-doctors')
@login_required
@role_required('admin')
def manage_doctors():
    cur = mysql.connection.cursor()
    cur.execute('''
        SELECT d.*, up.full_name, up.phone, u.email, u.is_active,
               COALESCE(ds.total_appointments, 0) as total_appointments,
               COALESCE(ds.completed_appointments, 0) as completed_appointments
        FROM Doctors d
        JOIN Users u ON d.user_id = u.id
        JOIN UserProfiles up ON u.id = up.user_id
        LEFT JOIN DoctorStatistics ds ON d.id = ds.id
    ''')
    doctors = cur.fetchall()
    cur.close()
    return render_template('admin/manage_doctors.html', doctors=doctors)

@app.route('/admin/manage-patients')
@login_required
@role_required('admin')
def manage_patients():
    cur = mysql.connection.cursor()
    cur.execute('''
        SELECT p.*, up.full_name, up.phone, u.email, u.created_at, u.is_active,
               COUNT(DISTINCT a.id) as total_appointments,
               COUNT(DISTINCT pr.id) as total_prescriptions
        FROM Patients p
        JOIN Users u ON p.user_id = u.id
        JOIN UserProfiles up ON u.id = up.user_id
        LEFT JOIN Appointments a ON p.id = a.patient_id
        LEFT JOIN Prescriptions pr ON p.id = pr.patient_id
        GROUP BY p.id, up.full_name, up.phone, u.email, u.created_at, u.is_active
        ORDER BY u.created_at DESC
    ''')
    patients = cur.fetchall()
    cur.close()
    return render_template('admin/manage_patients.html', patients=patients)

@app.route('/admin/manage-appointments')
@login_required
@role_required('admin')
def manage_appointments():
    status = request.args.get('status', 'all')
    
    cur = mysql.connection.cursor()
    
    if status == 'all':
        cur.execute('SELECT * FROM AppointmentDetails ORDER BY appointment_date DESC, appointment_time DESC')
    else:
        cur.execute('SELECT * FROM AppointmentDetails WHERE status = %s ORDER BY appointment_date DESC, appointment_time DESC', (status,))
    
    appointments = cur.fetchall()
    cur.close()
    
    return render_template('admin/manage_appointments.html', appointments=appointments, status=status)

@app.route('/admin/reports')
@login_required
@role_required('admin')
def reports():
    cur = mysql.connection.cursor()
    
    try:
        # Monthly revenue
        cur.execute('''
            SELECT 
                DATE_FORMAT(payment_date, '%Y-%m') as month,
                COALESCE(SUM(total_amount), 0) as revenue
            FROM Billing 
            WHERE payment_status = 'Paid'
            GROUP BY DATE_FORMAT(payment_date, '%Y-%m')
            ORDER BY month DESC
            LIMIT 6
        ''')
        monthly_revenue = cur.fetchall()
        
        # Department-wise appointments
        cur.execute('''
            SELECT 
                d.name as department,
                COUNT(a.id) as total_appointments
            FROM Departments d
            LEFT JOIN Appointments a ON d.id = a.department_id
            GROUP BY d.id
        ''')
        department_stats = cur.fetchall()
        
        # Doctor performance
        cur.execute('SELECT * FROM DoctorStatistics ORDER BY total_appointments DESC LIMIT 10')
        top_doctors = cur.fetchall()
        
    except Exception as e:
        flash(f'Error loading reports: {str(e)}', 'danger')
        monthly_revenue = []
        department_stats = []
        top_doctors = []
    
    finally:
        cur.close()
    
    return render_template('admin/reports.html',
                         monthly_revenue=monthly_revenue,
                         department_stats=department_stats,
                         top_doctors=top_doctors)

# Doctor Routes
@app.route('/doctor/dashboard')
@login_required
@role_required('doctor')
def doctor_dashboard():
    doctor_id = get_doctor_id()
    
    if not doctor_id:
        flash('Doctor profile not found! Please contact administrator.', 'danger')
        return redirect(url_for('logout'))
    
    cur = mysql.connection.cursor()
    
    try:
        # Today's appointments
        cur.execute('''
            SELECT COUNT(*) as total 
            FROM Appointments 
            WHERE doctor_id = %s 
            AND DATE(appointment_date) = CURDATE()
            AND status IN ('Scheduled', 'Confirmed')
        ''', (doctor_id,))
        result = cur.fetchone()
        today_appointments = result['total'] if result else 0
        
        # Total patients
        cur.execute('''
            SELECT COUNT(DISTINCT patient_id) as total 
            FROM Appointments 
            WHERE doctor_id = %s
        ''', (doctor_id,))
        result = cur.fetchone()
        total_patients = result['total'] if result else 0
        
        # Upcoming appointments
        cur.execute('''
            SELECT * FROM AppointmentDetails 
            WHERE doctor_id = %s 
            AND appointment_date >= CURDATE()
            AND status IN ('Scheduled', 'Confirmed')
            ORDER BY appointment_date, appointment_time
            LIMIT 5
        ''', (doctor_id,))
        upcoming_appointments = cur.fetchall()
        
        # Recent prescriptions
        cur.execute('''
            SELECT p.*, up.full_name as patient_name
            FROM Prescriptions p
            JOIN Patients pt ON p.patient_id = pt.id
            JOIN UserProfiles up ON pt.user_id = up.user_id
            WHERE p.doctor_id = %s
            ORDER BY prescribed_date DESC
            LIMIT 5
        ''', (doctor_id,))
        recent_prescriptions = cur.fetchall()
        
    except Exception as e:
        flash(f'Error loading dashboard: {str(e)}', 'danger')
        today_appointments = total_patients = 0
        upcoming_appointments = []
        recent_prescriptions = []
    
    finally:
        cur.close()
    
    return render_template('doctor/dashboard.html',
                         today_appointments=today_appointments,
                         total_patients=total_patients,
                         upcoming_appointments=upcoming_appointments,
                         recent_prescriptions=recent_prescriptions)

@app.route('/doctor/appointments')
@login_required
@role_required('doctor')
def doctor_appointments():
    status = request.args.get('status', 'today')
    doctor_id = get_doctor_id()
    
    if not doctor_id:
        flash('Doctor profile not found! Please contact administrator.', 'danger')
        return redirect(url_for('logout'))
    
    cur = mysql.connection.cursor()
    
    try:
        if status == 'today':
            cur.execute('''
                SELECT * FROM AppointmentDetails 
                WHERE doctor_id = %s 
                AND DATE(appointment_date) = CURDATE()
                ORDER BY appointment_time
            ''', (doctor_id,))
        elif status == 'upcoming':
            cur.execute('''
                SELECT * FROM AppointmentDetails 
                WHERE doctor_id = %s 
                AND appointment_date > CURDATE()
                AND status IN ('Scheduled', 'Confirmed')
                ORDER BY appointment_date, appointment_time
            ''', (doctor_id,))
        else:
            cur.execute('''
                SELECT * FROM AppointmentDetails 
                WHERE doctor_id = %s 
                AND status = %s
                ORDER BY appointment_date DESC, appointment_time DESC
            ''', (doctor_id, status))
        
        appointments = cur.fetchall()
        
    except Exception as e:
        flash(f'Error loading appointments: {str(e)}', 'danger')
        appointments = []
    
    finally:
        cur.close()
    
    return render_template('doctor/appointments.html', appointments=appointments, status=status)

@app.route('/doctor/patients')
@login_required
@role_required('doctor')
def doctor_patients():
    doctor_id = get_doctor_id()
    
    if not doctor_id:
        flash('Doctor profile not found! Please contact administrator.', 'danger')
        return redirect(url_for('logout'))
    
    cur = mysql.connection.cursor()
    
    try:
        # Get patients
        cur.execute('''
            SELECT DISTINCT
                pt.id,
                up.full_name,
                up.phone,
                u.email,
                COUNT(DISTINCT a.id) as appointment_count,
                MAX(a.appointment_date) as last_visit
            FROM Appointments a
            JOIN Patients pt ON a.patient_id = pt.id
            JOIN Users u ON pt.user_id = u.id
            JOIN UserProfiles up ON u.id = up.user_id
            WHERE a.doctor_id = %s
            GROUP BY pt.id, up.full_name, up.phone, u.email
            ORDER BY last_visit DESC
        ''', (doctor_id,))
        
        patients = cur.fetchall()
        
    except Exception as e:
        flash(f'Error loading patients: {str(e)}', 'danger')
        patients = []
    
    finally:
        cur.close()
    
    return render_template('doctor/patients.html', patients=patients)

# Patient Routes
@app.route('/patient/dashboard')
@login_required
@role_required('patient')
def patient_dashboard():
    patient_id = get_patient_id()
    
    if not patient_id:
        flash('Patient profile not found! Please contact administrator.', 'danger')
        return redirect(url_for('logout'))
    
    cur = mysql.connection.cursor()
    
    try:
        # Today's appointments
        cur.execute('''
            SELECT COUNT(*) as total 
            FROM Appointments 
            WHERE patient_id = %s 
            AND DATE(appointment_date) = CURDATE()
            AND status IN ('Scheduled', 'Confirmed')
        ''', (patient_id,))
        result = cur.fetchone()
        today_appointments = result['total'] if result else 0
        
        # Upcoming appointments
        cur.execute('''
            SELECT * FROM AppointmentDetails 
            WHERE patient_id = %s 
            AND appointment_date >= CURDATE()
            AND status IN ('Scheduled', 'Confirmed')
            ORDER BY appointment_date, appointment_time
            LIMIT 5
        ''', (patient_id,))
        upcoming_appointments = cur.fetchall()
        
        # Recent prescriptions
        cur.execute('''
            SELECT p.*, up.full_name as doctor_name
            FROM Prescriptions p
            JOIN Doctors d ON p.doctor_id = d.id
            JOIN Users u ON d.user_id = u.id
            JOIN UserProfiles up ON u.id = up.user_id
            WHERE p.patient_id = %s
            ORDER BY prescribed_date DESC
            LIMIT 5
        ''', (patient_id,))
        recent_prescriptions = cur.fetchall()
        
        # Pending bills
        cur.execute('''
            SELECT * FROM Billing 
            WHERE patient_id = %s 
            AND payment_status IN ('Pending', 'Partial')
            ORDER BY created_at DESC
            LIMIT 5
        ''', (patient_id,))
        pending_bills = cur.fetchall()
        
    except Exception as e:
        flash(f'Error loading dashboard: {str(e)}', 'danger')
        today_appointments = 0
        upcoming_appointments = []
        recent_prescriptions = []
        pending_bills = []
    
    finally:
        cur.close()
    
    return render_template('patient/dashboard.html',
                         today_appointments=today_appointments,
                         upcoming_appointments=upcoming_appointments,
                         recent_prescriptions=recent_prescriptions,
                         pending_bills=pending_bills)

@app.route('/patient/appointments')
@login_required
@role_required('patient')
def patient_appointments():
    status = request.args.get('status', 'upcoming')
    patient_id = get_patient_id()
    
    if not patient_id:
        flash('Patient profile not found! Please contact administrator.', 'danger')
        return redirect(url_for('logout'))
    
    cur = mysql.connection.cursor()
    
    try:
        if status == 'upcoming':
            cur.execute('''
                SELECT * FROM AppointmentDetails 
                WHERE patient_id = %s 
                AND appointment_date >= CURDATE()
                AND status IN ('Scheduled', 'Confirmed')
                ORDER BY appointment_date, appointment_time
            ''', (patient_id,))
        else:
            cur.execute('''
                SELECT * FROM AppointmentDetails 
                WHERE patient_id = %s 
                AND status = %s
                ORDER BY appointment_date DESC, appointment_time DESC
            ''', (patient_id, status))
        
        appointments = cur.fetchall()
        
    except Exception as e:
        flash(f'Error loading appointments: {str(e)}', 'danger')
        appointments = []
    
    finally:
        cur.close()
    
    return render_template('patient/appointments.html', appointments=appointments, status=status)

@app.route('/patient/prescriptions')
@login_required
@role_required('patient')
def patient_prescriptions():
    patient_id = get_patient_id()
    
    if not patient_id:
        flash('Patient profile not found! Please contact administrator.', 'danger')
        return redirect(url_for('logout'))
    
    cur = mysql.connection.cursor()
    
    try:
        cur.execute('''
            SELECT 
                p.*,
                up.full_name as doctor_name,
                d.specialization,
                GROUP_CONCAT(m.medicine_name SEPARATOR ', ') as medicines
            FROM Prescriptions p
            JOIN Doctors d ON p.doctor_id = d.id
            JOIN Users u ON d.user_id = u.id
            JOIN UserProfiles up ON u.id = up.user_id
            LEFT JOIN Medicines m ON p.id = m.prescription_id
            WHERE p.patient_id = %s
            GROUP BY p.id
            ORDER BY p.prescribed_date DESC
        ''', (patient_id,))
        
        prescriptions = cur.fetchall()
        
    except Exception as e:
        flash(f'Error loading prescriptions: {str(e)}', 'danger')
        prescriptions = []
    
    finally:
        cur.close()
    
    return render_template('patient/prescriptions.html', prescriptions=prescriptions)

# API Endpoints
@app.route('/api/update-appointment-status', methods=['POST'])
@login_required
def update_appointment_status():
    try:
        data = request.json
        appointment_id = data['appointment_id']
        status = data['status']
        
        cur = mysql.connection.cursor()
        cur.execute(
            'UPDATE Appointments SET status = %s WHERE id = %s',
            (status, appointment_id)
        )
        mysql.connection.commit()
        cur.close()
        
        return jsonify({'success': True, 'message': 'Status updated successfully!'})
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error: {str(e)}'})

@app.route('/api/add-prescription', methods=['POST'])
@login_required
@role_required('doctor')
def add_prescription():
    try:
        data = request.json
        appointment_id = data['appointment_id']
        diagnosis = data['diagnosis']
        prescription_details = data['prescription_details']
        
        cur = mysql.connection.cursor()
        
        # Get appointment details
        cur.execute('SELECT patient_id, doctor_id FROM Appointments WHERE id = %s', (appointment_id,))
        appointment = cur.fetchone()
        
        if appointment:
            # Create prescription
            cur.execute('''
                INSERT INTO Prescriptions (appointment_id, doctor_id, patient_id, diagnosis, prescription_details)
                VALUES (%s, %s, %s, %s, %s)
            ''', (appointment_id, appointment['doctor_id'], appointment['patient_id'], diagnosis, prescription_details))
            
            # Update appointment status to completed
            cur.execute('UPDATE Appointments SET status = "Completed" WHERE id = %s', (appointment_id,))
            
            mysql.connection.commit()
            
            cur.close()
            return jsonify({'success': True, 'message': 'Prescription added successfully!'})
        
        cur.close()
        return jsonify({'success': False, 'message': 'Appointment not found!'})
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error: {str(e)}'})

@app.route('/api/book-appointment', methods=['POST'])
@login_required
@role_required('patient')
def book_appointment():
    try:
        data = request.json
        doctor_id = data['doctor_id']
        appointment_date = data['appointment_date']
        appointment_time = data['appointment_time']
        reason = data['reason']
        
        patient_id = get_patient_id()
        if not patient_id:
            return jsonify({'success': False, 'message': 'Patient profile not found!'})
        
        cur = mysql.connection.cursor()
        
        # Check doctor availability
        cur.execute('''
            SELECT * FROM Appointments 
            WHERE doctor_id = %s 
            AND appointment_date = %s 
            AND appointment_time = %s
            AND status IN ('Scheduled', 'Confirmed')
        ''', (doctor_id, appointment_date, appointment_time))
        
        if cur.fetchone():
            cur.close()
            return jsonify({'success': False, 'message': 'Time slot already booked!'})
        
        # Create appointment
        cur.execute('''
            INSERT INTO Appointments (patient_id, doctor_id, appointment_date, appointment_time, reason)
            VALUES (%s, %s, %s, %s, %s)
        ''', (patient_id, doctor_id, appointment_date, appointment_time, reason))
        
        mysql.connection.commit()
        cur.close()
        
        return jsonify({'success': True, 'message': 'Appointment booked successfully!'})
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error: {str(e)}'})

@app.route('/api/get-doctor-schedule')
@login_required
def get_doctor_schedule():
    try:
        doctor_id = request.args.get('doctor_id')
        date = request.args.get('date')
        
        cur = mysql.connection.cursor()
        cur.execute('''
            SELECT appointment_time 
            FROM Appointments 
            WHERE doctor_id = %s 
            AND appointment_date = %s
            AND status IN ('Scheduled', 'Confirmed')
        ''', (doctor_id, date))
        
        booked_slots = [slot['appointment_time'].strftime('%H:%M') for slot in cur.fetchall()]
        cur.close()
        
        return jsonify({'booked_slots': booked_slots})
    except Exception as e:
        return jsonify({'booked_slots': []})

# Payment Routes
@app.route('/patient/bills')
@login_required
@role_required('patient')
def patient_bills():
    patient_id = get_patient_id()
    
    if not patient_id:
        flash('Patient profile not found! Please contact administrator.', 'danger')
        return redirect(url_for('logout'))
    
    cur = mysql.connection.cursor()
    
    try:
        # Get all bills
        cur.execute('''
            SELECT b.*, a.appointment_date, up.full_name as doctor_name
            FROM Billing b
            JOIN Appointments a ON b.appointment_id = a.id
            JOIN Doctors d ON a.doctor_id = d.id
            JOIN Users u ON d.user_id = u.id
            JOIN UserProfiles up ON u.id = up.user_id
            WHERE b.patient_id = %s
            ORDER BY b.created_at DESC
        ''', (patient_id,))
        
        bills = cur.fetchall()
        
    except Exception as e:
        flash(f'Error loading bills: {str(e)}', 'danger')
        bills = []
    
    finally:
        cur.close()
    
    return render_template('patient/bills.html', bills=bills)

@app.route('/patient/pay-bill/<int:bill_id>', methods=['GET', 'POST'])
@login_required
@role_required('patient')
def pay_bill(bill_id):
    if request.method == 'POST':
        payment_method = request.form['payment_method']
        
        cur = mysql.connection.cursor()
        
        try:
            # Update bill payment status
            cur.execute('''
                UPDATE Billing 
                SET payment_status = 'Paid', 
                    payment_method = %s, 
                    payment_date = CURDATE()
                WHERE id = %s
            ''', (payment_method, bill_id))
            
            mysql.connection.commit()
            
            flash('Payment successful! Receipt has been generated.', 'success')
            return redirect(url_for('patient_bills'))
            
        except Exception as e:
            mysql.connection.rollback()
            flash(f'Payment failed: {str(e)}', 'danger')
            
        finally:
            cur.close()
    
    cur = mysql.connection.cursor()
    
    try:
        cur.execute('''
            SELECT b.*, a.appointment_date, up.full_name as doctor_name
            FROM Billing b
            JOIN Appointments a ON b.appointment_id = a.id
            JOIN Doctors d ON a.doctor_id = d.id
            JOIN Users u ON d.user_id = u.id
            JOIN UserProfiles up ON u.id = up.user_id
            WHERE b.id = %s
        ''', (bill_id,))
        
        bill = cur.fetchone()
        
    except Exception as e:
        flash(f'Error loading bill: {str(e)}', 'danger')
        bill = None
        
    finally:
        cur.close()
    
    if not bill:
        flash('Bill not found!', 'danger')
        return redirect(url_for('patient_bills'))
    
    return render_template('patient/pay_bill.html', bill=bill)

@app.route('/patient/receipt/<int:bill_id>')
@login_required
@role_required('patient')
def receipt(bill_id):
    cur = mysql.connection.cursor()
    
    try:
        # Get bill details with patient and doctor info
        cur.execute('''
            SELECT 
                b.*,
                a.appointment_date,
                p.user_id as patient_user_id,
                up_patient.full_name as patient_name,
                up_patient.phone as patient_phone,
                d.user_id as doctor_user_id,
                up_doctor.full_name as doctor_name,
                d.specialization
            FROM Billing b
            JOIN Appointments a ON b.appointment_id = a.id
            JOIN Patients p ON b.patient_id = p.id
            JOIN Users u_patient ON p.user_id = u_patient.id
            JOIN UserProfiles up_patient ON u_patient.id = up_patient.user_id
            JOIN Doctors d ON a.doctor_id = d.id
            JOIN Users u_doctor ON d.user_id = u_doctor.id
            JOIN UserProfiles up_doctor ON u_doctor.id = up_doctor.user_id
            WHERE b.id = %s
        ''', (bill_id,))
        
        bill = cur.fetchone()
        
    except Exception as e:
        flash(f'Error loading receipt: {str(e)}', 'danger')
        bill = None
        
    finally:
        cur.close()
    
    if not bill:
        flash('Receipt not found!', 'danger')
        return redirect(url_for('patient_bills'))
    
    return render_template('patient/receipt.html', bill=bill)

# Admin payment management
@app.route('/admin/manage-payments')
@login_required
@role_required('admin')
def manage_payments():
    status = request.args.get('status', 'pending')
    
    cur = mysql.connection.cursor()
    
    try:
        if status == 'all':
            cur.execute('''
                SELECT b.*, up.full_name as patient_name, 
                       doctor_up.full_name as doctor_name,
                       a.appointment_date
                FROM Billing b
                JOIN Patients p ON b.patient_id = p.id
                JOIN Users u ON p.user_id = u.id
                JOIN UserProfiles up ON u.id = up.user_id
                JOIN Appointments a ON b.appointment_id = a.id
                JOIN Doctors d ON a.doctor_id = d.id
                JOIN Users doctor_u ON d.user_id = doctor_u.id
                JOIN UserProfiles doctor_up ON doctor_u.id = doctor_up.user_id
                ORDER BY b.created_at DESC
            ''')
        else:
            cur.execute('''
                SELECT b.*, up.full_name as patient_name, 
                       doctor_up.full_name as doctor_name,
                       a.appointment_date
                FROM Billing b
                JOIN Patients p ON b.patient_id = p.id
                JOIN Users u ON p.user_id = u.id
                JOIN UserProfiles up ON u.id = up.user_id
                JOIN Appointments a ON b.appointment_id = a.id
                JOIN Doctors d ON a.doctor_id = d.id
                JOIN Users doctor_u ON d.user_id = doctor_u.id
                JOIN UserProfiles doctor_up ON doctor_u.id = doctor_up.user_id
                WHERE b.payment_status = %s
                ORDER BY b.created_at DESC
            ''', (status.capitalize(),))
        
        payments = cur.fetchall()
        
    except Exception as e:
        flash(f'Error loading payments: {str(e)}', 'danger')
        payments = []
        
    finally:
        cur.close()
    
    return render_template('admin/manage_payments.html', payments=payments, status=status)

@app.route('/admin/update-payment/<int:bill_id>', methods=['POST'])
@login_required
@role_required('admin')
def update_payment(bill_id):
    payment_status = request.form['payment_status']
    payment_method = request.form.get('payment_method', '')
    
    cur = mysql.connection.cursor()
    
    try:
        if payment_status == 'Paid':
            cur.execute('''
                UPDATE Billing 
                SET payment_status = %s, 
                    payment_method = %s, 
                    payment_date = CURDATE()
                WHERE id = %s
            ''', (payment_status, payment_method, bill_id))
        else:
            cur.execute('''
                UPDATE Billing 
                SET payment_status = %s,
                    payment_method = %s
                WHERE id = %s
            ''', (payment_status, payment_method, bill_id))
        
        mysql.connection.commit()
        flash('Payment status updated successfully!', 'success')
        
    except Exception as e:
        mysql.connection.rollback()
        flash(f'Error updating payment: {str(e)}', 'danger')
        
    finally:
        cur.close()
    
    return redirect(url_for('manage_payments'))

@app.route('/api/get-doctors')
@login_required
def get_doctors():
    try:
        cur = mysql.connection.cursor()
        cur.execute('''
            SELECT d.id, up.full_name, d.specialization, d.consultation_fee
            FROM Doctors d
            JOIN Users u ON d.user_id = u.id
            JOIN UserProfiles up ON u.id = up.user_id
            WHERE u.is_active = TRUE
            ORDER BY up.full_name
        ''')
        doctors = cur.fetchall()
        cur.close()
        return jsonify({'doctors': doctors})
    except Exception as e:
        return jsonify({'doctors': []})

@app.route('/api/toggle-user-status/<int:user_id>')
@login_required
@role_required('admin')
def toggle_user_status(user_id):
    cur = mysql.connection.cursor()
    
    try:
        cur.execute('SELECT is_active FROM Users WHERE id = %s', (user_id,))
        user = cur.fetchone()
        
        if user:
            new_status = not user['is_active']
            cur.execute('UPDATE Users SET is_active = %s WHERE id = %s', (new_status, user_id))
            mysql.connection.commit()
            flash('User status updated successfully!', 'success')
        else:
            flash('User not found!', 'danger')
    except Exception as e:
        mysql.connection.rollback()
        flash(f'Error updating user status: {str(e)}', 'danger')
    finally:
        cur.close()
    
    return redirect(url_for('manage_users'))

# Error handlers
@app.errorhandler(404)
def page_not_found(e):
    return render_template('common/404.html'), 404

@app.errorhandler(500)
def internal_server_error(e):
    return render_template('common/500.html'), 500

# Profile Management Routes
@app.route('/profile')
@login_required
def profile():
    cur = mysql.connection.cursor()
    
    try:
        # Get user basic info
        cur.execute('SELECT * FROM Users WHERE id = %s', (session['user_id'],))
        user = cur.fetchone()
        
        # Get user profile
        cur.execute('SELECT * FROM UserProfiles WHERE user_id = %s', (session['user_id'],))
        profile = cur.fetchone()
        
        medical_info = None
        
        # Get role-specific information
        if session['role'] == 'patient':
            cur.execute('SELECT * FROM Patients WHERE user_id = %s', (session['user_id'],))
            medical_info = cur.fetchone()
        elif session['role'] == 'doctor':
            cur.execute('SELECT * FROM Doctors WHERE user_id = %s', (session['user_id'],))
            medical_info = cur.fetchone()
        
        cur.close()
        
        return render_template('common/profile.html', 
                             user=user, 
                             profile=profile, 
                             medical_info=medical_info)
        
    except Exception as e:
        flash(f'Error loading profile: {str(e)}', 'danger')
        cur.close()
        return redirect(url_for(f"{session['role']}_dashboard"))

@app.route('/update-profile', methods=['POST'])
@login_required
def update_profile():
    try:
        # Get form data
        full_name = request.form.get('full_name')
        phone = request.form.get('phone')
        date_of_birth = request.form.get('date_of_birth')
        gender = request.form.get('gender')
        address = request.form.get('address')
        
        cur = mysql.connection.cursor()
        
        # Update UserProfiles table
        cur.execute('''
            UPDATE UserProfiles 
            SET full_name = %s, 
                phone = %s, 
                date_of_birth = %s, 
                gender = %s, 
                address = %s 
            WHERE user_id = %s
        ''', (full_name, phone, date_of_birth if date_of_birth else None, 
              gender if gender else None, address if address else None, 
              session['user_id']))
        
        # Handle file upload for profile picture
        if 'profile_picture' in request.files:
            file = request.files['profile_picture']
            if file and file.filename:
                # Simple file handling - in production use secure_filename
                filename = f"user_{session['user_id']}_{datetime.now().strftime('%Y%m%d%H%M%S')}.jpg"
                file_path = os.path.join('static', 'uploads', 'profile_pictures', filename)
                
                # Create directory if it doesn't exist
                os.makedirs(os.path.dirname(file_path), exist_ok=True)
                
                # Save file
                file.save(file_path)
                
                # Update database with relative path
                relative_path = f"uploads/profile_pictures/{filename}"
                cur.execute('''
                    UPDATE UserProfiles 
                    SET profile_picture = %s 
                    WHERE user_id = %s
                ''', (relative_path, session['user_id']))
        
        # Update role-specific information
        if session['role'] == 'patient':
            blood_group = request.form.get('blood_group')
            height = request.form.get('height')
            weight = request.form.get('weight')
            emergency_contact = request.form.get('emergency_contact')
            insurance_provider = request.form.get('insurance_provider')
            insurance_number = request.form.get('insurance_number')
            
            cur.execute('''
                UPDATE Patients 
                SET blood_group = %s,
                    height = %s,
                    weight = %s,
                    emergency_contact = %s,
                    insurance_provider = %s,
                    insurance_number = %s
                WHERE user_id = %s
            ''', (blood_group if blood_group else None,
                  float(height) if height else None,
                  float(weight) if weight else None,
                  emergency_contact if emergency_contact else None,
                  insurance_provider if insurance_provider else None,
                  insurance_number if insurance_number else None,
                  session['user_id']))
            
        elif session['role'] == 'doctor':
            specialization = request.form.get('specialization')
            experience_years = request.form.get('experience_years')
            consultation_fee = request.form.get('consultation_fee')
            is_available = request.form.get('is_available')
            qualifications = request.form.get('qualifications')
            available_days = request.form.get('available_days')
            available_time = request.form.get('available_time')
            
            cur.execute('''
                UPDATE Doctors 
                SET specialization = %s,
                    experience_years = %s,
                    consultation_fee = %s,
                    is_available = %s,
                    qualifications = %s,
                    available_days = %s,
                    available_time = %s
                WHERE user_id = %s
            ''', (specialization,
                  int(experience_years) if experience_years else 0,
                  float(consultation_fee) if consultation_fee else 1000.00,
                  bool(int(is_available)) if is_available else True,
                  qualifications if qualifications else None,
                  available_days if available_days else None,
                  available_time if available_time else None,
                  session['user_id']))
        
        mysql.connection.commit()
        cur.close()
        
        # Update session full_name
        session['full_name'] = full_name
        
        flash('Profile updated successfully!', 'success')
        return redirect(url_for('profile'))
        
    except Exception as e:
        flash(f'Error updating profile: {str(e)}', 'danger')
        return redirect(url_for('profile'))

# Also add these routes to the navigation
# Update the context processor to include navigation links
@app.context_processor
def inject_navigation():
    def get_nav_links():
        if 'role' not in session:
            return []
        
        nav_links = []
        
        if session['role'] == 'admin':
            nav_links = [
                {'url': url_for('admin_dashboard'), 'text': 'Dashboard', 'icon': 'fas fa-home'},
                {'url': url_for('manage_users'), 'text': 'Manage Users', 'icon': 'fas fa-users'},
                {'url': url_for('manage_doctors'), 'text': 'Manage Doctors', 'icon': 'fas fa-user-md'},
                {'url': url_for('manage_patients'), 'text': 'Manage Patients', 'icon': 'fas fa-user-injured'},
                {'url': url_for('manage_appointments'), 'text': 'Appointments', 'icon': 'fas fa-calendar-check'},
                {'url': url_for('manage_payments'), 'text': 'Payments', 'icon': 'fas fa-credit-card'},
                {'url': url_for('reports'), 'text': 'Reports', 'icon': 'fas fa-chart-bar'},
            ]
        elif session['role'] == 'doctor':
            nav_links = [
                {'url': url_for('doctor_dashboard'), 'text': 'Dashboard', 'icon': 'fas fa-home'},
                {'url': url_for('doctor_appointments'), 'text': 'Appointments', 'icon': 'fas fa-calendar-check'},
                {'url': url_for('doctor_patients'), 'text': 'My Patients', 'icon': 'fas fa-user-injured'},
            ]
        elif session['role'] == 'patient':
            nav_links = [
                {'url': url_for('patient_dashboard'), 'text': 'Dashboard', 'icon': 'fas fa-home'},
                {'url': url_for('patient_appointments'), 'text': 'Appointments', 'icon': 'fas fa-calendar-check'},
                {'url': url_for('patient_prescriptions'), 'text': 'Prescriptions', 'icon': 'fas fa-prescription'},
                {'url': url_for('patient_bills'), 'text': 'Bills', 'icon': 'fas fa-credit-card'},
            ]
        
        # Add profile link for all roles
        nav_links.append({'url': url_for('profile'), 'text': 'My Profile', 'icon': 'fas fa-user-circle'})
        
        return nav_links
    
    return dict(get_nav_links=get_nav_links)


# Health check endpoint
@app.route('/health')
def health_check():
    try:
        cur = mysql.connection.cursor()
        cur.execute('SELECT 1')
        cur.close()
        return jsonify({'status': 'healthy', 'database': 'connected'})
    except Exception as e:
        return jsonify({'status': 'unhealthy', 'database': 'disconnected', 'error': str(e)}), 500

if __name__ == '__main__':
    try:
        init_db()
        print("Starting Hospital Management System...")
        print("Access the application at: http://localhost:5000")
        print("Admin credentials: username: admin, password: admin123")
        print("Doctor credentials: username: dr_smith, password: doctor123")
        print("Patient credentials: username: patient1, password: patient123")
        app.run(debug=True, port=5000)
    except Exception as e:
        print(f"Failed to start application: {str(e)}")