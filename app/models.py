from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import date, datetime
from decimal import Decimal


# Organization Models
class OrganizationBase(BaseModel):
    name: str
    description: Optional[str] = None
    founded_year: Optional[int] = None
    industry: Optional[str] = None
    location: Optional[str] = None
    website: Optional[str] = None


class OrganizationCreate(OrganizationBase):
    pass


class OrganizationUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    founded_year: Optional[int] = None
    industry: Optional[str] = None
    location: Optional[str] = None
    website: Optional[str] = None


class OrganizationResponse(OrganizationBase):
    id: int
    created_at: datetime
    updated_at: datetime


# Department Models
class DepartmentBase(BaseModel):
    name: str
    description: Optional[str] = None
    organization_id: int
    manager_id: Optional[int] = None  # Now optional
    budget: Optional[float] = None


class DepartmentCreate(BaseModel):
    name: str
    description: Optional[str] = None
    organization_id: int
    # manager_id removed from create - can be set later
    budget: Optional[float] = None


class DepartmentUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    manager_id: Optional[int] = None
    budget: Optional[float] = None


class DepartmentResponse(DepartmentBase):
    id: int
    created_at: datetime
    updated_at: datetime


# Employee Models
class EmployeeBase(BaseModel):
    # employee_id removed - will be auto-generated
    first_name: str
    last_name: str
    email: EmailStr
    phone: Optional[str] = None
    position: Optional[str] = None
    department_id: Optional[int] = None
    organization_id: int
    salary: Optional[float] = None
    hire_date: Optional[str] = None
    status: str = "active"


class EmployeeCreate(EmployeeBase):
    pass  # employee_id will be auto-generated


class EmployeeUpdate(BaseModel):
    # employee_id can still be updated if needed
    employee_id: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    position: Optional[str] = None
    department_id: Optional[int] = None
    salary: Optional[Decimal] = None
    hire_date: Optional[date] = None
    status: Optional[str] = None


class EmployeeResponse(EmployeeBase):
    id: int
    employee_id: str  # Include in response
    created_at: datetime
    updated_at: datetime


# Response Models with relationships
class EmployeeWithDepartment(EmployeeResponse):
    department_name: Optional[str] = None


class DepartmentWithEmployees(DepartmentResponse):
    employee_count: int = 0
    employees: List[EmployeeResponse] = []


class OrganizationWithStats(OrganizationResponse):
    total_employees: int = 0
    total_departments: int = 0
    departments: List[DepartmentResponse] = []
