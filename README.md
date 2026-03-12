# Criar a env
> python3 -m venv venv

# Ativar a env
> source venv/bin/activate

# Instalar as bibliotecas
> pip install -r requirements.txt

# Copiar a env de exemplo e atribuir os valores próprios (após isso, .env.example pode ser apagada)
> cp .env.example .env

# Rodar o projeto
> Configurar docker-compose.yml com o nome do container

> docker compose -f docker-compose.yml up --build

## Tecnologias ##
- FastAPI
- SQLModel
- MySQL
- JWT Authentication
- Docker
- AWS integrations