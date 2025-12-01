import os
from dotenv import load_dotenv
from langchain_community.utilities import SQLDatabase

load_dotenv()


def conectarBaseDatos():
    """
    Conecta a SQL Server usando el driver pymssql, que no requiere
    drivers ODBC a nivel de sistema.
    
    Variables de entorno requeridas:
    - UID / database_user
    - PASSWORD / database_password
    - SERVER / database_host
    - DATABASE / database_name
    - PORT (opcional)
    """
    print("Attempting to connect to the database using pymssql...")

    # Lee las credenciales del archivo .env
    user = os.getenv("UID") or os.getenv("database_user")
    password = os.getenv("PASSWORD") or os.getenv("database_password")
    server = os.getenv("SERVER") or os.getenv("database_host")
    database = os.getenv("DATABASE") or os.getenv("database_name")
    port = os.getenv("PORT")

    # Valida que las credenciales esenciales estén presentes
    if not (user and password and server and database):
        raise ValueError(
            "Faltan credenciales en el archivo .env. "
            "Asegúrate de definir UID, PASSWORD, SERVER, y DATABASE."
        )

    # Construye el host con el puerto si se especifica
    host = f"{server}:{port}" if port else server

    # Construye la URI de conexión para mssql+pymssql
    # Este es el único método que se usará.
    uri = f"mssql+pymssql://{user}:{password}@{host}/{database}"
    
    try:
        # Crea la instancia de la base de datos
        db = SQLDatabase.from_uri(uri)
        # Fuerza una conexión real para validar las credenciales y la conectividad
        db.run("SELECT 1")
        print("✓ Connection successful via pymssql.")
        return db
    except Exception as e:
        print(f"✗ Failed to connect using pymssql. Error: {e}")
        # Lanza una excepción más clara para el usuario
        raise RuntimeError(
            "No se pudo conectar a la base de datos con pymssql. "
            "Verifica tus credenciales, la red, y que el servidor SQL esté accesible. "
            f"Detalles del error: {e}"
        )