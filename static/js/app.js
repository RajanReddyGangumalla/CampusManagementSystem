// Main application JavaScript
class AttendanceApp {
    constructor() {
        this.currentPage = 'dashboard';
        this.cameraStream = null;
        this.enrollCameraStream = null;
        this.isRecognizing = false;
        this.studentsCache = [];
        this.capturedEnrollImage = null;
        this.init();
    }

    async resetSystem() {
        const confirmInput = document.getElementById('resetConfirmInput');
        const confirmValue = confirmInput ? confirmInput.value.trim() : '';

        if (confirmValue !== 'RESET') {
            this.showNotification('Type RESET to confirm', 'error');
            return;
        }

        const formData = new FormData();
        formData.append('confirm', 'RESET');

        try {
            const response = await fetch('/api/admin/reset', {
                method: 'POST',
                body: formData
            });
            const data = await response.json();

            if (!response.ok) {
                this.showNotification(data?.detail || 'Reset failed', 'error');
                return;
            }

            if (confirmInput) confirmInput.value = '';

            this.studentsCache = [];
            this.showNotification('System reset complete', 'success');

            await this.loadDashboardData();
            await this.loadTodayAttendance();
            await this.loadStudents(true);
        } catch (error) {
            console.error('Error resetting system:', error);
            this.showNotification('Reset failed', 'error');
        }
    }

    init() {
        this.initTheme();
        this.setupEventListeners();
        this.loadDashboardData();
        this.loadTodayAttendance();
        this.loadStudents();
        // Don't initialize charts on page load
        // Charts will be loaded when Reports page is accessed
    }

    initTheme() {
        const saved = localStorage.getItem('theme');
        const theme = saved === 'light' ? 'light' : 'dark';
        this.applyTheme(theme);
    }

    applyTheme(theme) {
        const body = document.body;
        body.classList.remove('theme-dark', 'theme-light');
        body.classList.add(theme === 'light' ? 'theme-light' : 'theme-dark');

        const themeLabel = document.getElementById('themeLabel');
        const moon = document.getElementById('themeIconMoon');
        const sun = document.getElementById('themeIconSun');
        const toggle = document.getElementById('themeToggle');

        if (themeLabel) themeLabel.textContent = theme === 'light' ? 'Light' : 'Dark';
        if (moon) moon.style.display = theme === 'light' ? 'none' : 'inline-block';
        if (sun) sun.style.display = theme === 'light' ? 'inline-block' : 'none';
        if (toggle) toggle.checked = theme === 'light';
    }

    setupEventListeners() {
        // Sidebar navigation
        document.querySelectorAll('.sidebar-link').forEach(link => {
            link.addEventListener('click', (e) => {
                e.preventDefault();
                const page = link.dataset.page;
                this.switchPage(page);
            });
        });

        // Camera controls
        document.getElementById('startCamera').addEventListener('click', () => this.startCamera());
        document.getElementById('stopCamera').addEventListener('click', () => this.stopCamera());
        document.getElementById('capturePhoto').addEventListener('click', () => this.capturePhoto());
        document.getElementById('startRecognition').addEventListener('click', () => this.toggleRecognition());

        // Filter buttons
        document.querySelectorAll('.filter-btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                this.filterAttendance(e.target.dataset.filter);
                // Update button styles
                document.querySelectorAll('.filter-btn').forEach(b => {
                    b.classList.remove('bg-indigo-500', 'text-white');
                    b.classList.add('bg-gray-200', 'text-gray-700');
                });
                e.target.classList.remove('bg-gray-200', 'text-gray-700');
                e.target.classList.add('bg-indigo-500', 'text-white');
            });
        });

        // File input for camera capture
        document.getElementById('fileInput').addEventListener('change', (e) => {
            this.handleFileUpload(e.target.files[0]);
        });

        // Student management
        const addStudentForm = document.getElementById('addStudentForm');
        if (addStudentForm) {
            addStudentForm.addEventListener('submit', (e) => {
                e.preventDefault();
                this.createStudentFromForm();
            });
        }

        const refreshStudentsBtn = document.getElementById('refreshStudentsBtn');
        if (refreshStudentsBtn) {
            refreshStudentsBtn.addEventListener('click', () => this.loadStudents(true));
        }

        const uploadFaceBtn = document.getElementById('uploadFaceBtn');
        if (uploadFaceBtn) {
            uploadFaceBtn.addEventListener('click', () => this.uploadFaceForSelectedStudent());
        }

        // Settings: reset system
        const resetBtn = document.getElementById('resetSystemBtn');
        if (resetBtn) {
            resetBtn.addEventListener('click', () => this.resetSystem());
        }

        // Enrollment camera controls
        const startEnrollCameraBtn = document.getElementById('startEnrollCamera');
        if (startEnrollCameraBtn) {
            startEnrollCameraBtn.addEventListener('click', () => this.startEnrollCamera());
        }

        const stopEnrollCameraBtn = document.getElementById('stopEnrollCamera');
        if (stopEnrollCameraBtn) {
            stopEnrollCameraBtn.addEventListener('click', () => this.stopEnrollCamera());
        }

        const captureEnrollPhotoBtn = document.getElementById('captureEnrollPhoto');
        if (captureEnrollPhotoBtn) {
            captureEnrollPhotoBtn.addEventListener('click', () => this.captureEnrollPhoto());
        }

        const themeToggle = document.getElementById('themeToggle');
        if (themeToggle) {
            themeToggle.addEventListener('change', (e) => {
                const isLight = e.target.checked;
                const next = isLight ? 'light' : 'dark';
                localStorage.setItem('theme', next);
                this.applyTheme(next);
            });
        }
    }

    switchPage(page) {
        // Hide all pages
        document.querySelectorAll('.page-content').forEach(p => {
            p.classList.add('hidden');
        });

        // Show selected page
        document.getElementById(`${page}-page`).classList.remove('hidden');

        // Update sidebar
        document.querySelectorAll('.sidebar-link').forEach(link => {
            link.classList.remove('sidebar-active');
        });
        document.querySelector(`[data-page="${page}"]`).classList.add('sidebar-active');

        this.currentPage = page;

        if (page === 'students') {
            this.loadStudents();
        } else if (page === 'reports') {
            // Initialize charts only when Reports page is accessed
            this.initCharts();
        }
    }

    async loadStudents(force = false) {
        try {
            if (!force && this.studentsCache.length > 0) {
                this.renderStudents(this.studentsCache);
                return;
            }

            const response = await fetch('/api/students');
            const students = await response.json();
            this.studentsCache = Array.isArray(students) ? students : [];
            this.renderStudents(this.studentsCache);
        } catch (error) {
            console.error('Error loading students:', error);
            this.showNotification('Failed to load students', 'error');
        }
    }

    renderStudents(students) {
        // Populate select
        const select = document.getElementById('faceStudentSelect');
        if (select) {
            select.innerHTML = '<option value="">Select student</option>';
            students.forEach(s => {
                const opt = document.createElement('option');
                opt.value = s.id;
                opt.textContent = `${s.name} (${s.roll_number})`;
                select.appendChild(opt);
            });
        }

        // Populate table
        const tbody = document.getElementById('studentsTable');
        if (!tbody) return;

        tbody.innerHTML = '';
        if (!students.length) {
            tbody.innerHTML = '<tr><td colspan="5" class="text-center py-4 text-gray-500">No students found</td></tr>';
            return;
        }

        students.forEach(s => {
            const tr = document.createElement('tr');
            tr.className = 'border-b hover:bg-gray-50';
            tr.innerHTML = `
                <td class="px-4 py-3">${s.id}</td>
                <td class="px-4 py-3 font-semibold">${s.name}</td>
                <td class="px-4 py-3">${s.roll_number}</td>
                <td class="px-4 py-3">${s.email}</td>
                <td class="px-4 py-3">
                    <button class="bg-green-100 hover:bg-green-200 text-green-700 px-3 py-1 rounded" data-upload-face="${s.id}">
                        <i class="fas fa-camera mr-1"></i>Upload
                    </button>
                </td>
            `;
            tbody.appendChild(tr);
        });

        // Wire per-row upload button to preselect dropdown
        tbody.querySelectorAll('[data-upload-face]').forEach(btn => {
            btn.addEventListener('click', () => {
                const id = btn.getAttribute('data-upload-face');
                const select = document.getElementById('faceStudentSelect');
                if (select) {
                    select.value = id;
                    select.scrollIntoView({ behavior: 'smooth', block: 'center' });
                }
                const input = document.getElementById('faceImageInput');
                if (input) input.click();
            });
        });
    }

    async createStudentFromForm() {
        const nameEl = document.getElementById('studentName');
        const rollEl = document.getElementById('studentRoll');
        const emailEl = document.getElementById('studentEmail');
        const phoneEl = document.getElementById('studentPhone');

        if (!nameEl || !rollEl || !emailEl || !phoneEl) return;

        const payload = {
            name: nameEl.value.trim(),
            roll_number: rollEl.value.trim(),
            email: emailEl.value.trim(),
            phone: phoneEl.value.trim()
        };

        try {
            const response = await fetch('/api/students', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            const data = await response.json();

            if (!response.ok) {
                this.showNotification(data?.detail || 'Failed to create student', 'error');
                return;
            }

            this.showNotification('Student created successfully', 'success');
            nameEl.value = '';
            rollEl.value = '';
            emailEl.value = '';
            phoneEl.value = '';

            await this.loadStudents(true);
            await this.loadDashboardData();
        } catch (error) {
            console.error('Error creating student:', error);
            this.showNotification('Failed to create student', 'error');
        }
    }

    async uploadFaceForSelectedStudent() {
        const select = document.getElementById('faceStudentSelect');
        const studentId = select.value;
        
        if (!studentId) {
            this.showNotification('Please select a student', 'error');
            return;
        }

        const imageBlob = this.capturedEnrollImage;
        if (!imageBlob) {
            this.showNotification('Please capture a photo first', 'error');
            return;
        }

        const formData = new FormData();
        formData.append('file', imageBlob, 'enroll.jpg');

        try {
            const response = await fetch(`/api/students/${studentId}/face`, {
                method: 'POST',
                body: formData
            });

            if (response.ok) {
                this.showNotification('Face image uploaded and trained successfully', 'success');
                this.loadStudents(); // Refresh student list
                // Clear captured image
                this.capturedEnrollImage = null;
                // Clear canvas display
                const canvas = document.getElementById('enrollCanvas');
                const ctx = canvas.getContext('2d');
                ctx.clearRect(0, 0, canvas.width, canvas.height);
                canvas.style.display = 'none';
                document.getElementById('enrollPlaceholder').style.display = 'flex';
            } else {
                const error = await response.json();
                this.showNotification(error.detail || 'Upload failed', 'error');
            }
        } catch (error) {
            console.error('Error uploading face:', error);
            this.showNotification('Error uploading face image', 'error');
        }
    }

    async startEnrollCamera() {
        try {
            const video = document.getElementById('enrollVideo');
            const startBtn = document.getElementById('startEnrollCamera');
            const stopBtn = document.getElementById('stopEnrollCamera');
            const captureBtn = document.getElementById('captureEnrollPhoto');
            const placeholder = document.getElementById('enrollPlaceholder');

            this.enrollCameraStream = await navigator.mediaDevices.getUserMedia({ 
                video: { 
                    width: { ideal: 640 },
                    height: { ideal: 480 }
                } 
            });
            
            video.srcObject = this.enrollCameraStream;
            video.style.display = 'block';
            placeholder.style.display = 'none';
            
            startBtn.disabled = true;
            stopBtn.disabled = false;
            captureBtn.disabled = false;
            
            await video.play();
        } catch (error) {
            console.error('Error accessing camera:', error);
            this.showNotification('Failed to access camera', 'error');
        }
    }

    stopEnrollCamera() {
        const video = document.getElementById('enrollVideo');
        const startBtn = document.getElementById('startEnrollCamera');
        const stopBtn = document.getElementById('stopEnrollCamera');
        const captureBtn = document.getElementById('captureEnrollPhoto');
        const placeholder = document.getElementById('enrollPlaceholder');

        if (this.enrollCameraStream) {
            this.enrollCameraStream.getTracks().forEach(track => track.stop());
            this.enrollCameraStream = null;
        }
        
        video.srcObject = null;
        video.style.display = 'none';
        placeholder.style.display = 'flex';
        
        startBtn.disabled = false;
        stopBtn.disabled = true;
        captureBtn.disabled = true;
    }

    captureEnrollPhoto() {
        const video = document.getElementById('enrollVideo');
        const canvas = document.getElementById('enrollCanvas');
        const placeholder = document.getElementById('enrollPlaceholder');
        
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
        
        const context = canvas.getContext('2d');
        context.drawImage(video, 0, 0);
        
        canvas.style.display = 'block';
        video.style.display = 'none';
        
        // Convert canvas to blob
        canvas.toBlob((blob) => {
            this.capturedEnrollImage = blob;
            this.showNotification('Photo captured! Click "Upload & Train" to save.', 'success');
        }, 'image/jpeg');
        
        // Stop camera after capture
        this.stopEnrollCamera();
    }

    async loadDashboardData() {
        try {
            const response = await fetch('/api/dashboard/stats');
            const stats = await response.json();
            
            document.getElementById('totalStudents').textContent = stats.total_students;
            document.getElementById('presentToday').textContent = stats.present_today;
            document.getElementById('absentToday').textContent = stats.absent_today;
            document.getElementById('accuracy').textContent = `${stats.accuracy}%`;
        } catch (error) {
            console.error('Error loading dashboard data:', error);
        }
    }

    async loadTodayAttendance() {
        try {
            const response = await fetch('/api/attendance/today');
            const attendance = await response.json();
            this.displayAttendance(attendance);
        } catch (error) {
            console.error('Error loading attendance:', error);
        }
    }

    displayAttendance(attendance, filter = 'all') {
        const tbody = document.getElementById('attendanceTable');
        tbody.innerHTML = '';

        const filteredAttendance = attendance.filter(record => {
            if (filter === 'all') return true;
            return record.status.toLowerCase() === filter;
        });

        filteredAttendance.forEach(record => {
            const row = document.createElement('tr');
            row.className = 'border-b hover:bg-gray-50';
            
            const statusClass = `status-${record.status.toLowerCase()}`;
            const statusIcon = this.getStatusIcon(record.status);
            
            row.innerHTML = `
                <td class="px-4 py-3">
                    <img src="/static/faces/${record.student_id}.jpg" 
                         class="w-10 h-10 rounded-full object-cover"
                         onerror="this.src='https://picsum.photos/seed/${record.student_id}/40/40.jpg'">
                </td>
                <td class="px-4 py-3 font-semibold">${record.name}</td>
                <td class="px-4 py-3">${record.time}</td>
                <td class="px-4 py-3">
                    <span class="${statusClass} font-semibold">
                        ${statusIcon} ${record.status}
                    </span>
                </td>
                <td class="px-4 py-3">${(record.confidence * 100).toFixed(1)}%</td>
            `;
            
            tbody.appendChild(row);
        });

        if (filteredAttendance.length === 0) {
            tbody.innerHTML = '<tr><td colspan="5" class="text-center py-4 text-gray-500">No records found</td></tr>';
        }
    }

    getStatusIcon(status) {
        const icons = {
            'Present': '<i class="fas fa-check-circle"></i>',
            'Absent': '<i class="fas fa-times-circle"></i>',
            'Late': '<i class="fas fa-clock"></i>'
        };
        return icons[status] || '';
    }

    filterAttendance(filter) {
        this.loadTodayAttendance().then(() => {
            const response = fetch('/api/attendance/today');
            response.then(res => res.json()).then(attendance => {
                this.displayAttendance(attendance, filter);
            });
        });
    }

    async startCamera() {
        try {
            const video = document.createElement('video');
            video.id = 'cameraVideo';
            video.autoplay = true;
            video.className = 'w-full h-full object-cover rounded-lg';
            
            const cameraFeed = document.getElementById('cameraFeed');
            cameraFeed.innerHTML = '';
            cameraFeed.appendChild(video);

            this.cameraStream = await navigator.mediaDevices.getUserMedia({ 
                video: { facingMode: 'user' } 
            });
            video.srcObject = this.cameraStream;

            document.getElementById('startCamera').disabled = true;
            document.getElementById('stopCamera').disabled = false;
            document.getElementById('capturePhoto').disabled = false;

        } catch (error) {
            console.error('Error accessing camera:', error);
            this.showNotification('Unable to access camera. Please check permissions.', 'error');
        }
    }

    stopCamera() {
        if (this.cameraStream) {
            this.cameraStream.getTracks().forEach(track => track.stop());
            this.cameraStream = null;
        }

        const cameraFeed = document.getElementById('cameraFeed');
        cameraFeed.innerHTML = `
            <div class="text-center text-white">
                <i class="fas fa-video text-4xl mb-2"></i>
                <p>Camera feed will appear here</p>
            </div>
        `;

        document.getElementById('startCamera').disabled = false;
        document.getElementById('stopCamera').disabled = true;
        document.getElementById('capturePhoto').disabled = true;
    }

    async capturePhoto() {
        if (!this.cameraStream) {
            this.showNotification('Please start the camera first', 'error');
            return;
        }

        const video = document.getElementById('cameraVideo');
        const canvas = document.createElement('canvas');
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
        
        const context = canvas.getContext('2d');
        context.drawImage(video, 0, 0);
        
        canvas.toBlob(async (blob) => {
            await this.uploadImageForRecognition(blob);
        }, 'image/jpeg');
    }

    async uploadImageForRecognition(imageBlob) {
        const formData = new FormData();
        formData.append('file', imageBlob, 'capture.jpg');

        try {
            const response = await fetch('/api/attendance/mark', {
                method: 'POST',
                body: formData
            });

            const result = await response.json();
            
            if (response.ok) {
                this.displayDetectionResults(result.marked_attendance);
                this.showNotification(`Successfully marked attendance for ${result.marked_attendance.length} student(s)`, 'success');
                this.loadTodayAttendance(); // Refresh attendance table
                this.loadDashboardData(); // Refresh dashboard stats
            } else {
                this.showNotification('Error marking attendance', 'error');
            }
        } catch (error) {
            console.error('Error uploading image:', error);
            this.showNotification('Error processing image', 'error');
        }
    }

    displayDetectionResults(results) {
        const resultsContainer = document.getElementById('detectionResults');
        resultsContainer.innerHTML = '';

        if (!results || results.length === 0) {
            resultsContainer.innerHTML = `
                <div class="p-3 bg-gray-100 border border-gray-300 rounded">
                    <p class="text-gray-600">No detection results yet. Capture a photo to mark attendance.</p>
                </div>
            `;
            return;
        }

        results.forEach(result => {
            const resultDiv = document.createElement('div');
            if (result.status === 'detected' || result.status === 'Present') {
                resultDiv.className = 'p-3 bg-green-100 border border-green-300 rounded';
                resultDiv.innerHTML = `
                    <p class="font-semibold text-green-800">${result.name} detected</p>
                    <p class="text-sm text-green-600">Confidence: ${(result.confidence * 100).toFixed(1)}%</p>
                    <p class="text-sm text-green-600">Status: Present Marked</p>
                    <p class="text-sm text-green-600">Time: ${result.time || new Date().toLocaleTimeString()}</p>
                `;
            } else if (result.status === 'unknown') {
                resultDiv.className = 'p-3 bg-yellow-100 border border-yellow-300 rounded';
                resultDiv.innerHTML = `
                    <p class="font-semibold text-yellow-800">Unknown face detected</p>
                    <p class="text-sm text-yellow-600">Confidence: ${(result.confidence * 100).toFixed(1)}%</p>
                    <p class="text-sm text-yellow-600">Status: Not enrolled</p>
                    <p class="text-sm text-yellow-600">Time: ${result.time || new Date().toLocaleTimeString()}</p>
                `;
            } else {
                resultDiv.className = 'p-3 bg-red-100 border border-red-300 rounded';
                resultDiv.innerHTML = `
                    <p class="font-semibold text-red-800">Detection failed</p>
                    <p class="text-sm text-red-600">Status: ${result.status}</p>
                    <p class="text-sm text-red-600">Time: ${result.time || new Date().toLocaleTimeString()}</p>
                `;
            }
            resultsContainer.appendChild(resultDiv);
        });
    }

    toggleRecognition() {
        this.isRecognizing = !this.isRecognizing;
        const btn = document.getElementById('startRecognition');
        
        if (this.isRecognizing) {
            btn.innerHTML = '<i class="fas fa-stop mr-2"></i>Stop Recognition';
            btn.classList.remove('bg-green-500', 'hover:bg-green-600');
            btn.classList.add('bg-red-500', 'hover:bg-red-600');
            this.startContinuousRecognition();
        } else {
            btn.innerHTML = '<i class="fas fa-play mr-2"></i>Start Recognition';
            btn.classList.remove('bg-red-500', 'hover:bg-red-600');
            btn.classList.add('bg-green-500', 'hover:bg-green-600');
            this.stopContinuousRecognition();
        }
    }

    startContinuousRecognition() {
        if (!this.isRecognizing) return;
        
        // Capture photo every 3 seconds
        this.recognitionInterval = setInterval(() => {
            if (this.cameraStream && this.isRecognizing) {
                this.capturePhoto();
            }
        }, 3000);
    }

    stopContinuousRecognition() {
        if (this.recognitionInterval) {
            clearInterval(this.recognitionInterval);
            this.recognitionInterval = null;
        }
    }

    showNotification(message, type = 'info') {
        // Create notification element
        const notification = document.createElement('div');
        notification.className = `fixed top-4 right-4 p-4 rounded-lg shadow-lg z-50 ${
            type === 'success' ? 'bg-green-500' : 
            type === 'error' ? 'bg-red-500' : 
            'bg-blue-500'
        } text-white`;
        notification.innerHTML = `
            <div class="flex items-center">
                <i class="fas ${
                    type === 'success' ? 'fa-check-circle' : 
                    type === 'error' ? 'fa-exclamation-circle' : 
                    'fa-info-circle'
                } mr-2"></i>
                <span>${message}</span>
            </div>
        `;
        
        document.body.appendChild(notification);
        
        // Remove after 3 seconds
        setTimeout(() => {
            notification.remove();
        }, 3000);
    }

    initCharts() {
        this.loadReportsData();
    }

    async loadReportsData() {
        try {
            const response = await fetch('/api/reports/data');
            const data = await response.json();
            this.renderCharts(data);
        } catch (error) {
            console.error('Error loading reports data:', error);
            // Show empty charts with zero data if no data available
            this.renderCharts({
                daily: { labels: [], present: [] },
                weekly: { labels: [], present: [], absent: [] },
                summary: { present: 0, absent: 0, late: 0 }
            });
        }
    }

    renderCharts(data) {
        // Daily Attendance Chart
        const dailyCtx = document.getElementById('dailyChart');
        if (dailyCtx) {
            new Chart(dailyCtx, {
                type: 'line',
                data: {
                    labels: data.daily.labels || ['Mon', 'Tue', 'Wed', 'Thu', 'Fri'],
                    datasets: [{
                        label: 'Present',
                        data: data.daily.present || [],
                        borderColor: 'rgb(34, 197, 94)',
                        backgroundColor: 'rgba(34, 197, 94, 0.1)',
                        tension: 0.4
                    }]
                },
                options: {
                    responsive: true,
                    plugins: {
                        legend: {
                            display: false
                        }
                    },
                    scales: {
                        y: {
                            beginAtZero: true,
                            max: 100
                        }
                    }
                }
            });
        }

        // Weekly Overview Chart
        const weeklyCtx = document.getElementById('weeklyChart');
        if (weeklyCtx) {
            new Chart(weeklyCtx, {
                type: 'bar',
                data: {
                    labels: data.weekly.labels || ['Week 1', 'Week 2', 'Week 3', 'Week 4'],
                    datasets: [{
                        label: 'Present',
                        data: data.weekly.present || [],
                        backgroundColor: 'rgba(34, 197, 94, 0.8)'
                    }, {
                        label: 'Absent',
                        data: data.weekly.absent || [],
                        backgroundColor: 'rgba(239, 68, 68, 0.8)'
                    }]
                },
                options: {
                    responsive: true,
                    scales: {
                        x: {
                            stacked: true
                        },
                        y: {
                            stacked: true
                        }
                    }
                }
            });
        }

        // Pie Chart
        const pieCtx = document.getElementById('pieChart');
        if (pieCtx) {
            new Chart(pieCtx, {
                type: 'doughnut',
                data: {
                    labels: ['Present', 'Absent', 'Late'],
                    datasets: [{
                        data: [
                            data.summary.present || 0,
                            data.summary.absent || 0,
                            data.summary.late || 0
                        ],
                        backgroundColor: [
                            'rgba(34, 197, 94, 0.8)',
                            'rgba(239, 68, 68, 0.8)',
                            'rgba(245, 158, 11, 0.8)'
                        ]
                    }]
                },
                options: {
                    responsive: true,
                    plugins: {
                        legend: {
                            position: 'bottom'
                        }
                    }
                }
            });
        }
    }

    handleFileUpload(file) {
        if (file) {
            this.uploadImageForRecognition(file);
        }
    }
}

// Initialize app when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.app = new AttendanceApp();
});

// Auto-refresh dashboard data every 30 seconds
setInterval(() => {
    if (window.app && window.app.currentPage === 'dashboard') {
        window.app.loadDashboardData();
        window.app.loadTodayAttendance();
    }
}, 30000);
