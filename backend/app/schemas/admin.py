'''
An administrator will be able to:
1. View all registered users.
2. Change a user's role.
3. Activate or deactivate a user account.

Literal
-It restricts role updates to the three roles supported by CivicBridge. A user cannot accidentally receive an unsupported role.
'''


from pydantic import BaseModel, Field
from typing import Literal

class UserRoleUpdate(BaseModel):
    role: Literal["citizen", "officer", "admin"]

class UserStatusUpdate(BaseModel):
    is_active: bool


class DepartmentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=2000)


class DepartmentUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=2000)


class DepartmentAssignment(BaseModel):
    department_id: int | None


class DocumentRejection(BaseModel):
    reason: str = Field(min_length=3, max_length=2000)
