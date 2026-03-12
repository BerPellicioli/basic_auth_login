import boto3
import os
import re
import smtplib
from urllib.parse import urlparse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select
from email.message import EmailMessage
from base64 import b64decode

from .models import AwsCloudfront
from .schemas import AwsCreateEmail

from app.core.config import settings

CONTENT_TYPES: dict[str, str] = {
    '.bin': 'binary/octet-stream',
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.gif': 'image/gif',
    '.pdf': 'application/pdf',
    '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    '.xls': 'application/vnd.ms-excel',
    '.csv': 'text/csv',
    '.log': 'text/plain',
    '.mp4': 'video/mp4',
    '.webm': 'video/webm',
}


class AWSService():
    def create_client(self, service_name):
        return boto3.client(service_name, aws_access_key_id=settings.AWS_ACCESS_KEY_ID, aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,region_name=settings.AWS_DEFAULT_REGION)

class S3Service(AWSService):
    def __init__(self):
        super().__init__()
        self.client = self.create_client('s3')

    async def upload_file(self, bucket_name, folder_name, file_name, file, content_type: str = None, file_extension: str = None, session: AsyncSession = None):
        # Pego a extensão do arquivo
        if not file_extension:
            file_extension = os.path.splitext(file.name)[1].lower()
        if file_extension not in CONTENT_TYPES:
            raise ValueError(f"Extensão '{file_extension}' não suportada.")

        # Determina o content type dinamicamente, se não foi passado
        if not content_type:
            content_type = CONTENT_TYPES.get(file_extension, 'binary/octet-stream')

        # Define o nome do arquivo
        filename = f"{file_name}{file_extension}"

        # Caso exista sessão de banco, pego o Cloudfront do bucket
        aws_link = f'{bucket_name}.s3.{settings.AWS_DEFAULT_REGION}.amazonaws.com'
        if session:
            query_cloudfront = select(AwsCloudfront).where(AwsCloudfront.bucket_name == bucket_name)
            query_cloudfront_result = await session.execute(query_cloudfront)
            cloudfront = query_cloudfront_result.scalars().one_or_none()
            aws_link = f'{cloudfront.code}.cloudfront.net' if cloudfront else f'{bucket_name}.s3.{settings.AWS_DEFAULT_REGION}.amazonaws.com'

        # Padronizo o nome da pasta
        if folder_name:
            sanitized_folder_name = re.sub(r'[^\w/-]+', '', folder_name).replace(' ', '')
            file_key = f"{sanitized_folder_name}/{filename}"
        else:
            file_key = f"{filename}"

        # Envia o arquivo para o S3
        file.file.seek(0)
        self.client.upload_fileobj(file.file, bucket_name, file_key, ExtraArgs={'ContentType': content_type})

        # Retorne o caminho do arquivo no S3
        return f"https://{aws_link}/{file_key}"

    async def delete_file(self, url: str, bucket_name: str = None, session: AsyncSession = None):
        parsed_url = urlparse(url)
        path = parsed_url.path.lstrip('/')

        # Se o bucket não foi passado explicitamente, tenta extrair da URL. Importante passar o bucket se a url for cloudfront
        if not bucket_name:
            try:
                cloud_front = parsed_url.netloc.split(".")[0]
                if session:
                    query_cloudfront = select(AwsCloudfront).where(AwsCloudfront.code == cloud_front)
                    query_cloudfront_result = await session.execute(query_cloudfront)
                    cloudfront: AwsCloudfront = query_cloudfront_result.scalars().one_or_none()
                    bucket_name = cloudfront.bucket_name
                else:
                    raise
            except:
                raise ValueError("Bucket não pôde ser determinado a partir da URL. Por favor, forneça o 'bucket_name' explicitamente.")

        try:
            self.client.delete_object(Bucket=bucket_name, Key=path)
            return {'status': 'success','message': f'Objeto {path} deletado com sucesso do bucket {bucket_name}'}
        except Exception as e:
            return {'status': 'error', 'message': str(e)}

class WorkMailService:
    def __init__(self, smtp_host: str = settings.SMTP_HOST, smtp_port: int = settings.SMTP_PORT, username: str = settings.SMTP_USERNAME, password: str = settings.SMTP_PASSWORD):
        self.smtp_host = smtp_host
        self.smtp_port = smtp_port
        self.username = username
        self.password = password

    def send_email(self, subject: str, body: str, data: AwsCreateEmail) -> dict:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.SMTP_USERNAME
        msg["To"] = ", ".join(data.to_addresses or [])

        if data.cc_addresses:
            msg["Cc"] = ", ".join(data.cc_addresses)

        msg.set_content("Este e-mail requer visualização em HTML.")
        msg.add_alternative(body, subtype="html")

        if data.attachments:
            for file in data.attachments:
                msg.add_attachment(
                    b64decode(file.content),
                    maintype=file.mime_type or "application",
                    subtype=file.subtype or "octet-stream",
                    filename=file.filename
                )

        try:
            with smtplib.SMTP_SSL(self.smtp_host, self.smtp_port) as server:
                server.login(self.username, self.password)
                server.send_message(msg)
            return {"status": "success", "message": "E-mail enviado com sucesso", "code": 201}
        except Exception as e:
            return {"status": "error", "message": f"Erro ao enviar e-mail: {str(e)}", "code": 500}