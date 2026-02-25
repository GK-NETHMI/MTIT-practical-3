from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from pydantic import BaseModel
from typing import Any
from jose import JWTError, jwt
from datetime import datetime, timedelta
import httpx
import time

app = FastAPI(title="API Gateway", version="1.0.0")

# ======================================================
# ACTIVITY 3 — REQUEST LOGGING MIDDLEWARE
# ======================================================

@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()

    print("\n--- Incoming Request ---")
    print(f"Method: {request.method}")
    print(f"Path: {request.url.path}")

    response = await call_next(request)

    process_time = time.time() - start_time

    print(f"Status Code: {response.status_code}")
    print(f"Completed in: {process_time:.4f} seconds")
    print("------------------------\n")

    return response


# ======================================================
# ACTIVITY 4 — GLOBAL ERROR HANDLING
# ======================================================

@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": "HTTP Error",
            "message": exc.detail,
            "status_code": exc.status_code
        }
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "error": "Validation Error",
            "message": exc.errors(),
            "status_code": 422
        }
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal Server Error",
            "message": str(exc),
            "status_code": 500
        }
    )


# ======================================================
# CONFIGURATION
# ======================================================

SECRET_KEY = "mysecretkey"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

security = HTTPBearer()

SERVICES = {
    "student": "http://localhost:8001",
    "course": "http://localhost:8002"
}


# ======================================================
# MODELS
# ======================================================

class LoginRequest(BaseModel):
    username: str
    password: str


class StudentCreate(BaseModel):
    name: str
    age: int
    email: str
    course: str


class StudentUpdate(BaseModel):
    name: str | None = None
    age: int | None = None


class CourseCreate(BaseModel):
    title: str
    description: str


class CourseUpdate(BaseModel):
    title: str | None = None
    description: str | None = None


# ======================================================
# JWT FUNCTIONS
# ======================================================

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload["sub"]
    except JWTError:
        raise HTTPException(
            status_code=403,
            detail="Invalid or expired JWT token"
        )


# ======================================================
# LOGIN ROUTE
# ======================================================

@app.post("/login")
def login(request: LoginRequest):
    if request.username != "admin" or request.password != "password":
        raise HTTPException(status_code=401, detail="Invalid credentials")

    access_token = create_access_token(data={"sub": request.username})
    return {
        "access_token": access_token,
        "token_type": "bearer"
    }


# ======================================================
# FORWARD FUNCTION
# ======================================================

async def forward_request(service: str, path: str, method: str, **kwargs) -> Any:
    if service not in SERVICES:
        raise HTTPException(status_code=404, detail="Service not found")

    url = f"{SERVICES[service]}{path}"

    async with httpx.AsyncClient() as client:
        response = await client.request(method, url, **kwargs)

        try:
            content = response.json()
        except:
            content = response.text

        return JSONResponse(
            content=content,
            status_code=response.status_code
        )


# ======================================================
# STUDENT ROUTES
# ======================================================

@app.get("/gateway/students")
async def get_students(user: str = Depends(verify_token)):
    return await forward_request("student", "/api/students", "GET")


@app.post("/gateway/students")
async def create_student(student: StudentCreate, user: str = Depends(verify_token)):
    return await forward_request(
        "student",
        "/api/students",
        "POST",
        json=student.dict()
    )


@app.put("/gateway/students/{student_id}")
async def update_student(student_id: int, student: StudentUpdate, user: str = Depends(verify_token)):
    return await forward_request(
        "student",
        f"/api/students/{student_id}",
        "PUT",
        json=student.dict(exclude_none=True)
    )


@app.delete("/gateway/students/{student_id}")
async def delete_student(student_id: int, user: str = Depends(verify_token)):
    return await forward_request(
        "student",
        f"/api/students/{student_id}",
        "DELETE"
    )


# ======================================================
# COURSE ROUTES
# ======================================================

@app.get("/gateway/courses")
async def get_courses(user: str = Depends(verify_token)):
    return await forward_request("course", "/api/courses", "GET")


@app.post("/gateway/courses")
async def create_course(course: CourseCreate, user: str = Depends(verify_token)):
    return await forward_request(
        "course",
        "/api/courses",
        "POST",
        json=course.dict()
    )


@app.put("/gateway/courses/{course_id}")
async def update_course(course_id: int, course: CourseUpdate, user: str = Depends(verify_token)):
    return await forward_request(
        "course",
        f"/api/courses/{course_id}",
        "PUT",
        json=course.dict(exclude_none=True)
    )


@app.delete("/gateway/courses/{course_id}")
async def delete_course(course_id: int, user: str = Depends(verify_token)):
    return await forward_request(
        "course",
        f"/api/courses/{course_id}",
        "DELETE"
    )