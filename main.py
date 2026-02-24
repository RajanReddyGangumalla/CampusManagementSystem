from fastapi import FastAPI, Request, File, UploadFile, Form, HTTPException, Depends, status
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse, RedirectResponse
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Boolean, Float, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from datetime import date, datetime, timedelta
import os
import cv2
import numpy as np
import json
import glob
import shutil
import hashlib
import secrets
from typing import List, Optional
from pydantic import BaseModel

app = FastAPI(title="Smart Face Recognition Attendance System", version="1.0.0")

# Database setup
import sys
if sys.platform == "win32":
    DATABASE_URL = "sqlite:///./attendance.db"
else:
    # For Render and other production environments
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./attendance.db")
    if DATABASE_URL.startswith("sqlite"):
        # Ensure the data directory exists for Render
        data_dir = "/app/data"
        os.makedirs(data_dir, exist_ok=True)
        DATABASE_URL = "sqlite:////app/data/attendance.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Static files and templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Create directories
os.makedirs("static/uploads", exist_ok=True)
os.makedirs("static/faces", exist_ok=True)
os.makedirs("templates", exist_ok=True)

# Database Models
class Student(Base):
    __tablename__ = "students"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    roll_number = Column(String, unique=True, index=True)
    email = Column(String, unique=True, index=True)
    phone = Column(String)
    face_image_path = Column(String)
    face_encoding = Column(Text)  # JSON string of face encoding
    created_at = Column(DateTime, default=datetime.utcnow)

class Attendance(Base):
    __tablename__ = "attendance"
    
    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, index=True)
    date = Column(DateTime, default=datetime.utcnow)
    status = Column(String)  # Present, Absent, Late
    confidence = Column(Float)
    marked_by = Column(String)  # faculty, system
    marked_at = Column(DateTime, default=datetime.utcnow)
    image_path = Column(String)

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    email = Column(String, unique=True, index=True)
    password_hash = Column(String)
    full_name = Column(String)
    role = Column(String, default="faculty")  # faculty, vendor, admin, student
    is_active = Column(Boolean, default=True)
    is_admin = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_login = Column(DateTime, nullable=True)

class FoodItem(Base):
    __tablename__ = "food_items"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    description = Column(Text)
    price = Column(Float)
    category = Column(String)  # breakfast, lunch, snacks, beverages
    image_url = Column(String)
    is_available = Column(Boolean, default=True)
    vendor_id = Column(Integer, index=True)
    preparation_time = Column(Integer)  # minutes
    created_at = Column(DateTime, default=datetime.utcnow)

class BreakTimeSlot(Base):
    __tablename__ = "break_time_slots"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)  # "Morning Break", "Lunch Break", "Evening Break"
    start_time = Column(DateTime)
    end_time = Column(DateTime)
    max_orders = Column(Integer)
    is_active = Column(Boolean, default=True)

class FoodOrder(Base):
    __tablename__ = "food_orders"
    
    id = Column(Integer, primary_key=True, index=True)
    order_number = Column(String, unique=True, index=True)
    student_id = Column(Integer, index=True)
    student_name = Column(String)
    student_email = Column(String)
    break_slot_id = Column(Integer, index=True)
    total_amount = Column(Float)
    status = Column(String, default="pending")  # pending, confirmed, preparing, ready, completed, cancelled
    ordered_at = Column(DateTime, default=datetime.utcnow)
    pickup_time = Column(DateTime)
    notes = Column(Text)

class OrderItem(Base):
    __tablename__ = "order_items"
    
    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, index=True)
    food_item_id = Column(Integer, index=True)
    quantity = Column(Integer)
    price_per_item = Column(Float)
    subtotal = Column(Float)

# Campus Resource Management Models
class Block(Base):
    __tablename__ = "blocks"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True)
    code = Column(String, unique=True, index=True)
    total_classrooms = Column(Integer, default=0)
    total_capacity = Column(Integer, default=0)
    description = Column(Text)
    is_active = Column(Boolean, default=True)

class Classroom(Base):
    __tablename__ = "classrooms"
    
    id = Column(Integer, primary_key=True, index=True)
    room_number = Column(String, index=True)
    block_id = Column(Integer, index=True)
    capacity = Column(Integer)
    room_type = Column(String)  # lecture, lab, seminar, conference
    equipment = Column(Text)  # JSON string of equipment
    is_active = Column(Boolean, default=True)

class Course(Base):
    __tablename__ = "courses"
    
    id = Column(Integer, primary_key=True, index=True)
    code = Column(String, unique=True, index=True)
    name = Column(String, index=True)
    credits = Column(Integer)
    department = Column(String)
    semester = Column(String)
    is_active = Column(Boolean, default=True)

class CourseAllocation(Base):
    __tablename__ = "course_allocations"
    
    id = Column(Integer, primary_key=True, index=True)
    course_id = Column(Integer, index=True)
    faculty_id = Column(Integer, index=True)
    classroom_id = Column(Integer, index=True)
    block_id = Column(Integer, index=True)
    semester = Column(String)
    academic_year = Column(String)
    scheduled_hours = Column(Integer)  # Total teaching hours per week
    student_count = Column(Integer)
    is_active = Column(Boolean, default=True)

# Make-Up Classes & Remedial Module Models
class MakeUpClass(Base):
    __tablename__ = "make_up_classes"
    
    id = Column(Integer, primary_key=True, index=True)
    faculty_id = Column(Integer, index=True)
    course_id = Column(Integer, index=True)
    original_class_id = Column(Integer, index=True)  # Reference to original class if rescheduling
    title = Column(String)
    description = Column(Text)
    scheduled_date = Column(DateTime)
    start_time = Column(DateTime)
    end_time = Column(DateTime)
    classroom_id = Column(Integer, index=True)
    block_id = Column(Integer, index=True)
    remedial_code = Column(String, unique=True, index=True)  # Auto-generated code
    max_students = Column(Integer)
    is_remedial = Column(Boolean, default=False)  # True for remedial, False for make-up
    status = Column(String, default="scheduled")  # scheduled, completed, cancelled
    ai_predicted_rush = Column(Boolean, default=False)
    ai_suggested_time = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)
    notes = Column(Text)

class RemedialAttendance(Base):
    __tablename__ = "remedial_attendance"
    
    id = Column(Integer, primary_key=True, index=True)
    make_up_class_id = Column(Integer, index=True)
    student_id = Column(Integer, index=True)
    student_name = Column(String)
    student_email = Column(String)
    attendance_method = Column(String)  # code, face_recognition
    marked_at = Column(DateTime, default=datetime.utcnow)
    remedial_code = Column(String)
    is_verified = Column(Boolean, default=False)
    verification_method = Column(String)  # face_match, code_valid

class RushPrediction(Base):
    __tablename__ = "rush_predictions"
    
    id = Column(Integer, primary_key=True, index=True)
    make_up_class_id = Column(Integer, index=True)
    predicted_students = Column(Integer)
    confidence_score = Column(Float)
    prediction_factors = Column(Text)  # JSON string of factors
    recommended_adjustments = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    actual_attendance = Column(Integer)  # Filled after class

# Create tables
Base.metadata.create_all(bind=engine)

# Dependency to get DB session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Pydantic models
class StudentCreate(BaseModel):
    name: str
    roll_number: str
    email: str
    phone: str

class AttendanceResponse(BaseModel):
    id: int
    student_id: int
    date: datetime
    status: str
    confidence: float
    marked_by: str
    marked_at: datetime

class UserCreate(BaseModel):
    username: str
    email: str
    password: str
    full_name: str

class UserLogin(BaseModel):
    username: str
    password: str
    module: str = "attendance"  # attendance or food-stall

class FoodItemCreate(BaseModel):
    name: str
    description: str
    price: float
    category: str
    preparation_time: int
    image_url: Optional[str] = None

class FoodItemResponse(BaseModel):
    id: int
    name: str
    description: str
    price: float
    category: str
    preparation_time: int
    image_url: Optional[str]
    is_available: bool
    created_at: datetime

class BreakTimeSlotResponse(BaseModel):
    id: int
    name: str
    start_time: datetime
    end_time: datetime
    max_orders: int
    is_active: bool

class OrderItemCreate(BaseModel):
    food_item_id: int
    quantity: int

class FoodOrderCreate(BaseModel):
    student_name: str
    student_email: str
    break_slot_id: int
    items: List[OrderItemCreate]
    notes: Optional[str] = None

class FoodOrderResponse(BaseModel):
    id: int
    order_number: str
    student_name: str
    student_email: str
    break_slot_id: int
    total_amount: float
    status: str
    ordered_at: datetime
    pickup_time: Optional[datetime]
    notes: Optional[str]

# Campus Resource Pydantic Models
class BlockCreate(BaseModel):
    name: str
    code: str
    description: Optional[str] = None

class BlockResponse(BaseModel):
    id: int
    name: str
    code: str
    total_classrooms: int
    total_capacity: int
    description: Optional[str]
    is_active: bool

class ClassroomCreate(BaseModel):
    room_number: str
    block_id: int
    capacity: int
    room_type: str
    equipment: Optional[str] = None

class ClassroomResponse(BaseModel):
    id: int
    room_number: str
    block_id: int
    capacity: int
    room_type: str
    equipment: Optional[str]
    is_active: bool

class CourseCreate(BaseModel):
    code: str
    name: str
    credits: int
    department: str
    semester: str

class CourseResponse(BaseModel):
    id: int
    code: str
    name: str
    credits: int
    department: str
    semester: str
    is_active: bool

class CourseAllocationCreate(BaseModel):
    course_id: int
    faculty_id: int
    classroom_id: int
    block_id: int
    semester: str
    academic_year: str
    scheduled_hours: int
    student_count: int

class ResourceUtilizationResponse(BaseModel):
    total_blocks: int
    total_classrooms: int
    total_capacity: int
    utilized_capacity: int
    capacity_utilization_percent: float
    total_faculty: int
    total_courses: int
    avg_workload: float

# Make-Up Classes Pydantic Models
class MakeUpClassCreate(BaseModel):
    course_id: int
    title: str
    description: str
    scheduled_date: datetime
    start_time: datetime
    end_time: datetime
    classroom_id: int
    max_students: int
    is_remedial: bool = False
    notes: Optional[str] = None

class MakeUpClassResponse(BaseModel):
    id: int
    faculty_id: int
    course_id: int
    title: str
    description: str
    scheduled_date: datetime
    start_time: datetime
    end_time: datetime
    classroom_id: int
    block_id: int
    remedial_code: str
    max_students: int
    is_remedial: bool
    status: str
    ai_predicted_rush: bool
    ai_suggested_time: Optional[datetime]
    created_at: datetime
    notes: Optional[str]

class RemedialAttendanceCreate(BaseModel):
    make_up_class_id: int
    student_name: str
    student_email: str
    remedial_code: str
    attendance_method: str = "code"

class RemedialAttendanceResponse(BaseModel):
    id: int
    make_up_class_id: int
    student_id: int
    student_name: str
    student_email: str
    attendance_method: str
    marked_at: datetime
    remedial_code: str
    is_verified: bool
    verification_method: str

class RushPredictionResponse(BaseModel):
    id: int
    make_up_class_id: int
    predicted_students: int
    confidence_score: float
    prediction_factors: str
    recommended_adjustments: str
    created_at: datetime
    actual_attendance: Optional[int]

# Authentication helper functions
def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def verify_password(password: str, hashed: str) -> bool:
    return hashlib.sha256(password.encode()).hexdigest() == hashed

def create_default_admin():
    db = SessionLocal()
    try:
        # Check if admin user exists
        admin = db.query(User).filter(User.username == "admin").first()
        if not admin:
            admin_user = User(
                username="admin",
                email="admin@lpu.edu",
                password_hash=hash_password("admin123"),
                full_name="System Administrator",
                role="admin",
                is_admin=True
            )
            db.add(admin_user)
            db.commit()
            db.refresh(admin_user)
            print("Default admin user created: username=admin, password=admin123")
        
        # Create sample faculty user
        faculty = db.query(User).filter(User.username == "faculty").first()
        if not faculty:
            faculty_user = User(
                username="faculty",
                email="faculty@lpu.edu",
                password_hash=hash_password("faculty123"),
                full_name="John Faculty",
                role="faculty"
            )
            db.add(faculty_user)
            db.commit()
            print("Sample faculty user created: username=faculty, password=faculty123")
        
        # Create sample vendor user
        vendor = db.query(User).filter(User.username == "vendor").first()
        vendor_user = None
        if not vendor:
            vendor_user = User(
                username="vendor",
                email="vendor@lpu.edu",
                password_hash=hash_password("vendor123"),
                full_name="Mike Vendor",
                role="vendor"
            )
            db.add(vendor_user)
            db.commit()
            db.refresh(vendor_user)
            print("Sample vendor user created: username=vendor, password=vendor123")
        else:
            vendor_user = vendor
        
        # Create sample student user
        student = db.query(User).filter(User.username == "student").first()
        if not student:
            student_user = User(
                username="student",
                email="student@lpu.edu",
                password_hash=hash_password("student123"),
                full_name="Jane Student",
                role="student"
            )
            db.add(student_user)
            db.commit()
            db.refresh(student_user)
            print("Sample student user created: username=student, password=student123")
        
        # Create break time slots
        if db.query(BreakTimeSlot).count() == 0:
            today = date.today()
            slots = [
                BreakTimeSlot(
                    name="Morning Break",
                    start_time=datetime.combine(today, datetime.min.time().replace(hour=10, minute=30)),
                    end_time=datetime.combine(today, datetime.min.time().replace(hour=11, minute=0)),
                    max_orders=50
                ),
                BreakTimeSlot(
                    name="Lunch Break",
                    start_time=datetime.combine(today, datetime.min.time().replace(hour=12, minute=30)),
                    end_time=datetime.combine(today, datetime.min.time().replace(hour=13, minute=30)),
                    max_orders=100
                ),
                BreakTimeSlot(
                    name="Evening Break",
                    start_time=datetime.combine(today, datetime.min.time().replace(hour=16, minute=0)),
                    end_time=datetime.combine(today, datetime.min.time().replace(hour=16, minute=30)),
                    max_orders=50
                )
            ]
            for slot in slots:
                db.add(slot)
            db.commit()
            print("Created break time slots")
        
        # Create sample food items
        if db.query(FoodItem).count() == 0:
            food_items = [
                FoodItem(
                    name="Samosa",
                    description="Crispy pastry filled with spiced potatoes and peas",
                    price=20.0,
                    category="snacks",
                    vendor_id=vendor_user.id if vendor_user else 1,
                    preparation_time=5
                ),
                FoodItem(
                    name="Veg Sandwich",
                    description="Fresh vegetables with cheese in toasted bread",
                    price=40.0,
                    category="lunch",
                    vendor_id=vendor_user.id if vendor_user else 1,
                    preparation_time=10
                ),
                FoodItem(
                    name="Tea",
                    description="Hot Indian tea with spices",
                    price=15.0,
                    category="beverages",
                    vendor_id=vendor_user.id if vendor_user else 1,
                    preparation_time=3
                ),
                FoodItem(
                    name="Idli",
                    description="Steamed rice cakes served with sambar",
                    price=30.0,
                    category="breakfast",
                    vendor_id=vendor_user.id if vendor_user else 1,
                    preparation_time=15
                )
            ]
            for item in food_items:
                db.add(item)
            db.commit()
            print("Created sample food items")
        
        # Create sample campus resource data
        if db.query(Block).count() == 0:
            # Create LPU campus blocks based on actual map
            blocks = [
                Block(name="Academic Block 1", code="AB1", description="Main academic building with departments and classrooms"),
                Block(name="Academic Block 2", code="AB2", description="Engineering and technology departments"),
                Block(name="Academic Block 3", code="AB3", description="Science and research laboratories"),
                Block(name="Academic Block 4", code="AB4", description="Management and commerce departments"),
                Block(name="Academic Block 5", code="AB5", description="Arts and humanities departments"),
                Block(name="Library Block", code="LIB", description="Central library with study areas"),
                Block(name="Computer Center", code="CC", description="IT infrastructure and computer labs"),
                Block(name="Administration Block", code="ADM", description="University administrative offices"),
                Block(name="Workshop Block", code="WS", description="Engineering workshops and labs"),
                Block(name="Cafeteria Block", code="CAF", description="Food court and dining facilities")
            ]
            
            created_blocks = []
            for block in blocks:
                db.add(block)
                db.commit()
                db.refresh(block)
                created_blocks.append(block)
            print("Created LPU campus blocks")
            
            # Create classrooms with realistic capacities
            classrooms = []
            room_configs = [
                # Academic Block 1 - 8 classrooms
                ("AB1", "lecture", 60, 6), ("AB1", "lab", 30, 2),
                # Academic Block 2 - 8 classrooms  
                ("AB2", "lecture", 60, 6), ("AB2", "lab", 30, 2),
                # Academic Block 3 - 8 classrooms
                ("AB3", "lecture", 60, 5), ("AB3", "lab", 25, 3),
                # Academic Block 4 - 6 classrooms
                ("AB4", "lecture", 50, 4), ("AB4", "seminar", 25, 2),
                # Academic Block 5 - 6 classrooms
                ("AB5", "lecture", 50, 4), ("AB5", "seminar", 25, 2),
                # Library - Study rooms
                ("LIB", "seminar", 30, 4), ("LIB", "lecture", 100, 2),
                # Computer Center - Labs
                ("CC", "lab", 40, 6), ("CC", "lecture", 60, 2),
                # Administration - Conference rooms
                ("ADM", "seminar", 20, 3), ("ADM", "lecture", 50, 1),
                # Workshop - Lab spaces
                ("WS", "lab", 25, 5), ("WS", "lecture", 40, 1),
                # Cafeteria - No classrooms
            ]
            
            room_counter = {}
            for block_code, room_type, capacity, count in room_configs:
                if block_code not in room_counter:
                    room_counter[block_code] = 1
                
                block = next(b for b in created_blocks if b.code == block_code)
                
                for i in range(count):
                    classroom = Classroom(
                        room_number=f"{block_code}-{room_counter[block_code]:02d}",
                        block_id=block.id,
                        capacity=capacity,
                        room_type=room_type,
                        equipment='{"projector": true, "whiteboard": true, "computer": true, "wifi": true}' if room_type == "lab" 
                                else '{"projector": true, "whiteboard": true, "wifi": true}' if room_type == "lecture"
                                else '{"projector": true, "whiteboard": true, "wifi": true, "video_conference": true}'
                    )
                    classrooms.append(classroom)
                    room_counter[block_code] += 1
            
            for classroom in classrooms:
                db.add(classroom)
            db.commit()
            print("Created LPU classrooms")
            
            # Update block classroom and capacity counts
            for block in created_blocks:
                block_classrooms = db.query(Classroom).filter(Classroom.block_id == block.id).all()
                block.total_classrooms = len(block_classrooms)
                block.total_capacity = sum(room.capacity for room in block_classrooms)
            
            db.commit()
            
            # Create LPU courses
            courses = [
                Course(code="CSE101", name="Computer Fundamentals", credits=4, department="Computer Science", semester="Fall 2024"),
                Course(code="CSE201", name="Data Structures", credits=4, department="Computer Science", semester="Fall 2024"),
                Course(code="ECE101", name="Basic Electronics", credits=3, department="Electronics", semester="Fall 2024"),
                Course(code="MEC101", name="Engineering Mechanics", credits=4, department="Mechanical", semester="Fall 2024"),
                Course(code="CVE101", name="Civil Engineering Basics", credits=3, department="Civil", semester="Fall 2024"),
                Course(code="MTH101", name="Mathematics I", credits=4, department="Mathematics", semester="Fall 2024"),
                Course(code="PHY101", name="Physics I", credits=3, department="Physics", semester="Fall 2024"),
                Course(code="CHM101", name="Chemistry I", credits=3, department="Chemistry", semester="Fall 2024"),
                Course(code="MGT101", name="Business Management", credits=3, department="Management", semester="Fall 2024"),
                Course(code="ENG101", name="Communication Skills", credits=2, department="English", semester="Fall 2024")
            ]
            
            created_courses = []
            for course in courses:
                db.add(course)
                db.commit()
                db.refresh(course)
                created_courses.append(course)
            print("Created LPU courses")
            
            # Create sample course allocations with realistic student counts
            allocations = []
            for i, course in enumerate(created_courses):
                # Assign courses to appropriate classrooms
                if i < len(classrooms):
                    classroom = classrooms[i]
                    # Realistic student counts based on course popularity
                    student_count = min(classroom.capacity - 5, 55 if "CSE" in course.code else 45 if "MTH" in course.code else 40)
                    
                    allocation = CourseAllocation(
                        course_id=course.id,
                        faculty_id=faculty_user.id if faculty else 1,
                        classroom_id=classroom.id,
                        block_id=classroom.block_id,
                        semester="Fall 2024",
                        academic_year="2024-2025",
                        scheduled_hours=4 if course.credits == 4 else 3,
                        student_count=student_count
                    )
                    allocations.append(allocation)
            
            for allocation in allocations:
                db.add(allocation)
            db.commit()
            print("Created LPU course allocations")
            
    finally:
        db.close()

# Create default admin on startup
create_default_admin()

def _detect_faces_bgr(image_bgr: np.ndarray) -> list[tuple[int, int, int, int]]:
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    cascade_path = os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml")
    detector = cv2.CascadeClassifier(cascade_path)
    faces = detector.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60))
    return [(int(x), int(y), int(w), int(h)) for (x, y, w, h) in faces]

def _largest_face(faces: list[tuple[int, int, int, int]]) -> Optional[tuple[int, int, int, int]]:
    if not faces:
        return None
    return max(faces, key=lambda f: f[2] * f[3])

def _face_histogram(image_bgr: np.ndarray, face: tuple[int, int, int, int]) -> np.ndarray:
    x, y, w, h = face
    roi = image_bgr[y : y + h, x : x + w]
    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, (100, 100), interpolation=cv2.INTER_AREA)
    hist = cv2.calcHist([gray], [0], None, [256], [0, 256])
    hist = cv2.normalize(hist, hist).flatten()
    return hist

class FaceRecognitionService:
    def __init__(self):
        self.known_face_hists: list[np.ndarray] = []
        self.known_face_ids: list[int] = []
        self.load_known_faces()
    
    def load_known_faces(self):
        self.known_face_hists = []
        self.known_face_ids = []
        db = SessionLocal()
        try:
            students = db.query(Student).filter(Student.face_encoding.isnot(None)).all()
            for student in students:
                if student.face_encoding:
                    encoding = json.loads(student.face_encoding)
                    self.known_face_hists.append(np.array(encoding, dtype=np.float32))
                    self.known_face_ids.append(student.id)
        finally:
            db.close()
    
    def recognize_face(self, image_data: bytes):
        try:
            nparr = np.frombuffer(image_data, np.uint8)
            image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if image is None:
                return []

            faces = _detect_faces_bgr(image)
            if not faces:
                return []

            results = []
            for face in faces:
                query_hist = _face_histogram(image, face)

                best_match_index = None
                best_score = -1.0
                for idx, known_hist in enumerate(self.known_face_hists):
                    score = float(cv2.compareHist(query_hist.astype(np.float32), known_hist.astype(np.float32), cv2.HISTCMP_CORREL))
                    if score > best_score:
                        best_score = score
                        best_match_index = idx

                # Map correlation score roughly into [0,1]
                confidence = max(0.0, min(1.0, (best_score + 1.0) / 2.0))

                if best_match_index is not None and confidence >= 0.65:
                    student_id = self.known_face_ids[best_match_index]
                    db = SessionLocal()
                    try:
                        student = db.query(Student).filter(Student.id == student_id).first()
                        if student:
                            results.append({
                                "student_id": student_id,
                                "name": student.name,
                                "confidence": confidence,
                                "status": "detected"
                            })
                    finally:
                        db.close()
                else:
                    results.append({
                        "student_id": None,
                        "name": "Unknown",
                        "confidence": confidence,
                        "status": "unknown"
                    })

            return results

        except Exception as e:
            print(f"Face recognition error: {e}")
            return []

# Initialize face recognition service
face_service = FaceRecognitionService()

# Session management
sessions = {}

def create_session(user_id: int) -> str:
    session_id = secrets.token_urlsafe(32)
    sessions[session_id] = {
        "user_id": user_id,
        "created_at": datetime.utcnow()
    }
    return session_id

def get_user_from_session(session_id: str) -> Optional[User]:
    if session_id not in sessions:
        return None
    
    session_data = sessions[session_id]
    # Check if session is older than 24 hours
    if datetime.utcnow() - session_data["created_at"] > timedelta(hours=24):
        del sessions[session_id]
        return None
    
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.id == session_data["user_id"]).first()
        return user
    finally:
        db.close()

def delete_session(session_id: str):
    if session_id in sessions:
        del sessions[session_id]

# Routes
@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})

@app.post("/api/login")
async def login(request: Request, login_data: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(
        (User.username == login_data.username) | (User.email == login_data.username)
    ).first()
    
    if not user or not verify_password(login_data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    if not user.is_active:
        raise HTTPException(status_code=401, detail="Account is inactive")
    
    # Validate module access
    if login_data.module == "attendance" and user.role not in ["faculty", "admin"]:
        raise HTTPException(status_code=403, detail="Access denied. This module is for faculty only.")
    
    if login_data.module == "food-stall" and user.role not in ["vendor", "admin", "faculty"]:
        raise HTTPException(status_code=403, detail="Access denied. This module is for vendors and faculty only.")
    
    if login_data.module == "resource" and user.role not in ["admin", "faculty"]:
        raise HTTPException(status_code=403, detail="Access denied. This module is for administrators and faculty only.")
    
    if login_data.module == "remedial" and user.role not in ["admin", "faculty", "student"]:
        raise HTTPException(status_code=403, detail="Access denied. This module is for faculty, students, and administrators only.")
    
    # Update last login
    user.last_login = datetime.utcnow()
    db.commit()
    
    # Create session
    session_id = create_session(user.id)
    
    response = JSONResponse({
        "message": "Login successful",
        "user": {
            "id": user.id,
            "username": user.username,
            "full_name": user.full_name,
            "role": user.role,
            "is_admin": user.is_admin,
            "module": login_data.module
        }
    })
    
    response.set_cookie(
        key="session_id",
        value=session_id,
        httponly=True,
        secure=False,  # Set to True in production with HTTPS
        samesite="lax",
        max_age=86400  # 24 hours
    )
    
    return response

@app.post("/api/logout")
async def logout(request: Request):
    session_id = request.cookies.get("session_id")
    if session_id:
        delete_session(session_id)
    
    response = JSONResponse({"message": "Logout successful"})
    response.delete_cookie("session_id")
    return response

def get_current_user(request: Request) -> Optional[User]:
    session_id = request.cookies.get("session_id")
    return get_user_from_session(session_id) if session_id else None

@app.get("/api/auth/status")
async def auth_status(request: Request):
    user = get_current_user(request)
    if user:
        return {"authenticated": True, "user": {"username": user.username, "full_name": user.full_name}}
    else:
        return {"authenticated": False}
@app.get("/favicon.ico")
async def favicon():
    return FileResponse("static/logo.png", media_type="image/x-icon")

@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    current_user = get_current_user(request)
    if not current_user:
        return RedirectResponse(url="/login", status_code=302)
    
    if current_user.role not in ["faculty", "admin"]:
        raise HTTPException(status_code=403, detail="Access denied")
    
    return templates.TemplateResponse("dashboard.html", {"request": request, "user": current_user})

@app.get("/food-stall", response_class=HTMLResponse)
async def food_stall_dashboard(request: Request):
    current_user = get_current_user(request)
    if not current_user:
        return RedirectResponse(url="/login", status_code=302)
    
    if current_user.role == "faculty":
        # Redirect faculty to the faculty ordering page
        return templates.TemplateResponse("faculty-ordering.html", {"request": request, "user": current_user})
    elif current_user.role not in ["vendor", "admin"]:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # For vendors and admins, show the vendor dashboard
    html_content = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Food Stall Pre-Ordering System</title>
        <link rel="icon" type="image/x-icon" href="/favicon.ico">
        <link href="https://cdn.jsdelivr.net/npm/tailwindcss@2.2.19/dist/tailwind.min.css" rel="stylesheet">
        <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
        <style>
            body {
                background: linear-gradient(135deg, #0b1020 0%, #151a2e 40%, #0b1020 100%);
                min-height: 100vh;
                color: white;
            }
            .glass-card {
                background: rgba(255, 255, 255, 0.1);
                backdrop-filter: blur(10px);
                border: 1px solid rgba(255, 255, 255, 0.2);
                border-radius: 20px;
            }
        </style>
    </head>
    <body>
        <div class="container mx-auto px-4 py-8">
            <div class="glass-card p-8 max-w-4xl mx-auto">
                <div class="flex justify-between items-center mb-8">
                    <div>
                        <h1 class="text-3xl font-bold mb-2">Food Stall Pre-Ordering System</h1>
                        <p class="text-gray-300">Vendor Dashboard</p>
                    </div>
                    <div class="flex items-center space-x-4">
                        <span class="text-sm">Welcome, {{ user.full_name }}</span>
                        <button onclick="logout()" class="bg-red-600 hover:bg-red-700 px-4 py-2 rounded-lg">
                            <i class="fas fa-sign-out-alt mr-2"></i>Logout
                        </button>
                    </div>
                </div>
                
                <div class="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
                    <div class="glass-card p-6 text-center">
                        <i class="fas fa-shopping-cart text-4xl text-orange-500 mb-4"></i>
                        <h3 class="text-xl font-semibold mb-2">Total Orders</h3>
                        <p class="text-3xl font-bold" id="totalOrders">0</p>
                    </div>
                    <div class="glass-card p-6 text-center">
                        <i class="fas fa-clock text-4xl text-blue-500 mb-4"></i>
                        <h3 class="text-xl font-semibold mb-2">Pending Orders</h3>
                        <p class="text-3xl font-bold" id="pendingOrders">0</p>
                    </div>
                    <div class="glass-card p-6 text-center">
                        <i class="fas fa-check-circle text-4xl text-green-500 mb-4"></i>
                        <h3 class="text-xl font-semibold mb-2">Completed Today</h3>
                        <p class="text-3xl font-bold" id="completedToday">0</p>
                    </div>
                </div>
                
                <div class="glass-card p-6 mb-8">
                    <h2 class="text-2xl font-bold mb-4">Recent Orders</h2>
                    <div id="ordersList" class="space-y-4">
                        <!-- Orders will be loaded here -->
                    </div>
                </div>
                
                <div class="glass-card p-6">
                    <h2 class="text-2xl font-bold mb-4">Quick Actions</h2>
                    <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                        <button onclick="manageMenu()" class="bg-orange-600 hover:bg-orange-700 p-4 rounded-lg text-left">
                            <i class="fas fa-plus-circle mr-2"></i>Manage Menu Items
                        </button>
                        <button onclick="viewOrders()" class="bg-blue-600 hover:bg-blue-700 p-4 rounded-lg text-left">
                            <i class="fas fa-list mr-2"></i>View All Orders
                        </button>
                        <button onclick="viewReports()" class="bg-green-600 hover:bg-green-700 p-4 rounded-lg text-left">
                            <i class="fas fa-chart-line mr-2"></i>Sales Report
                        </button>
                        <button onclick="manageSettings()" class="bg-purple-600 hover:bg-purple-700 p-4 rounded-lg text-left">
                            <i class="fas fa-cog mr-2"></i>Settings
                        </button>
                    </div>
                </div>
                
                <div class="mt-8 p-4 bg-blue-900 bg-opacity-20 rounded-lg border border-blue-700 border-opacity-30">
                    <p class="text-sm text-blue-300">
                        <i class="fas fa-info-circle mr-2"></i>
                        This is the Food Stall Pre-Ordering System. Monitor orders and manage your menu items.
                    </p>
                </div>
            </div>
        </div>
        
        <script>
            async function loadStats() {
                try {
                    const response = await fetch('/api/food-orders/stats');
                    const stats = await response.json();
                    document.getElementById('totalOrders').textContent = stats.total_orders;
                    document.getElementById('pendingOrders').textContent = stats.pending_orders;
                    document.getElementById('completedToday').textContent = stats.completed_today;
                } catch (error) {
                    console.error('Error loading stats:', error);
                }
            }
            
            async function loadOrders() {
                try {
                    const response = await fetch('/api/food-orders');
                    const orders = await response.json();
                    const ordersList = document.getElementById('ordersList');
                    
                    if (orders.length === 0) {
                        ordersList.innerHTML = '<p class="text-gray-400 text-center">No orders yet</p>';
                    } else {
                        ordersList.innerHTML = orders.slice(0, 5).map(order => `
                            <div class="flex justify-between items-center p-4 bg-gray-700 rounded-lg">
                                <div>
                                    <h4 class="font-semibold">Order #${order.order_number}</h4>
                                    <p class="text-sm text-gray-400">${order.student_name} - ${order.student_email}</p>
                                    <p class="text-sm text-gray-400">Total: ₹${order.total_amount}</p>
                                </div>
                                <div class="text-right">
                                    <span class="px-3 py-1 rounded-full text-xs font-semibold ${
                                        order.status === 'pending' ? 'bg-yellow-600' :
                                        order.status === 'confirmed' ? 'bg-blue-600' :
                                        order.status === 'preparing' ? 'bg-orange-600' :
                                        order.status === 'ready' ? 'bg-green-600' :
                                        'bg-gray-600'
                                    }">
                                        ${order.status}
                                    </span>
                                </div>
                            </div>
                        `).join('');
                    }
                } catch (error) {
                    console.error('Error loading orders:', error);
                }
            }
            
            async function logout() {
                try {
                    const response = await fetch('/api/logout', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' }
                    });
                    if (response.ok) {
                        window.location.href = '/login';
                    }
                } catch (error) {
                    console.error('Logout error:', error);
                }
            }
            
            function manageMenu() {
                alert('Menu management feature coming soon!');
            }
            
            function viewOrders() {
                alert('Full orders view coming soon!');
            }
            
            function viewReports() {
                alert('Sales reports coming soon!');
            }
            
            function manageSettings() {
                alert('Settings panel coming soon!');
            }
            
            // Load data when page loads
            loadStats();
            loadOrders();
            
            // Refresh data every 30 seconds
            setInterval(() => {
                loadStats();
                loadOrders();
            }, 30000);
        </script>
    </body>
    </html>
    """
    
    # Simple template replacement for user info
    html_content = html_content.replace("{{ user.full_name }}", current_user.full_name)
    
    return HTMLResponse(content=html_content)

# Campus Resources Management
@app.get("/campus-resources", response_class=HTMLResponse)
async def campus_resources_dashboard(request: Request):
    current_user = get_current_user(request)
    if not current_user:
        return RedirectResponse(url="/login", status_code=302)
    
    if current_user.role not in ["admin", "faculty"]:
        raise HTTPException(status_code=403, detail="Access denied")
    
    html_content = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Campus Resource Management - LPU</title>
        <link rel="icon" type="image/x-icon" href="/favicon.ico">
        <link href="https://cdn.jsdelivr.net/npm/tailwindcss@2.2.19/dist/tailwind.min.css" rel="stylesheet">
        <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
        <style>
            body {
                background: linear-gradient(135deg, #0b1020 0%, #151a2e 40%, #0b1020 100%);
                min-height: 100vh;
                color: white;
            }
            .glass-card {
                background: rgba(255, 255, 255, 0.1);
                backdrop-filter: blur(10px);
                border: 1px solid rgba(255, 255, 255, 0.2);
                border-radius: 20px;
            }
            .stat-card {
                transition: transform 0.3s ease;
            }
            .stat-card:hover {
                transform: translateY(-5px);
            }
        </style>
    </head>
    <body>
        <div class="container mx-auto px-4 py-8">
            <div class="glass-card p-8 max-w-6xl mx-auto">
                <div class="flex justify-between items-center mb-8">
                    <div>
                        <h1 class="text-3xl font-bold mb-2">
                            <i class="fas fa-building mr-3 text-blue-500"></i>
                            Campus Resource Management
                        </h1>
                        <p class="text-gray-300">Monitor and optimize campus resource utilization</p>
                    </div>
                    <div class="flex items-center space-x-4">
                        <span class="text-sm">Welcome, {{ user.full_name }}</span>
                        <button onclick="logout()" class="bg-red-600 hover:bg-red-700 px-4 py-2 rounded-lg">
                            <i class="fas fa-sign-out-alt mr-2"></i>Logout
                        </button>
                    </div>
                </div>
                
                <!-- Key Metrics -->
                <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
                    <div class="stat-card glass-card p-6 text-center">
                        <i class="fas fa-building text-4xl text-blue-500 mb-4"></i>
                        <h3 class="text-lg font-semibold mb-2">Total Blocks</h3>
                        <p class="text-3xl font-bold" id="totalBlocks">0</p>
                    </div>
                    <div class="stat-card glass-card p-6 text-center">
                        <i class="fas fa-door-open text-4xl text-green-500 mb-4"></i>
                        <h3 class="text-lg font-semibold mb-2">Classrooms</h3>
                        <p class="text-3xl font-bold" id="totalClassrooms">0</p>
                    </div>
                    <div class="stat-card glass-card p-6 text-center">
                        <i class="fas fa-users text-4xl text-purple-500 mb-4"></i>
                        <h3 class="text-lg font-semibold mb-2">Total Capacity</h3>
                        <p class="text-3xl font-bold" id="totalCapacity">0</p>
                    </div>
                    <div class="stat-card glass-card p-6 text-center">
                        <i class="fas fa-chart-pie text-4xl text-orange-500 mb-4"></i>
                        <h3 class="text-lg font-semibold mb-2">Utilization</h3>
                        <p class="text-3xl font-bold" id="utilizationPercent">0%</p>
                    </div>
                </div>
                
                <!-- Resource Management Tabs -->
                <div class="glass-card p-6 mb-8">
                    <div class="flex space-x-4 mb-6 border-b border-gray-600">
                        <button onclick="showTab('map')" class="tab-btn px-4 py-2 font-semibold text-orange-500 border-b-2 border-orange-500">
                            <i class="fas fa-map mr-2"></i>Campus Map
                        </button>
                        <button onclick="showTab('blocks')" class="tab-btn px-4 py-2 font-semibold text-gray-400 hover:text-white">
                            <i class="fas fa-building mr-2"></i>Blocks
                        </button>
                        <button onclick="showTab('classrooms')" class="tab-btn px-4 py-2 font-semibold text-gray-400 hover:text-white">
                            <i class="fas fa-door-open mr-2"></i>Classrooms
                        </button>
                        <button onclick="showTab('courses')" class="tab-btn px-4 py-2 font-semibold text-gray-400 hover:text-white">
                            <i class="fas fa-book mr-2"></i>Courses
                        </button>
                        <button onclick="showTab('allocations')" class="tab-btn px-4 py-2 font-semibold text-gray-400 hover:text-white">
                            <i class="fas fa-tasks mr-2"></i>Allocations
                        </button>
                    </div>
                    
                    <!-- Campus Map Tab -->
                    <div id="map-tab" class="tab-content">
                        <div class="flex justify-between items-center mb-4">
                            <h3 class="text-xl font-bold">LPU Campus Map</h3>
                            <div class="flex space-x-2">
                                <button onclick="toggleMapView('2d')" id="map2dBtn" class="bg-blue-600 hover:bg-blue-700 px-4 py-2 rounded-lg">
                                    <i class="fas fa-map mr-2"></i>2D View
                                </button>
                                <button onclick="toggleMapView('3d')" id="map3dBtn" class="bg-gray-600 hover:bg-gray-700 px-4 py-2 rounded-lg">
                                    <i class="fas fa-cube mr-2"></i>3D View
                                </button>
                            </div>
                        </div>
                        
                        <div class="bg-gray-800 rounded-lg p-4 mb-4">
                            <div class="grid grid-cols-2 md:grid-cols-5 gap-4 mb-4">
                                <div class="text-center">
                                    <div class="w-4 h-4 bg-blue-500 mx-auto mb-1"></div>
                                    <span class="text-xs">Academic Blocks</span>
                                </div>
                                <div class="text-center">
                                    <div class="w-4 h-4 bg-green-500 mx-auto mb-1"></div>
                                    <span class="text-xs">Library</span>
                                </div>
                                <div class="text-center">
                                    <div class="w-4 h-4 bg-purple-500 mx-auto mb-1"></div>
                                    <span class="text-xs">Computer Center</span>
                                </div>
                                <div class="text-center">
                                    <div class="w-4 h-4 bg-orange-500 mx-auto mb-1"></div>
                                    <span class="text-xs">Admin</span>
                                </div>
                                <div class="text-center">
                                    <div class="w-4 h-4 bg-red-500 mx-auto mb-1"></div>
                                    <span class="text-xs">Facilities</span>
                                </div>
                            </div>
                            
                            <!-- Interactive Campus Map -->
                            <div class="relative bg-gray-900 rounded-lg p-8" style="min-height: 400px;">
                                <!-- Campus Layout Grid -->
                                <div class="grid grid-cols-3 gap-4 max-w-4xl mx-auto">
                                    <!-- Row 1 -->
                                    <div class="col-span-3 flex justify-center space-x-4 mb-4">
                                        <div onclick="showBlockInfo('AB1')" class="block-map bg-blue-600 hover:bg-blue-500 p-4 rounded-lg cursor-pointer transition-all transform hover:scale-105">
                                            <div class="text-center">
                                                <i class="fas fa-graduation-cap text-2xl mb-2"></i>
                                                <div class="font-semibold">Academic Block 1</div>
                                                <div class="text-xs opacity-75">8 Classrooms</div>
                                            </div>
                                        </div>
                                        <div onclick="showBlockInfo('AB2')" class="block-map bg-blue-600 hover:bg-blue-500 p-4 rounded-lg cursor-pointer transition-all transform hover:scale-105">
                                            <div class="text-center">
                                                <i class="fas fa-graduation-cap text-2xl mb-2"></i>
                                                <div class="font-semibold">Academic Block 2</div>
                                                <div class="text-xs opacity-75">8 Classrooms</div>
                                            </div>
                                        </div>
                                        <div onclick="showBlockInfo('AB3')" class="block-map bg-blue-600 hover:bg-blue-500 p-4 rounded-lg cursor-pointer transition-all transform hover:scale-105">
                                            <div class="text-center">
                                                <i class="fas fa-graduation-cap text-2xl mb-2"></i>
                                                <div class="font-semibold">Academic Block 3</div>
                                                <div class="text-xs opacity-75">8 Classrooms</div>
                                            </div>
                                        </div>
                                    </div>
                                    
                                    <!-- Row 2 -->
                                    <div class="flex justify-center">
                                        <div onclick="showBlockInfo('AB4')" class="block-map bg-blue-600 hover:bg-blue-500 p-4 rounded-lg cursor-pointer transition-all transform hover:scale-105">
                                            <div class="text-center">
                                                <i class="fas fa-graduation-cap text-2xl mb-2"></i>
                                                <div class="font-semibold">Academic Block 4</div>
                                                <div class="text-xs opacity-75">6 Classrooms</div>
                                            </div>
                                        </div>
                                    </div>
                                    <div class="flex justify-center">
                                        <div onclick="showBlockInfo('LIB')" class="block-map bg-green-600 hover:bg-green-500 p-4 rounded-lg cursor-pointer transition-all transform hover:scale-105">
                                            <div class="text-center">
                                                <i class="fas fa-book text-2xl mb-2"></i>
                                                <div class="font-semibold">Library</div>
                                                <div class="text-xs opacity-75">6 Rooms</div>
                                            </div>
                                        </div>
                                    </div>
                                    <div class="flex justify-center">
                                        <div onclick="showBlockInfo('AB5')" class="block-map bg-blue-600 hover:bg-blue-500 p-4 rounded-lg cursor-pointer transition-all transform hover:scale-105">
                                            <div class="text-center">
                                                <i class="fas fa-graduation-cap text-2xl mb-2"></i>
                                                <div class="font-semibold">Academic Block 5</div>
                                                <div class="text-xs opacity-75">6 Classrooms</div>
                                            </div>
                                        </div>
                                    </div>
                                    
                                    <!-- Row 3 -->
                                    <div class="flex justify-center">
                                        <div onclick="showBlockInfo('CC')" class="block-map bg-purple-600 hover:bg-purple-500 p-4 rounded-lg cursor-pointer transition-all transform hover:scale-105">
                                            <div class="text-center">
                                                <i class="fas fa-desktop text-2xl mb-2"></i>
                                                <div class="font-semibold">Computer Center</div>
                                                <div class="text-xs opacity-75">8 Labs</div>
                                            </div>
                                        </div>
                                    </div>
                                    <div class="flex justify-center">
                                        <div onclick="showBlockInfo('ADM')" class="block-map bg-orange-600 hover:bg-orange-500 p-4 rounded-lg cursor-pointer transition-all transform hover:scale-105">
                                            <div class="text-center">
                                                <i class="fas fa-building text-2xl mb-2"></i>
                                                <div class="font-semibold">Admin Block</div>
                                                <div class="text-xs opacity-75">4 Rooms</div>
                                            </div>
                                        </div>
                                    </div>
                                    <div class="flex justify-center">
                                        <div onclick="showBlockInfo('WS')" class="block-map bg-red-600 hover:bg-red-500 p-4 rounded-lg cursor-pointer transition-all transform hover:scale-105">
                                            <div class="text-center">
                                                <i class="fas fa-tools text-2xl mb-2"></i>
                                                <div class="font-semibold">Workshop</div>
                                                <div class="text-xs opacity-75">6 Labs</div>
                                            </div>
                                        </div>
                                    </div>
                                    
                                    <!-- Row 4 - Cafeteria spanning bottom -->
                                    <div class="col-span-3 flex justify-center mt-4">
                                        <div onclick="showBlockInfo('CAF')" class="block-map bg-red-600 hover:bg-red-500 p-4 rounded-lg cursor-pointer transition-all transform hover:scale-105 w-64">
                                            <div class="text-center">
                                                <i class="fas fa-utensils text-2xl mb-2"></i>
                                                <div class="font-semibold">Cafeteria</div>
                                                <div class="text-xs opacity-75">Food Court & Dining</div>
                                            </div>
                                        </div>
                                    </div>
                                </div>
                                
                                <!-- Campus Image (if available) -->
                                <div class="mt-6 text-center">
                                    <img src="/static/campus-map.png" alt="LPU Campus Map" class="mx-auto rounded-lg max-w-full" style="max-height: 300px;" onerror="this.style.display='none'">
                                    <p class="text-xs text-gray-400 mt-2">Interactive LPU Campus Layout - Click on any block for details</p>
                                </div>
                            </div>
                        </div>
                        
                        <!-- Block Information Panel -->
                        <div id="blockInfoPanel" class="bg-gray-800 rounded-lg p-4 hidden">
                            <div class="flex justify-between items-start mb-2">
                                <h4 class="font-semibold text-lg" id="blockInfoTitle">Block Details</h4>
                                <button onclick="hideBlockInfo()" class="text-gray-400 hover:text-white">
                                    <i class="fas fa-times"></i>
                                </button>
                            </div>
                            <div id="blockInfoContent">
                                <!-- Block details will be loaded here -->
                            </div>
                        </div>
                    </div>
                    
                    <!-- Blocks Tab -->
                    <div id="blocks-tab" class="tab-content">
                        <div class="flex justify-between items-center mb-4">
                            <h3 class="text-xl font-bold">Building Blocks</h3>
                            <button onclick="addBlock()" class="bg-blue-600 hover:bg-blue-700 px-4 py-2 rounded-lg">
                                <i class="fas fa-plus mr-2"></i>Add Block
                            </button>
                        </div>
                        <div id="blocksList" class="space-y-4">
                            <!-- Blocks will be loaded here -->
                        </div>
                    </div>
                    
                    <!-- Classrooms Tab -->
                    <div id="classrooms-tab" class="tab-content hidden">
                        <div class="flex justify-between items-center mb-4">
                            <h3 class="text-xl font-bold">Classrooms</h3>
                            <button onclick="addClassroom()" class="bg-green-600 hover:bg-green-700 px-4 py-2 rounded-lg">
                                <i class="fas fa-plus mr-2"></i>Add Classroom
                            </button>
                        </div>
                        <div id="classroomsList" class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                            <!-- Classrooms will be loaded here -->
                        </div>
                    </div>
                    
                    <!-- Courses Tab -->
                    <div id="courses-tab" class="tab-content hidden">
                        <div class="flex justify-between items-center mb-4">
                            <h3 class="text-xl font-bold">Courses</h3>
                            <button onclick="addCourse()" class="bg-purple-600 hover:bg-purple-700 px-4 py-2 rounded-lg">
                                <i class="fas fa-plus mr-2"></i>Add Course
                            </button>
                        </div>
                        <div id="coursesList" class="space-y-4">
                            <!-- Courses will be loaded here -->
                        </div>
                    </div>
                    
                    <!-- Allocations Tab -->
                    <div id="allocations-tab" class="tab-content hidden">
                        <div class="flex justify-between items-center mb-4">
                            <h3 class="text-xl font-bold">Course Allocations</h3>
                            <button onclick="addAllocation()" class="bg-orange-600 hover:bg-orange-700 px-4 py-2 rounded-lg">
                                <i class="fas fa-plus mr-2"></i>Add Allocation
                            </button>
                        </div>
                        <div id="allocationsList" class="space-y-4">
                            <!-- Allocations will be loaded here -->
                        </div>
                    </div>
                </div>
                
                <!-- Workload Distribution -->
                <div class="glass-card p-6">
                    <h3 class="text-xl font-bold mb-4">
                        <i class="fas fa-chart-bar mr-2 text-green-500"></i>
                        Workload Distribution
                    </h3>
                    <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
                        <div>
                            <p class="text-sm text-gray-400 mb-2">Total Faculty</p>
                            <p class="text-2xl font-bold" id="totalFaculty">0</p>
                        </div>
                        <div>
                            <p class="text-sm text-gray-400 mb-2">Average Workload (hours/week)</p>
                            <p class="text-2xl font-bold" id="avgWorkload">0</p>
                        </div>
                    </div>
                </div>
            </div>
        </div>
        
        <script>
            async function loadResourceStats() {
                try {
                    const response = await fetch('/api/resource-stats');
                    const stats = await response.json();
                    
                    document.getElementById('totalBlocks').textContent = stats.total_blocks;
                    document.getElementById('totalClassrooms').textContent = stats.total_classrooms;
                    document.getElementById('totalCapacity').textContent = stats.total_capacity;
                    document.getElementById('utilizationPercent').textContent = stats.capacity_utilization_percent.toFixed(1) + '%';
                    document.getElementById('totalFaculty').textContent = stats.total_faculty;
                    document.getElementById('avgWorkload').textContent = stats.avg_workload.toFixed(1);
                } catch (error) {
                    console.error('Error loading resource stats:', error);
                }
            }
            
            function showTab(tabName) {
                // Hide all tabs
                document.querySelectorAll('.tab-content').forEach(tab => {
                    tab.classList.add('hidden');
                });
                
                // Reset all tab buttons
                document.querySelectorAll('.tab-btn').forEach(btn => {
                    btn.classList.remove('text-orange-500', 'border-b-2', 'border-orange-500');
                    btn.classList.add('text-gray-400');
                });
                
                // Show selected tab
                document.getElementById(tabName + '-tab').classList.remove('hidden');
                
                // Highlight selected tab button
                event.target.classList.remove('text-gray-400');
                event.target.classList.add('text-orange-500', 'border-b-2', 'border-orange-500');
                
                // Load tab-specific data
                if (tabName === 'blocks') loadBlocks();
                if (tabName === 'classrooms') loadClassrooms();
                if (tabName === 'courses') loadCourses();
                if (tabName === 'allocations') loadAllocations();
            }
            
            function toggleMapView(viewType) {
                const btn2d = document.getElementById('map2dBtn');
                const btn3d = document.getElementById('map3dBtn');
                
                if (viewType === '2d') {
                    btn2d.classList.remove('bg-gray-600');
                    btn2d.classList.add('bg-blue-600');
                    btn3d.classList.remove('bg-blue-600');
                    btn3d.classList.add('bg-gray-600');
                    alert('2D Map view activated');
                } else {
                    btn3d.classList.remove('bg-gray-600');
                    btn3d.classList.add('bg-blue-600');
                    btn2d.classList.remove('bg-blue-600');
                    btn2d.classList.add('bg-gray-600');
                    alert('3D Map view coming soon!');
                }
            }
            
            async function showBlockInfo(blockCode) {
                try {
                    const response = await fetch('/api/blocks');
                    const blocks = await response.json();
                    const block = blocks.find(b => b.code === blockCode);
                    
                    if (block) {
                        const panel = document.getElementById('blockInfoPanel');
                        const title = document.getElementById('blockInfoTitle');
                        const content = document.getElementById('blockInfoContent');
                        
                        title.textContent = `${block.name} (${block.code})`;
                        content.innerHTML = `
                            <div class="grid grid-cols-2 gap-4">
                                <div>
                                    <p class="text-sm text-gray-400">Total Classrooms</p>
                                    <p class="text-lg font-semibold">${block.total_classrooms}</p>
                                </div>
                                <div>
                                    <p class="text-sm text-gray-400">Total Capacity</p>
                                    <p class="text-lg font-semibold">${block.total_capacity}</p>
                                </div>
                            </div>
                            <div class="mt-3">
                                <p class="text-sm text-gray-400">Description</p>
                                <p class="text-sm">${block.description}</p>
                            </div>
                            <div class="mt-3 flex space-x-2">
                                <button onclick="viewBlockDetails('${block.code}')" class="bg-blue-600 hover:bg-blue-700 px-3 py-1 rounded text-sm">
                                    <i class="fas fa-eye mr-1"></i>View Details
                                </button>
                                <button onclick="editBlock(${block.id})" class="bg-green-600 hover:bg-green-700 px-3 py-1 rounded text-sm">
                                    <i class="fas fa-edit mr-1"></i>Edit
                                </button>
                            </div>
                        `;
                        
                        panel.classList.remove('hidden');
                    }
                } catch (error) {
                    console.error('Error loading block info:', error);
                }
            }
            
            function hideBlockInfo() {
                document.getElementById('blockInfoPanel').classList.add('hidden');
            }
            
            function viewBlockDetails(blockCode) {
                alert(`Viewing detailed information for ${blockCode} - Feature coming soon!`);
            }
            
            async function loadBlocks() {
                try {
                    const response = await fetch('/api/blocks');
                    const blocks = await response.json();
                    const blocksList = document.getElementById('blocksList');
                    
                    if (blocks.length === 0) {
                        blocksList.innerHTML = '<p class="text-gray-400 text-center">No blocks found</p>';
                    } else {
                        blocksList.innerHTML = blocks.map(block => `
                            <div class="flex justify-between items-center p-4 bg-gray-700 rounded-lg">
                                <div>
                                    <h4 class="font-semibold">${block.name} (${block.code})</h4>
                                    <p class="text-sm text-gray-400">Classrooms: ${block.total_classrooms} | Capacity: ${block.total_capacity}</p>
                                    <p class="text-sm text-gray-400">${block.description || 'No description'}</p>
                                </div>
                                <div class="flex space-x-2">
                                    <button onclick="editBlock(${block.id})" class="bg-blue-600 hover:bg-blue-700 px-3 py-1 rounded">
                                        <i class="fas fa-edit"></i>
                                    </button>
                                    <button onclick="deleteBlock(${block.id})" class="bg-red-600 hover:bg-red-700 px-3 py-1 rounded">
                                        <i class="fas fa-trash"></i>
                                    </button>
                                </div>
                            </div>
                        `).join('');
                    }
                } catch (error) {
                    console.error('Error loading blocks:', error);
                }
            }
            
            async function logout() {
                try {
                    const response = await fetch('/api/logout', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' }
                    });
                    if (response.ok) {
                        window.location.href = '/login';
                    }
                } catch (error) {
                    console.error('Logout error:', error);
                }
            }
            
            function addBlock() {
                alert('Add Block feature coming soon!');
            }
            
            function addClassroom() {
                alert('Add Classroom feature coming soon!');
            }
            
            function addCourse() {
                alert('Add Course feature coming soon!');
            }
            
            function addAllocation() {
                alert('Add Allocation feature coming soon!');
            }
            
            function editBlock(id) {
                alert('Edit Block feature coming soon!');
            }
            
            function deleteBlock(id) {
                alert('Delete Block feature coming soon!');
            }
            
            // Load data when page loads
            loadResourceStats();
            loadBlocks();
        </script>
    </body>
    </html>
    """
    
    # Simple template replacement for user info
    html_content = html_content.replace("{{ user.full_name }}", current_user.full_name)
    
    return HTMLResponse(content=html_content)

# Make-Up Classes & Remedial Module
@app.get("/make-up-classes", response_class=HTMLResponse)
async def make_up_classes_dashboard(request: Request):
    current_user = get_current_user(request)
    if not current_user:
        return RedirectResponse(url="/login", status_code=302)
    
    if current_user.role == "student":
        # Show student interface for attending make-up classes
        return templates.TemplateResponse("student-remedial.html", {"request": request, "user": current_user})
    elif current_user.role not in ["admin", "faculty"]:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # For faculty and admins, show the faculty dashboard
    return templates.TemplateResponse("faculty-remedial.html", {"request": request, "user": current_user})

# Food Stall API Endpoints
@app.get("/api/food-items", response_model=List[FoodItemResponse])
async def get_food_items(db: Session = Depends(get_db)):
    items = db.query(FoodItem).filter(FoodItem.is_available == True).all()
    return items

@app.post("/api/food-items", response_model=FoodItemResponse)
async def create_food_item(item: FoodItemCreate, request: Request, db: Session = Depends(get_db)):
    current_user = get_current_user(request)
    if not current_user or current_user.role not in ["vendor", "admin"]:
        raise HTTPException(status_code=403, detail="Access denied")
    
    db_item = FoodItem(**item.dict(), vendor_id=current_user.id)
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    return db_item

@app.get("/api/break-slots", response_model=List[BreakTimeSlotResponse])
async def get_break_slots(db: Session = Depends(get_db)):
    slots = db.query(BreakTimeSlot).filter(BreakTimeSlot.is_active == True).all()
    return slots

@app.post("/api/food-orders", response_model=FoodOrderResponse)
async def create_food_order(order: FoodOrderCreate, db: Session = Depends(get_db)):
    # Generate order number
    import random
    order_number = f"ORD{random.randint(1000, 9999)}"
    
    # Calculate total amount
    total_amount = 0
    order_items = []
    
    for item_data in order.items:
        food_item = db.query(FoodItem).filter(FoodItem.id == item_data.food_item_id).first()
        if not food_item:
            raise HTTPException(status_code=404, detail=f"Food item {item_data.food_item_id} not found")
        
        subtotal = food_item.price * item_data.quantity
        total_amount += subtotal
        
        order_items.append({
            "food_item_id": item_data.food_item_id,
            "quantity": item_data.quantity,
            "price_per_item": food_item.price,
            "subtotal": subtotal
        })
    
    # Create order
    db_order = FoodOrder(
        order_number=order_number,
        student_name=order.student_name,
        student_email=order.student_email,
        break_slot_id=order.break_slot_id,
        total_amount=total_amount,
        notes=order.notes
    )
    db.add(db_order)
    db.commit()
    db.refresh(db_order)
    
    # Create order items
    for item_data in order_items:
        db_order_item = OrderItem(order_id=db_order.id, **item_data)
        db.add(db_order_item)
    
    db.commit()
    return db_order

@app.get("/api/food-orders")
async def get_food_orders(request: Request, db: Session = Depends(get_db)):
    current_user = get_current_user(request)
    if not current_user or current_user.role not in ["vendor", "admin"]:
        raise HTTPException(status_code=403, detail="Access denied")
    
    orders = db.query(FoodOrder).order_by(FoodOrder.ordered_at.desc()).all()
    return orders

@app.get("/api/food-orders/stats")
async def get_food_stats(request: Request, db: Session = Depends(get_db)):
    current_user = get_current_user(request)
    if not current_user or current_user.role not in ["vendor", "admin"]:
        raise HTTPException(status_code=403, detail="Access denied")
    
    today = date.today()
    today_start = datetime.combine(today, datetime.min.time())
    today_end = datetime.combine(today, datetime.max.time())
    
    total_orders = db.query(FoodOrder).count()
    pending_orders = db.query(FoodOrder).filter(FoodOrder.status == "pending").count()
    completed_today = db.query(FoodOrder).filter(
        FoodOrder.status == "completed",
        FoodOrder.ordered_at >= today_start,
        FoodOrder.ordered_at <= today_end
    ).count()
    
    return {
        "total_orders": total_orders,
        "pending_orders": pending_orders,
        "completed_today": completed_today
    }

# Campus Resources API Endpoints
@app.get("/api/blocks", response_model=List[BlockResponse])
async def get_blocks(request: Request, db: Session = Depends(get_db)):
    current_user = get_current_user(request)
    if not current_user or current_user.role not in ["admin", "faculty"]:
        raise HTTPException(status_code=403, detail="Access denied")
    
    blocks = db.query(Block).filter(Block.is_active == True).all()
    return blocks

@app.post("/api/blocks", response_model=BlockResponse)
async def create_block(block: BlockCreate, request: Request, db: Session = Depends(get_db)):
    current_user = get_current_user(request)
    if not current_user or current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Access denied")
    
    db_block = Block(**block.dict())
    db.add(db_block)
    db.commit()
    db.refresh(db_block)
    return db_block

@app.get("/api/resource-stats", response_model=ResourceUtilizationResponse)
async def get_resource_stats(request: Request, db: Session = Depends(get_db)):
    current_user = get_current_user(request)
    if not current_user or current_user.role not in ["admin", "faculty"]:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # Calculate resource statistics
    total_blocks = db.query(Block).filter(Block.is_active == True).count()
    total_classrooms = db.query(Classroom).filter(Classroom.is_active == True).count()
    total_capacity = db.query(Classroom).filter(Classroom.is_active == True).with_entities(func.sum(Classroom.capacity)).scalar() or 0
    
    # Calculate utilized capacity (from course allocations)
    utilized_capacity = db.query(CourseAllocation).filter(CourseAllocation.is_active == True).with_entities(func.sum(CourseAllocation.student_count)).scalar() or 0
    
    capacity_utilization_percent = (utilized_capacity / total_capacity * 100) if total_capacity > 0 else 0
    
    # Faculty and course stats
    total_faculty = db.query(User).filter(User.role == "faculty", User.is_active == True).count()
    total_courses = db.query(Course).filter(Course.is_active == True).count()
    
    # Calculate average workload
    total_hours = db.query(CourseAllocation).filter(CourseAllocation.is_active == True).with_entities(func.sum(CourseAllocation.scheduled_hours)).scalar() or 0
    avg_workload = total_hours / total_faculty if total_faculty > 0 else 0
    
    return ResourceUtilizationResponse(
        total_blocks=total_blocks,
        total_classrooms=total_classrooms,
        total_capacity=total_capacity,
        utilized_capacity=utilized_capacity,
        capacity_utilization_percent=capacity_utilization_percent,
        total_faculty=total_faculty,
        total_courses=total_courses,
        avg_workload=avg_workload
    )

@app.get("/api/dashboard/stats")
async def get_dashboard_stats(db: Session = Depends(get_db)):
    # Only count students who have face images enrolled
    total_enrolled_students = db.query(Student).filter(Student.face_image_path.isnot(None)).count()
    
    today = date.today()
    today_start = datetime.combine(today, datetime.min.time())
    today_end = datetime.combine(today, datetime.max.time())
    
    present_today = db.query(Attendance).filter(
        Attendance.date >= today_start,
        Attendance.date <= today_end,
        Attendance.status == "Present"
    ).count()

    late_today = db.query(Attendance).filter(
        Attendance.date >= today_start,
        Attendance.date <= today_end,
        Attendance.status == "Late"
    ).count()
    
    marked_today = present_today + late_today
    # Only count absent for enrolled students
    absent_today = max(0, total_enrolled_students - marked_today)

    # Accuracy from real data: average confidence of today's system-marked records
    system_records = db.query(Attendance).filter(
        Attendance.date >= today_start,
        Attendance.date <= today_end,
        Attendance.marked_by == "system"
    ).all()
    if system_records:
        accuracy = round((sum(r.confidence for r in system_records if r.confidence is not None) / len(system_records)) * 100, 1)
    else:
        accuracy = 0.0
    
    return {
        "total_students": total_enrolled_students,
        "present_today": present_today,
        "absent_today": absent_today,
        "accuracy": accuracy
    }


@app.get("/api/reports/data")
async def get_reports_data(db: Session = Depends(get_db)):
    today = date.today()
    
    # Daily attendance for the past 7 days
    daily_data = []
    daily_labels = []
    for i in range(7):
        day = today - timedelta(days=i)
        day_start = datetime.combine(day, datetime.min.time())
        day_end = datetime.combine(day, datetime.max.time())
        
        present_count = db.query(Attendance).filter(
            Attendance.date >= day_start,
            Attendance.date <= day_end,
            Attendance.status == "Present"
        ).count()
        
        total_students = db.query(Student).count()
        percentage = (present_count / total_students * 100) if total_students > 0 else 0
        
        daily_data.insert(0, percentage)
        daily_labels.insert(0, day.strftime("%a"))
    
    # Weekly data for the past 4 weeks
    weekly_data = {"labels": [], "present": [], "absent": []}
    for i in range(4):
        week_start = today - timedelta(weeks=i+1)
        week_end = week_start + timedelta(days=6)
        week_start_dt = datetime.combine(week_start, datetime.min.time())
        week_end_dt = datetime.combine(week_end, datetime.max.time())
        
        present_count = db.query(Attendance).filter(
            Attendance.date >= week_start_dt,
            Attendance.date <= week_end_dt,
            Attendance.status == "Present"
        ).count()
        
        absent_count = db.query(Attendance).filter(
            Attendance.date >= week_start_dt,
            Attendance.date <= week_end_dt,
            Attendance.status == "Absent"
        ).count()
        
        weekly_data["labels"].insert(0, f"Week {4-i}")
        weekly_data["present"].insert(0, present_count)
        weekly_data["absent"].insert(0, absent_count)
    
    # Summary data
    present_count = db.query(Attendance).filter(Attendance.status == "Present").count()
    absent_count = db.query(Attendance).filter(Attendance.status == "Absent").count()
    late_count = db.query(Attendance).filter(Attendance.status == "Late").count()
    
    return {
        "daily": {
            "labels": daily_labels,
            "present": daily_data
        },
        "weekly": weekly_data,
        "summary": {
            "present": present_count,
            "absent": absent_count,
            "late": late_count
        }
    }

@app.post("/api/admin/reset")
async def reset_system(confirm: str = Form(...), db: Session = Depends(get_db)):
    if confirm != "RESET":
        raise HTTPException(status_code=400, detail="Invalid confirmation")

    try:
        # Clear DB tables
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)

        # Remove stored face images
        faces_dir = os.path.join("static", "faces")
        if os.path.isdir(faces_dir):
            for path in glob.glob(os.path.join(faces_dir, "*")):
                try:
                    if os.path.isdir(path):
                        shutil.rmtree(path)
                    else:
                        os.remove(path)
                except Exception:
                    pass

        # Reload known faces cache
        face_service.load_known_faces()

        return {"message": "System reset complete"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Reset failed: {str(e)}")

@app.get("/api/students")
async def get_students(db: Session = Depends(get_db)):
    students = db.query(Student).all()
    return [{"id": s.id, "name": s.name, "roll_number": s.roll_number, "email": s.email} for s in students]

@app.post("/api/students")
async def create_student(student: StudentCreate, db: Session = Depends(get_db)):
    db_student = Student(**student.dict())
    db.add(db_student)
    db.commit()
    db.refresh(db_student)
    return {"message": "Student created successfully", "student_id": db_student.id}

@app.post("/api/students/{student_id}/face")
async def upload_face_image(student_id: int, file: UploadFile = File(...), db: Session = Depends(get_db)):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    
    # Save uploaded image
    contents = await file.read()
    file_path = f"static/faces/{student_id}_{file.filename}"
    with open(file_path, "wb") as f:
        f.write(contents)
     
    # Process face and generate encoding (lightweight histogram)
    try:
        nparr = np.frombuffer(contents, np.uint8)
        image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if image is None:
            raise HTTPException(status_code=400, detail="Invalid image")
 
        faces = _detect_faces_bgr(image)
        face = _largest_face(faces)
        if not face:
            raise HTTPException(status_code=400, detail="No face detected in the image")
 
        hist = _face_histogram(image, face)
        student.face_encoding = json.dumps(hist.tolist())
        student.face_image_path = file_path
        db.commit()
         
        # Reload face recognition service
        face_service.load_known_faces()
        
        return {"message": "Face image uploaded and processed successfully"}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing face image: {str(e)}")

@app.post("/api/attendance/mark")
async def mark_attendance(file: UploadFile = File(...), db: Session = Depends(get_db)):
    contents = await file.read()
    recognition_results = face_service.recognize_face(contents)
    
    marked_attendance = []
    today = date.today()
    today_start = datetime.combine(today, datetime.min.time())
    today_end = datetime.combine(today, datetime.max.time())
    
    for result in recognition_results:
        if result["student_id"] and result["confidence"] > 0.6:
            # Check if already marked today
            existing = db.query(Attendance).filter(
                Attendance.student_id == result["student_id"],
                Attendance.date >= today_start,
                Attendance.date <= today_end
            ).first()
            
            if not existing:
                # Determine status based on time
                current_time = datetime.now()
                status = "Present" if current_time.hour < 10 else "Late"
                
                attendance = Attendance(
                    student_id=result["student_id"],
                    status=status,
                    confidence=result["confidence"],
                    marked_by="system"
                )
                db.add(attendance)
                db.commit()
                db.refresh(attendance)
                
                marked_attendance.append({
                    "student_id": result["student_id"],
                    "name": result["name"],
                    "status": status,
                    "confidence": result["confidence"],
                    "time": attendance.marked_at.strftime("%H:%M:%S")
                })
    
    return {"marked_attendance": marked_attendance}

@app.get("/api/attendance/today")
async def get_today_attendance(db: Session = Depends(get_db)):
    today = date.today()
    today_start = datetime.combine(today, datetime.min.time())
    today_end = datetime.combine(today, datetime.max.time())
    
    # Get all enrolled students (only those with face images)
    enrolled_students = db.query(Student).filter(Student.face_image_path.isnot(None)).all()
    
    attendance_records = db.query(Attendance).filter(
        Attendance.date >= today_start,
        Attendance.date <= today_end
    ).all()
    
    students_with_records = {record.student_id for record in attendance_records}
    
    result = []
    
    for record in attendance_records:
        student = db.query(Student).filter(Student.id == record.student_id).first()
        if student:
            result.append({
                "student_id": record.student_id,
                "name": student.name,
                "roll_number": student.roll_number,
                "photo_url": record.student.face_image_path or "/static/default-avatar.png",
                "time": record.marked_at.strftime("%H:%M:%S"),
                "status": record.status,
                "confidence": f"{(record.confidence * 100):.1f}%" if record.confidence else "N/A"
            })
    
    for student in enrolled_students:
        if student.id not in students_with_records:
            result.append({
                "student_id": student.id,
                "name": student.name,
                "roll_number": student.roll_number,
                "photo_url": student.face_image_path or "/static/default-avatar.png",
                "time": "--:--:--",
                "status": "Absent",
                "confidence": "N/A"
            })
    
    result.sort(key=lambda x: x["name"])
    
    return result

@app.post("/api/attendance/manual")
async def manual_attendance(student_id: int, status: str = Form(...), db: Session = Depends(get_db)):
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    
    today = date.today()
    today_start = datetime.combine(today, datetime.min.time())
    today_end = datetime.combine(today, datetime.max.time())
    
    # Check if already marked today
    existing = db.query(Attendance).filter(
        Attendance.student_id == student_id,
        Attendance.date >= today_start,
        Attendance.date <= today_end
    ).first()
    
    if existing:
        existing.status = status
        existing.marked_by = "faculty"
        existing.marked_at = datetime.utcnow()
        db.commit()
    else:
        attendance = Attendance(
            student_id=student_id,
            status=status,
            confidence=1.0,
            marked_by="faculty"
        )
        db.add(attendance)
        db.commit()
    
    return {"message": f"Attendance marked for {student.name}"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
