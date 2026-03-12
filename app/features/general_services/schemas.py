from pydantic import BaseModel, EmailStr
from typing import List, Optional

class AttachmentsList(BaseModel):
    filename: str
    content: str
    mime_type: str
    subtype: str

class AwsCreateEmail(BaseModel):
    to_addresses: List[EmailStr]
    from_address: Optional[EmailStr] = None
    cc_addresses: Optional[List[EmailStr]] = None
    attachments: Optional[List[AttachmentsList]] = None 