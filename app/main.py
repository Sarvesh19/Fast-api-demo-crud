from fastapi import FastAPI, HTTPException, Query, Path
from typing import List, Optional
from app.models import *
from app.database import supabase_client
from app.config import settings
import uuid
from datetime import datetime


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="A comprehensive Employee Organization Management API with Supabase backend"
)


def generate_employee_id(organization_id: int) -> str:
    """Generate a unique employee ID"""
    # Get organization prefix (first 3 letters of org name or use ORG)
    try:
        org_result = supabase_client.table("organizations").select("name").eq("id", organization_id).execute()
        if org_result.data:
            org_name = org_result.data[0]["name"]
            prefix = org_name[:3].upper().replace(" ", "")
        else:
            prefix = "ORG"
    except:
        prefix = "ORG"
    
    # Get current count of employees in organization
    try:
        count_result = supabase_client.table("employees").select("id").eq("organization_id", organization_id).execute()
        count = len(count_result.data) + 1
    except:
        count = 1
    
    return f"{prefix}{count:04d}"


# Root endpoint
@app.get("/")
async def root():
    """Welcome endpoint with API information"""
    return {
        "message": "Employee Organization API",
        "version": settings.VERSION,
        "docs": "/docs",
        "endpoints": {
            "organizations": "/organizations",
            "departments": "/departments", 
            "employees": "/employees"
        }
    }


# ORGANIZATION ENDPOINTS
@app.post("/organizations/", response_model=OrganizationResponse)
async def create_organization(organization: OrganizationCreate):
    """Create a new organization"""
    try:
        result = supabase_client.table("organizations").insert(organization.dict()).execute()
        if result.data:
            return OrganizationResponse(**result.data[0])
        raise HTTPException(status_code=400, detail="Failed to create organization")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


@app.get("/organizations/", response_model=List[OrganizationResponse])
async def get_organizations(skip: int = Query(0, ge=0), limit: int = Query(10, le=100)):
    """Get all organizations with pagination"""
    try:
        result = supabase_client.table("organizations").select("*").range(skip, skip + limit - 1).execute()
        return [OrganizationResponse(**org) for org in result.data]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


@app.get("/organizations/{org_id}", response_model=OrganizationWithStats)
async def get_organization(org_id: int = Path(..., gt=0)):
    """Get a specific organization with statistics"""
    try:
        # Get organization
        org_result = supabase_client.table("organizations").select("*").eq("id", org_id).execute()
        if not org_result.data:
            raise HTTPException(status_code=404, detail="Organization not found")
        
        org = org_result.data[0]
        
        # Get departments count and list
        dept_result = supabase_client.table("departments").select("*").eq("organization_id", org_id).execute()
        departments = [DepartmentResponse(**dept) for dept in dept_result.data]
        
        # Get employee count
        emp_result = supabase_client.table("employees").select("id").eq("organization_id", org_id).execute()
        
        return OrganizationWithStats(
            **org,
            total_employees=len(emp_result.data),
            total_departments=len(departments),
            departments=departments
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


@app.put("/organizations/{org_id}", response_model=OrganizationResponse)
async def update_organization(org_id: int, organization: OrganizationUpdate):
    """Update an organization"""
    try:
        # Check if organization exists
        existing = supabase_client.table("organizations").select("id").eq("id", org_id).execute()
        if not existing.data:
            raise HTTPException(status_code=404, detail="Organization not found")
        
        # Update organization
        update_data = {k: v for k, v in organization.dict().items() if v is not None}
        if not update_data:
            raise HTTPException(status_code=400, detail="No valid fields to update")
            
        result = supabase_client.table("organizations").update(update_data).eq("id", org_id).execute()
        return OrganizationResponse(**result.data[0])
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


@app.delete("/organizations/{org_id}")
async def delete_organization(org_id: int):
    """Delete an organization (cascades to departments and employees)"""
    try:
        # Check if organization exists
        existing = supabase_client.table("organizations").select("id").eq("id", org_id).execute()
        if not existing.data:
            raise HTTPException(status_code=404, detail="Organization not found")
        
        # Delete organization (cascades automatically)
        supabase_client.table("organizations").delete().eq("id", org_id).execute()
        return {"message": f"Organization {org_id} deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


# DEPARTMENT ENDPOINTS
@app.post("/departments/", response_model=DepartmentResponse)
async def create_department(department: DepartmentCreate):
    """Create a new department"""
    try:
        # Verify organization exists
        org_check = supabase_client.table("organizations").select("id").eq("id", department.organization_id).execute()
        if not org_check.data:
            raise HTTPException(status_code=400, detail="Organization not found")
        
        # Create department data with optional manager_id as None
        dept_data = department.dict()
        dept_data["manager_id"] = None  # Set to None initially
        
        result = supabase_client.table("departments").insert(dept_data).execute()
        return DepartmentResponse(**result.data[0])
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


@app.get("/departments/", response_model=List[DepartmentResponse])
async def get_departments(
    organization_id: Optional[int] = Query(None),
    skip: int = Query(0, ge=0), 
    limit: int = Query(10, le=100)
):
    """Get all departments, optionally filtered by organization"""
    try:
        query = supabase_client.table("departments").select("*")
        
        if organization_id:
            query = query.eq("organization_id", organization_id)
            
        result = query.range(skip, skip + limit - 1).execute()
        return [DepartmentResponse(**dept) for dept in result.data]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


@app.get("/departments/{dept_id}", response_model=DepartmentWithEmployees)
async def get_department(dept_id: int):
    """Get a specific department with its employees"""
    try:
        # Get department
        dept_result = supabase_client.table("departments").select("*").eq("id", dept_id).execute()
        if not dept_result.data:
            raise HTTPException(status_code=404, detail="Department not found")
        
        dept = dept_result.data[0]
        
        # Get employees in this department
        emp_result = supabase_client.table("employees").select("*").eq("department_id", dept_id).execute()
        employees = [EmployeeResponse(**emp) for emp in emp_result.data]
        
        return DepartmentWithEmployees(
            **dept,
            employee_count=len(employees),
            employees=employees
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


@app.put("/departments/{dept_id}", response_model=DepartmentResponse)
async def update_department(dept_id: int, department: DepartmentUpdate):
    """Update a department"""
    try:
        # Check if department exists
        existing = supabase_client.table("departments").select("id").eq("id", dept_id).execute()
        if not existing.data:
            raise HTTPException(status_code=404, detail="Department not found")
        
        # Verify manager exists if provided
        if department.manager_id:
            mgr_check = supabase_client.table("employees").select("id").eq("id", department.manager_id).execute()
            if not mgr_check.data:
                raise HTTPException(status_code=400, detail="Manager not found")
        
        update_data = {k: v for k, v in department.dict().items() if v is not None}
        if not update_data:
            raise HTTPException(status_code=400, detail="No valid fields to update")
            
        result = supabase_client.table("departments").update(update_data).eq("id", dept_id).execute()
        return DepartmentResponse(**result.data[0])
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


@app.delete("/departments/{dept_id}")
async def delete_department(dept_id: int):
    """Delete a department"""
    try:
        # Check if department exists
        existing = supabase_client.table("departments").select("id").eq("id", dept_id).execute()
        if not existing.data:
            raise HTTPException(status_code=404, detail="Department not found")
        
        supabase_client.table("departments").delete().eq("id", dept_id).execute()
        return {"message": f"Department {dept_id} deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


# EMPLOYEE ENDPOINTS
@app.post("/employees/", response_model=EmployeeResponse)
async def create_employee(employee: EmployeeCreate):
    """Create a new employee with auto-generated employee ID"""
    try:
        # Verify organization exists
        org_check = supabase_client.table("organizations").select("id").eq("id", employee.organization_id).execute()
        if not org_check.data:
            raise HTTPException(status_code=400, detail="Organization not found")
        
        # Verify department exists if provided
        if employee.department_id:
            dept_check = supabase_client.table("departments").select("id").eq("id", employee.department_id).execute()
            if not dept_check.data:
                raise HTTPException(status_code=400, detail="Department not found")
        
        # Generate employee ID
        employee_id = generate_employee_id(employee.organization_id)
        
        # Create employee data with generated ID
        employee_data = employee.dict()
        employee_data["employee_id"] = employee_id
        
        result = supabase_client.table("employees").insert(employee_data).execute()
        return EmployeeResponse(**result.data[0])
    except HTTPException:
        raise
    except Exception as e:
        if "duplicate key" in str(e).lower():
            # If employee_id collision, try with a UUID suffix
            try:
                employee_data["employee_id"] = f"{employee_id}_{str(uuid.uuid4())[:4].upper()}"
                result = supabase_client.table("employees").insert(employee_data).execute()
                return EmployeeResponse(**result.data[0])
            except:
                raise HTTPException(status_code=400, detail="Unable to generate unique employee ID")
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


@app.get("/employees/", response_model=List[EmployeeWithDepartment])
async def get_employees(
    organization_id: Optional[int] = Query(None),
    department_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(10, le=100)
):
    """Get all employees with filters"""
    try:
        # Build query with joins
        query = supabase_client.table("employees").select("""
            *,
            departments(name)
        """)
        
        if organization_id:
            query = query.eq("organization_id", organization_id)
        if department_id:
            query = query.eq("department_id", department_id)
        if status:
            query = query.eq("status", status)
            
        result = query.range(skip, skip + limit - 1).execute()
        
        employees = []
        for emp in result.data:
            emp_data = {k: v for k, v in emp.items() if k != 'departments'}
            dept_name = emp.get('departments', {}).get('name') if emp.get('departments') else None
            
            employees.append(EmployeeWithDepartment(
                **emp_data,
                department_name=dept_name
            ))
        
        return employees
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


@app.get("/employees/{emp_id}", response_model=EmployeeWithDepartment)
async def get_employee(emp_id: int):
    """Get a specific employee"""
    try:
        result = supabase_client.table("employees").select("""
            *,
            departments(name)
        """).eq("id", emp_id).execute()
        
        if not result.data:
            raise HTTPException(status_code=404, detail="Employee not found")
        
        emp = result.data[0]
        emp_data = {k: v for k, v in emp.items() if k != 'departments'}
        dept_name = emp.get('departments', {}).get('name') if emp.get('departments') else None
        
        return EmployeeWithDepartment(
            **emp_data,
            department_name=dept_name
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


@app.put("/employees/{emp_id}", response_model=EmployeeResponse)
async def update_employee(emp_id: int, employee: EmployeeUpdate):
    """Update an employee"""
    try:
        # Check if employee exists
        existing = supabase_client.table("employees").select("id").eq("id", emp_id).execute()
        if not existing.data:
            raise HTTPException(status_code=404, detail="Employee not found")
        
        # Verify department exists if provided
        if employee.department_id:
            dept_check = supabase_client.table("departments").select("id").eq("id", employee.department_id).execute()
            if not dept_check.data:
                raise HTTPException(status_code=400, detail="Department not found")
        
        update_data = {k: v for k, v in employee.dict().items() if v is not None}
        if not update_data:
            raise HTTPException(status_code=400, detail="No valid fields to update")
            
        result = supabase_client.table("employees").update(update_data).eq("id", emp_id).execute()
        return EmployeeResponse(**result.data[0])
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


@app.delete("/employees/{emp_id}")
async def delete_employee(emp_id: int):
    """Delete an employee"""
    try:
        # Check if employee exists
        existing = supabase_client.table("employees").select("id").eq("id", emp_id).execute()
        if not existing.data:
            raise HTTPException(status_code=404, detail="Employee not found")
        
        supabase_client.table("employees").delete().eq("id", emp_id).execute()
        return {"message": f"Employee {emp_id} deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


# BULK OPERATIONS
@app.post("/employees/bulk/", response_model=List[EmployeeResponse])
async def create_bulk_employees(employees: List[EmployeeCreate]):
    """Create multiple employees at once with auto-generated IDs"""
    try:
        if len(employees) > 50:
            raise HTTPException(status_code=400, detail="Maximum 50 employees per bulk operation")
        
        created_employees = []
        
        for emp in employees:
            # Generate unique employee ID for each
            employee_id = generate_employee_id(emp.organization_id)
            employee_data = emp.dict()
            employee_data["employee_id"] = employee_id
            
            try:
                result = supabase_client.table("employees").insert(employee_data).execute()
                created_employees.extend(result.data)
            except Exception as e:
                if "duplicate key" in str(e).lower():
                    # Try with UUID suffix
                    employee_data["employee_id"] = f"{employee_id}_{str(uuid.uuid4())[:4].upper()}"
                    result = supabase_client.table("employees").insert(employee_data).execute()
                    created_employees.extend(result.data)
                else:
                    raise
        
        return [EmployeeResponse(**emp) for emp in created_employees]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


# SEARCH ENDPOINTS
@app.get("/search/employees/", response_model=List[EmployeeWithDepartment])
async def search_employees(
    q: str = Query(..., min_length=2, description="Search query"),
    limit: int = Query(10, le=50)
):
    """Search employees by name, email, or employee ID"""
    try:
        # Search in multiple fields using ilike (case-insensitive)
        result = supabase_client.table("employees").select("""
            *,
            departments(name)
        """).or_(f"first_name.ilike.%{q}%,last_name.ilike.%{q}%,email.ilike.%{q}%,employee_id.ilike.%{q}%").limit(limit).execute()
        
        employees = []
        for emp in result.data:
            emp_data = {k: v for k, v in emp.items() if k != 'departments'}
            dept_name = emp.get('departments', {}).get('name') if emp.get('departments') else None
            
            employees.append(EmployeeWithDepartment(
                **emp_data,
                department_name=dept_name
            ))
        
        return employees
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
