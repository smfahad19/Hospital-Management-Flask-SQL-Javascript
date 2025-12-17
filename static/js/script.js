 // Hospital Management System JavaScript

// Initialize tooltips
document.addEventListener('DOMContentLoaded', function() {
    // Initialize Bootstrap tooltips
    var tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    var tooltipList = tooltipTriggerList.map(function(tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });

    // Initialize popovers
    var popoverTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="popover"]'));
    var popoverList = popoverTriggerList.map(function(popoverTriggerEl) {
        return new bootstrap.Popover(popoverTriggerEl);
    });

    // Auto-dismiss alerts after 5 seconds
    setTimeout(function() {
        var alerts = document.querySelectorAll('.alert:not(.alert-permanent)');
        alerts.forEach(function(alert) {
            var bsAlert = new bootstrap.Alert(alert);
            bsAlert.close();
        });
    }, 5000);

    // Form validation
    var forms = document.querySelectorAll('.needs-validation');
    forms.forEach(function(form) {
        form.addEventListener('submit', function(event) {
            if (!form.checkValidity()) {
                event.preventDefault();
                event.stopPropagation();
            }
            form.classList.add('was-validated');
        });
    });

    // Password strength meter
    var passwordInput = document.getElementById('password');
    if (passwordInput) {
        passwordInput.addEventListener('input', function() {
            var password = this.value;
            var strength = 0;
            
            if (password.length >= 8) strength++;
            if (/[A-Z]/.test(password)) strength++;
            if (/[0-9]/.test(password)) strength++;
            if (/[^A-Za-z0-9]/.test(password)) strength++;
            
            var strengthMeter = document.getElementById('password-strength');
            if (strengthMeter) {
                strengthMeter.style.width = (strength * 25) + '%';
                strengthMeter.className = 'progress-bar';
                
                if (strength < 2) {
                    strengthMeter.classList.add('bg-danger');
                } else if (strength < 4) {
                    strengthMeter.classList.add('bg-warning');
                } else {
                    strengthMeter.classList.add('bg-success');
                }
            }
        });
    }

    // Confirm password match
    var password = document.getElementById('password');
    var confirmPassword = document.getElementById('confirm_password');
    
    if (password && confirmPassword) {
        function validatePassword() {
            if (password.value !== confirmPassword.value) {
                confirmPassword.setCustomValidity("Passwords don't match");
            } else {
                confirmPassword.setCustomValidity('');
            }
        }
        
        password.onchange = validatePassword;
        confirmPassword.onkeyup = validatePassword;
    }

    // Date picker initialization
    var datePickers = document.querySelectorAll('.date-picker');
    datePickers.forEach(function(picker) {
        picker.type = 'date';
        
        // Set min date to today
        var today = new Date().toISOString().split('T')[0];
        picker.min = today;
        
        // Set max date to 3 months from today
        var maxDate = new Date();
        maxDate.setMonth(maxDate.getMonth() + 3);
        picker.max = maxDate.toISOString().split('T')[0];
    });

    // Time picker initialization
    var timePickers = document.querySelectorAll('.time-picker');
    timePickers.forEach(function(picker) {
        picker.type = 'time';
        picker.step = '1800'; // 30-minute intervals
    });

    // Auto-format phone numbers
    var phoneInputs = document.querySelectorAll('input[type="tel"]');
    phoneInputs.forEach(function(input) {
        input.addEventListener('input', function(e) {
            var x = e.target.value.replace(/\D/g, '').match(/(\d{0,4})(\d{0,7})/);
            e.target.value = !x[2] ? x[1] : x[1] + '-' + x[2];
        });
    });

    // Table row click for details
    var tableRows = document.querySelectorAll('tr[data-href]');
    tableRows.forEach(function(row) {
        row.style.cursor = 'pointer';
        row.addEventListener('click', function() {
            window.location.href = this.dataset.href;
        });
    });

    // Load more functionality
    var loadMoreBtn = document.getElementById('loadMore');
    if (loadMoreBtn) {
        loadMoreBtn.addEventListener('click', function() {
            var hiddenRows = document.querySelectorAll('.table-row-hidden');
            for (var i = 0; i < 5 && i < hiddenRows.length; i++) {
                hiddenRows[i].classList.remove('table-row-hidden');
            }
            
            if (document.querySelectorAll('.table-row-hidden').length === 0) {
                loadMoreBtn.style.display = 'none';
            }
        });
    }

    // Print functionality
    var printButtons = document.querySelectorAll('.print-btn');
    printButtons.forEach(function(btn) {
        btn.addEventListener('click', function() {
            window.print();
        });
    });

    // Export functionality
    var exportButtons = document.querySelectorAll('.export-btn');
    exportButtons.forEach(function(btn) {
        btn.addEventListener('click', function() {
            var tableId = this.dataset.table;
            var table = document.getElementById(tableId);
            
            if (table) {
                var csv = [];
                var rows = table.querySelectorAll('tr');
                
                for (var i = 0; i < rows.length; i++) {
                    var row = [], cols = rows[i].querySelectorAll('td, th');
                    
                    for (var j = 0; j < cols.length; j++) {
                        row.push(cols[j].innerText);
                    }
                    
                    csv.push(row.join(","));
                }
                
                var csvFile = new Blob([csv.join("\n")], {type: "text/csv"});
                var downloadLink = document.createElement("a");
                downloadLink.download = "export_" + new Date().toISOString().split('T')[0] + ".csv";
                downloadLink.href = window.URL.createObjectURL(csvFile);
                downloadLink.style.display = "none";
                document.body.appendChild(downloadLink);
                downloadLink.click();
            }
        });
    });
});

// AJAX functions
function updateAppointmentStatus(appointmentId, status) {
    if (confirm('Are you sure you want to update the appointment status?')) {
        fetch('/api/update-appointment-status', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                appointment_id: appointmentId,
                status: status
            })
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                alert(data.message);
                location.reload();
            } else {
                alert('Error: ' + data.message);
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('An error occurred while updating the status.');
        });
    }
}

function getDoctorSchedule(doctorId, date) {
    return fetch(`/api/get-doctor-schedule?doctor_id=${doctorId}&date=${date}`)
        .then(response => response.json())
        .then(data => {
            return data.booked_slots;
        })
        .catch(error => {
            console.error('Error:', error);
            return [];
        });
}

// Real-time notification simulation
function simulateNotifications() {
    // This is a simulation - in a real app, you would use WebSockets
    setInterval(() => {
        if (Math.random() > 0.7) { // 30% chance
            showNotification('New appointment booked', 'info');
        }
    }, 30000); // Check every 30 seconds
}

function showNotification(message, type) {
    // Create notification element
    var notification = document.createElement('div');
    notification.className = `alert alert-${type} alert-dismissible fade show notification`;
    notification.innerHTML = `
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    
    // Add styles
    notification.style.position = 'fixed';
    notification.style.top = '20px';
    notification.style.right = '20px';
    notification.style.zIndex = '9999';
    notification.style.minWidth = '300px';
    notification.style.boxShadow = '0 4px 12px rgba(0,0,0,0.15)';
    
    // Add to page
    document.body.appendChild(notification);
    
    // Auto remove after 5 seconds
    setTimeout(() => {
        if (notification.parentNode) {
            notification.parentNode.removeChild(notification);
        }
    }, 5000);
}

// Chart initialization
function initializeCharts() {
    // Revenue chart
    var revenueCtx = document.getElementById('revenueChart');
    if (revenueCtx) {
        var revenueChart = new Chart(revenueCtx, {
            type: 'line',
            data: {
                labels: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun'],
                datasets: [{
                    label: 'Revenue',
                    data: [12000, 19000, 15000, 25000, 22000, 30000],
                    borderColor: '#667eea',
                    backgroundColor: 'rgba(102, 126, 234, 0.1)',
                    tension: 0.4,
                    fill: true
                }]
            },
            options: {
                responsive: true,
                plugins: {
                    legend: {
                        position: 'top',
                    }
                }
            }
        });
    }
    
    // Department chart
    var deptCtx = document.getElementById('departmentChart');
    if (deptCtx) {
        var departmentChart = new Chart(deptCtx, {
            type: 'doughnut',
            data: {
                labels: ['Cardiology', 'Neurology', 'Orthopedics', 'Pediatrics', 'Dermatology'],
                datasets: [{
                    data: [30, 25, 20, 15, 10],
                    backgroundColor: [
                        '#667eea',
                        '#764ba2',
                        '#10b981',
                        '#f59e0b',
                        '#ef4444'
                    ]
                }]
            },
            options: {
                responsive: true,
                plugins: {
                    legend: {
                        position: 'right',
                    }
                }
            }
        });
    }
}

// Start notification simulation when page loads
document.addEventListener('DOMContentLoaded', function() {
    simulateNotifications();
    initializeCharts();
});