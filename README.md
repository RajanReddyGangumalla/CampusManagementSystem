# Smart Face Recognition Attendance System

A comprehensive attendance management system using FastAPI and AI-powered face recognition technology.

## Features

- **Face Recognition**: Automatic student identification using AI
- **Live Camera Feed**: Real-time attendance marking
- **Dashboard**: Comprehensive attendance statistics
- **Student Management**: Add and manage student profiles
- **Reporting**: Detailed attendance reports and analytics
- **Manual Attendance**: Faculty can manually mark attendance
- **Notifications**: Simulated notifications for students and parents
- **Multi-Module System**: 
  - Attendance System (Faculty)
  - Food Stall Pre-Ordering (Faculty & Vendors)
  - Campus Resource Management (Admin & Faculty)
  - Make-Up Classes & Remedial (Faculty, Students & Admin)

## Technology Stack

- **Backend**: FastAPI, SQLAlchemy, SQLite
- **Frontend**: HTML, CSS, JavaScript, Tailwind CSS
- **AI/ML**: OpenCV, Face Recognition Library
- **Charts**: Chart.js for analytics

## Installation

### Local Development

1. Clone the repository
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Run the application:
   ```bash
   python main.py
   ```

4. Access the application at `http://localhost:8000`

## Render Deployment

### Prerequisites
- Render account (free tier available)
- GitHub repository with this code

### Deployment Steps

1. **Push to GitHub**:
   ```bash
   git init
   git add .
   git commit -m "Initial commit"
   git remote add origin <your-github-repo-url>
   git push -u origin main
   ```

2. **Create Render Service**:
   - Go to [Render Dashboard](https://dashboard.render.com)
   - Click "New +" → "Web Service"
   - Connect your GitHub repository
   - Select the repository
   - Configure settings:
     - **Name**: lpu-attendance-system
     - **Environment**: Python 3
     - **Build Command**: `pip install -r requirements.txt`
     - **Start Command**: `uvicorn main:app --host 0.0.0.0 --port $PORT`
     - **Instance Type**: Free (or paid for better performance)

3. **Add Environment Variables** (if needed):
   - Render automatically sets `$PORT`
   - Database will be created in `/app/data/` directory

4. **Deploy**:
   - Click "Create Web Service"
   - Wait for deployment to complete
   - Your app will be available at `https://your-app-name.onrender.com`

### Deployment Files Created
- `render.yaml` - Render configuration file
- `Procfile` - Process definition for Render
- `.gitignore` - Git ignore file
- Updated `requirements.txt` - Clean dependencies
- Updated `main.py` - Production database configuration

### Default Credentials
- **Admin**: `admin` / `admin123`
- **Faculty**: `faculty` / `faculty123`
- **Vendor**: `vendor` / `vendor123`
- **Student**: `student` / `student123`

## API Endpoints

### Dashboard
- `GET /` - Main dashboard page
- `GET /api/dashboard/stats` - Get dashboard statistics

### Students
- `GET /api/students` - Get all students
- `POST /api/students` - Create new student
- `POST /api/students/{student_id}/face` - Upload face image

### Attendance
- `POST /api/attendance/mark` - Mark attendance via face recognition
- `GET /api/attendance/today` - Get today's attendance
- `POST /api/attendance/manual` - Manual attendance marking

## Usage

1. **Add Students**: Use the student management section to add students
2. **Upload Face Images**: Upload face images for each student
3. **Start Recognition**: Use the live camera feed to automatically mark attendance
4. **View Reports**: Check attendance statistics and reports

## Project Structure

```
LPU ATTENDANCE/
├── main.py                 # FastAPI application
├── requirements.txt        # Python dependencies
├── templates/
│   └── dashboard.html      # Main dashboard template
├── static/
│   ├── js/
│   │   └── app.js         # Frontend JavaScript
│   ├── uploads/           # Uploaded images
│   └── faces/             # Student face images
└── attendance.db          # SQLite database
```

## Notes

- The system uses SQLite for simplicity (can be upgraded to PostgreSQL/MySQL)
- Face recognition accuracy depends on image quality
- Camera permissions are required for live recognition
- The system simulates notifications (can be integrated with email/SMS services)

## Future Enhancements

- Email/SMS notifications
- Mobile app support
- Advanced analytics
- Multi-camera support
- Cloud deployment
