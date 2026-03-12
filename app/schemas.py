from pydantic import BaseModel

class Pagination(BaseModel):
    page: int
    page_size: int
    total_pages: int
    total_records: int

class GenericPostOutput(BaseModel):
    detail: str

class GenericPatchOutput(BaseModel):
    detail: str

class GenericDeleteOutput(BaseModel):
    detail: str

class AuthenticatedUser(BaseModel):
    uuid: str
    master: bool
    admin: bool
    online: bool
