-- Users table
CREATE TABLE Users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    password VARCHAR(255) NOT NULL,
    role ENUM('admin', 'doctor', 'patient') NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN DEFAULT TRUE
);

-- UserProfiles table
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
);

-- Doctors table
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
);

-- Patients table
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
);

-- Departments table
CREATE TABLE Departments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) UNIQUE NOT NULL,
    description TEXT,
    head_doctor_id INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (head_doctor_id) REFERENCES Doctors(id) ON DELETE SET NULL
);

-- Appointments table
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
);

-- Prescriptions table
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
);

-- Medicines table
CREATE TABLE Medicines (
    id INT AUTO_INCREMENT PRIMARY KEY,
    prescription_id INT NOT NULL,
    medicine_name VARCHAR(100) NOT NULL,
    dosage VARCHAR(50),
    frequency VARCHAR(50),
    duration VARCHAR(50),
    instructions TEXT,
    FOREIGN KEY (prescription_id) REFERENCES Prescriptions(id) ON DELETE CASCADE
);

-- Billing table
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
);

-- MedicalRecords table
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
);



-- Create billing after appointment completion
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
END;


-- Appointment Details View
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
LEFT JOIN Departments d ON a.department_id = d.id;

-- Doctor Statistics View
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
GROUP BY doc.id, up.full_name, doc.specialization;



-- Admin user
INSERT INTO Users (username, email, password, role) VALUES ('admin', 'admin@hospital.com', 'admin_hashed_password', 'admin');

-- Sample doctors
INSERT INTO Users (username, email, password, role) VALUES ('dr_smith', 'smith@hospital.com', 'doctor_hashed_password', 'doctor');
INSERT INTO UserProfiles (user_id, full_name, phone) VALUES (LAST_INSERT_ID(), 'Dr. John Smith', '03011234567');
INSERT INTO Doctors (user_id, specialization, consultation_fee, experience_years) VALUES (LAST_INSERT_ID(), 'Cardiologist', 2000.00, 10);

INSERT INTO Users (username, email, password, role) VALUES ('dr_johnson', 'johnson@hospital.com', 'doctor_hashed_password', 'doctor');
INSERT INTO UserProfiles (user_id, full_name, phone) VALUES (LAST_INSERT_ID(), 'Dr. Sarah Johnson', '03021234567');
INSERT INTO Doctors (user_id, specialization, consultation_fee, experience_years) VALUES (LAST_INSERT_ID(), 'Neurologist', 2500.00, 15);

INSERT INTO Users (username, email, password, role) VALUES ('dr_williams', 'williams@hospital.com', 'doctor_hashed_password', 'doctor');
INSERT INTO UserProfiles (user_id, full_name, phone) VALUES (LAST_INSERT_ID(), 'Dr. Michael Williams', '03031234567');
INSERT INTO Doctors (user_id, specialization, consultation_fee, experience_years) VALUES (LAST_INSERT_ID(), 'Orthopedic', 1500.00, 8);

-- Sample patients
INSERT INTO Users (username, email, password, role) VALUES ('patient1', 'patient1@email.com', 'patient_hashed_password', 'patient');
INSERT INTO UserProfiles (user_id, full_name, phone) VALUES (LAST_INSERT_ID(), 'Ali Ahmed', '03041234567');
INSERT INTO Patients (user_id, blood_group) VALUES (LAST_INSERT_ID(), 'A+');

INSERT INTO Users (username, email, password, role) VALUES ('patient2', 'patient2@email.com', 'patient_hashed_password', 'patient');
INSERT INTO UserProfiles (user_id, full_name, phone) VALUES (LAST_INSERT_ID(), 'Fatima Khan', '03051234567');
INSERT INTO Patients (user_id, blood_group) VALUES (LAST_INSERT_ID(), 'B+');

INSERT INTO Users (username, email, password, role) VALUES ('patient3', 'patient3@email.com', 'patient_hashed_password', 'patient');
INSERT INTO UserProfiles (user_id, full_name, phone) VALUES (LAST_INSERT_ID(), 'Usman Malik', '03061234567');
INSERT INTO Patients (user_id, blood_group) VALUES (LAST_INSERT_ID(), 'O+');

-- Sample departments
INSERT INTO Departments (name, description, head_doctor_id) VALUES ('Cardiology', 'Heart and cardiovascular diseases', 1);
INSERT INTO Departments (name, description, head_doctor_id) VALUES ('Neurology', 'Brain and nervous system disorders', 2);
INSERT INTO Departments (name, description, head_doctor_id) VALUES ('Orthopedics', 'Bones and joints treatment', 3);

-- Sample appointments
INSERT INTO Appointments (patient_id, doctor_id, department_id, appointment_date, appointment_time, reason, status) VALUES (1, 1, 1, '2024-01-10', '10:00:00', 'Regular checkup', 'Completed');
INSERT INTO Appointments (patient_id, doctor_id, department_id, appointment_date, appointment_time, reason, status) VALUES (2, 2, 2, '2024-01-11', '11:00:00', 'Headache consultation', 'Scheduled');
INSERT INTO Appointments (patient_id, doctor_id, department_id, appointment_date, appointment_time, reason, status) VALUES (3, 3, 3, '2024-01-12', '14:00:00', 'Knee pain', 'Confirmed');



-- Login query
SELECT * FROM Users WHERE username = 'username';

-- User profile query
SELECT * FROM UserProfiles WHERE user_id = user_id;

-- Admin dashboard statistics
SELECT COUNT(*) as total FROM Users;
SELECT COUNT(*) as total FROM Users WHERE role = "doctor";
SELECT COUNT(*) as total FROM Users WHERE role = "patient";
SELECT COUNT(*) as total FROM Appointments WHERE DATE(appointment_date) = CURDATE();
SELECT COUNT(*) as total FROM Appointments WHERE status = 'Scheduled' AND appointment_date BETWEEN CURDATE() AND DATE_ADD(CURDATE(), INTERVAL 7 DAY);
SELECT SUM(total_amount) as total FROM Billing WHERE payment_status = "Paid" AND MONTH(payment_date) = MONTH(CURDATE());

-- Manage users
SELECT u.*, up.full_name, up.phone FROM Users u LEFT JOIN UserProfiles up ON u.id = up.user_id ORDER BY u.created_at DESC;

-- Manage doctors
SELECT d.*, up.full_name, up.phone, u.email, u.is_active FROM Doctors d JOIN Users u ON d.user_id = u.id JOIN UserProfiles up ON u.id = up.user_id;

-- Manage patients
SELECT p.*, up.full_name, up.phone, u.email, u.created_at, u.is_active FROM Patients p JOIN Users u ON p.user_id = u.id JOIN UserProfiles up ON u.id = up.user_id;

-- Appointments by status
SELECT * FROM AppointmentDetails WHERE status = 'status_value' ORDER BY appointment_date DESC, appointment_time DESC;

-- Doctor's appointments
SELECT * FROM AppointmentDetails WHERE doctor_id = doctor_id AND DATE(appointment_date) = CURDATE();
SELECT * FROM AppointmentDetails WHERE doctor_id = doctor_id AND appointment_date >= CURDATE() AND status IN ('Scheduled', 'Confirmed');

-- Patient's appointments
SELECT * FROM AppointmentDetails WHERE patient_id = patient_id AND appointment_date >= CURDATE() AND status IN ('Scheduled', 'Confirmed');

-- Patient prescriptions
SELECT p.*, up.full_name as doctor_name, d.specialization FROM Prescriptions p JOIN Doctors d ON p.doctor_id = d.id JOIN Users u ON d.user_id = u.id JOIN UserProfiles up ON u.id = up.user_id WHERE p.patient_id = patient_id;

-- Patient bills
SELECT b.*, a.appointment_date, up.full_name as doctor_name FROM Billing b JOIN Appointments a ON b.appointment_id = a.id JOIN Doctors d ON a.doctor_id = d.id JOIN Users u ON d.user_id = u.id JOIN UserProfiles up ON u.id = up.user_id WHERE b.patient_id = patient_id;

-- Available doctors
SELECT d.id, up.full_name, d.specialization, d.consultation_fee FROM Doctors d JOIN Users u ON d.user_id = u.id JOIN UserProfiles up ON u.id = up.user_id WHERE u.is_active = TRUE;

-- Check doctor availability
SELECT * FROM Appointments WHERE doctor_id = doctor_id AND appointment_date = 'date' AND appointment_time = 'time' AND status IN ('Scheduled', 'Confirmed');

-- Monthly revenue report
SELECT DATE_FORMAT(payment_date, '%Y-%m') as month, COALESCE(SUM(total_amount), 0) as revenue FROM Billing WHERE payment_status = 'Paid' GROUP BY DATE_FORMAT(payment_date, '%Y-%m') ORDER BY month DESC LIMIT 6;

-- Department statistics
SELECT d.name as department, COUNT(a.id) as total_appointments FROM Departments d LEFT JOIN Appointments a ON d.id = a.department_id GROUP BY d.id;

-- Profile queries
SELECT * FROM Users WHERE id = user_id;
SELECT * FROM UserProfiles WHERE user_id = user_id;
SELECT * FROM Patients WHERE user_id = user_id;
SELECT * FROM Doctors WHERE user_id = user_id;

-- Update profile
UPDATE UserProfiles SET full_name = 'name', phone = 'phone', date_of_birth = 'date', gender = 'gender', address = 'address' WHERE user_id = user_id;

-- Update patient medical info
UPDATE Patients SET blood_group = 'group', height = height_value, weight = weight_value, emergency_contact = 'contact', insurance_provider = 'provider', insurance_number = 'number' WHERE user_id = user_id;

-- Update doctor professional info
UPDATE Doctors SET specialization = 'specialization', experience_years = years, consultation_fee = fee, is_available = available, qualifications = 'qualifications', available_days = 'days', available_time = 'time' WHERE user_id = user_id;

-- Update appointment status
UPDATE Appointments SET status = 'new_status' WHERE id = appointment_id;

-- Add prescription
INSERT INTO Prescriptions (appointment_id, doctor_id, patient_id, diagnosis, prescription_details) VALUES (appointment_id, doctor_id, patient_id, 'diagnosis', 'prescription_details');

-- Book appointment
INSERT INTO Appointments (patient_id, doctor_id, appointment_date, appointment_time, reason) VALUES (patient_id, doctor_id, 'date', 'time', 'reason');

-- Update bill payment
UPDATE Billing SET payment_status = 'Paid', payment_method = 'method', payment_date = CURDATE() WHERE id = bill_id;

-- Toggle user status
UPDATE Users SET is_active = NOT is_active WHERE id = user_id;


DROP VIEW IF EXISTS DoctorStatistics;
DROP VIEW IF EXISTS AppointmentDetails;
DROP TRIGGER IF EXISTS create_billing_after_appointment;
DROP TABLE IF EXISTS Billing;
DROP TABLE IF EXISTS Medicines;
DROP TABLE IF EXISTS Prescriptions;
DROP TABLE IF EXISTS MedicalRecords;
DROP TABLE IF EXISTS Appointments;
DROP TABLE IF EXISTS Patients;
DROP TABLE IF EXISTS Doctors;
DROP TABLE IF EXISTS Departments;
DROP TABLE IF EXISTS UserProfiles;
DROP TABLE IF EXISTS Users;

