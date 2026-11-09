from pydantic import BaseModel,Field,EmailStr,ConfigDict
import uuid
import datetime
class UserCreate(BaseModel):
    username:str = Field(min_length=3,max_length=50)
    email: EmailStr 
    password:str=Field(min_length=8)
    
class UserResponse(BaseModel):
    id: uuid.UUID
    username: str
    email: EmailStr
    created_at: datetime.datetime
    model_config=ConfigDict(from_attributes=True)
    
class UserLogin(BaseModel):
    email: EmailStr
    password: str=Field(min_length=8)
    
    
class TokenResponse(BaseModel):
    access_token: str
    token_type: str
