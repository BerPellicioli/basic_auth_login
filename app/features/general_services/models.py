from sqlmodel import SQLModel, Field

class AwsCloudfront(SQLModel, table=True):
    __tablename__ = 'aws_cloudfront'
    
    code: str = Field(primary_key=True, max_length=100)
    bucket_name: str = Field(max_length=100)