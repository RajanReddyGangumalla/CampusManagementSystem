from sqlalchemy import create_engine, Column, Integer, String, DateTime, Boolean, Float, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime, timedelta
import json
import random

# Database setup
DATABASE_URL = "sqlite:///./attendance.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Import models from main.py
from main import Student, Attendance

def create_sample_data():
    db = SessionLocal()
    
    try:
        # Check if data already exists
        if db.query(Student).count() > 0:
            print("Sample data already exists!")
            return
        
        # Sample students
        sample_students = [
            {"name": "Rajan Kumar", "roll_number": "LPU2021001", "email": "rajan.kumar@lpu.in", "phone": "9876543210"},
            {"name": "Neha Sharma", "roll_number": "LPU2021002", "email": "neha.sharma@lpu.in", "phone": "9876543211"},
            {"name": "Ajay Singh", "roll_number": "LPU2021003", "email": "ajay.singh@lpu.in", "phone": "9876543212"},
            {"name": "Priya Patel", "roll_number": "LPU2021004", "email": "priya.patel@lpu.in", "phone": "9876543213"},
            {"name": "Vieram Reddy", "roll_number": "LPU2021005", "email": "vieram.reddy@lpu.in", "phone": "9876543214"},
            {"name": "Ananya Gupta", "roll_number": "LPU2021006", "email": "ananya.gupta@lpu.in", "phone": "9876543215"},
            {"name": "Karan Verma", "roll_number": "LPU2021007", "email": "karan.verma@lpu.in", "phone": "9876543216"},
            {"name": "Sneha Joshi", "roll_number": "LPU2021008", "email": "sneha.joshi@lpu.in", "phone": "9876543217"},
            {"name": "Rohit Kumar", "roll_number": "LPU2021009", "email": "rohit.kumar@lpu.in", "phone": "9876543218"},
            {"name": "Pooja Singh", "roll_number": "LPU2021010", "email": "pooja.singh@lpu.in", "phone": "9876543219"},
        ]
        
        # Create students
        created_students = []
        for student_data in sample_students:
            student = Student(**student_data)
            db.add(student)
            created_students.append(student)
        
        db.commit()
        
        # Refresh to get IDs
        for student in created_students:
            db.refresh(student)
        
        print(f"Created {len(created_students)} students")
        
        # Create sample attendance for the last 7 days
        today = datetime.now().date()
        statuses = ["Present", "Absent", "Late"]
        status_weights = [0.7, 0.2, 0.1]  # 70% present, 20% absent, 10% late
        
        for days_ago in range(7, 0, -1):
            attendance_date = datetime.combine(today - timedelta(days=days_ago), datetime.min.time())
            
            for student in created_students:
                # Random status with weighted probability
                status = random.choices(statuses, weights=status_weights)[0]
                
                # Random time between 8:00 AM and 11:00 AM
                hour = random.randint(8, 11)
                minute = random.randint(0, 59)
                attendance_time = attendance_date.replace(hour=hour, minute=minute)
                
                # Skip if status is Absent (no time needed)
                if status == "Absent":
                    attendance_time = attendance_date.replace(hour=9, minute=0)
                
                attendance = Attendance(
                    student_id=student.id,
                    date=attendance_time,
                    status=status,
                    confidence=random.uniform(0.85, 0.99),
                    marked_by=random.choice(["system", "faculty"]),
                    marked_at=attendance_time
                )
                db.add(attendance)
        
        db.commit()
        print("Created sample attendance records for the last 7 days")
        
        # Create today's attendance for some students
        today_start = datetime.combine(today, datetime.min.time())
        today_end = datetime.combine(today, datetime.max.time())
        
        # Mark some students as present today
        present_students = random.sample(created_students, k=random.randint(6, 8))
        for student in present_students:
            hour = random.randint(8, 10)
            minute = random.randint(0, 59)
            attendance_time = datetime.now().replace(hour=hour, minute=minute, second=0, microsecond=0)
            
            status = "Late" if hour >= 10 else "Present"
            
            attendance = Attendance(
                student_id=student.id,
                date=attendance_time,
                status=status,
                confidence=random.uniform(0.90, 0.99),
                marked_by="system",
                marked_at=attendance_time
            )
            db.add(attendance)
        
        db.commit()
        print(f"Created today's attendance for {len(present_students)} students")
        
        print("\nSample data created successfully!")
        print("Students created:")
        for student in created_students:
            print(f"  - {student.name} ({student.roll_number})")
            
    except Exception as e:
        print(f"Error creating sample data: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    create_sample_data()
