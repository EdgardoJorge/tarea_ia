# 🍽️ Asistente de Base de Datos Vectorial con Google GenAI

Un asistente inteligente para restaurantes que utiliza **búsqueda vectorial semántica** con Google GenAI para responder preguntas sobre la base de datos de forma natural.

## ✨ Características Principales

### 🔍 **Búsqueda Vectorial Semántica**
- **Recomendaciones de Menú**: Busca productos por significado, no solo por nombre
- **Búsqueda de Empleados**: Encuentra empleados por competencia
- **Análisis de Pedidos**: Comprende patrones de venta

### 🤖 **IA Integrada**
- Usa Google GenAI (Gemini 2.5 Flash)
- Genera consultas SQL automáticamente
- Responde en lenguaje natural y conversacional

### 📊 **Tres Tipos de Operaciones**
1. **LECTURA**: Consultas SELECT, búsquedas, conteos
2. **CREACIÓN**: INSERT, UPDATE, DELETE
3. **CONVERSACIONAL**: Respuestas generales

### 💾 **Base de Datos Automática**
- Estructura de restaurante (Mesas, Productos, Pedidos, etc.)
- Datos de ejemplo incluidos
- SQL Server compatible

---

## 🚀 Instalación

### Requisitos Previos
- Python 3.8+
- SQL Server accesible
- API Key de Google GenAI

### Pasos de Instalación

1. **Clonar repositorio**
```bash
git clone <tu-repo>
cd tarea_ia
```

2. **Crear entorno virtual**
```bash
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # Linux/Mac
```

3. **Instalar dependencias**
```bash
pip install streamlit google-genai langchain-community python-dotenv
```

4. **Configurar variables de entorno** (crear archivo `.env`)
```env
api_google_key=tu_api_key_aqui

# SQL Server
UID=tu_usuario
PASSWORD=tu_contraseña
SERVER=tu_servidor_sql
DATABASE=tu_base_datos
PORT=1433  # Opcional
```

5. **Ejecutar la aplicación**
```bash
streamlit run main.py
```

---

## 📖 Uso

### Interfaz Principal

La aplicación tiene un **sidebar** con opciones:

```
🍽️ Opciones Especiales
├─ Consulta General (default)
├─ Recomendaciones de Menú
├─ Búsqueda de Empleados
└─ Análisis de Pedidos
```

### Ejemplos por Modo

#### 1. **Recomendaciones de Menú**
```
Usuario: "¿Qué tienes de comida marina?"
IA: Busca semánticamente productos relacionados con mariscos
Resultado: Ceviche, Anticuchos de mariscos, etc.
```

#### 2. **Búsqueda de Empleados**
```
Usuario: "¿Quién es buen cocinero?"
IA: Analiza rol y experiencia
Resultado: Identifica cocineros disponibles
```

#### 3. **Análisis de Pedidos**
```
Usuario: "¿Cuál fue el pedido más caro?"
IA: Interpreta la métrica
SQL: SELECT TOP 1 * FROM Pedidos ORDER BY Total DESC
Resultado: Muestra el pedido de mayor valor
```

---

## 🏗️ Estructura de la Base de Datos

```sql
Categorias          -- Tipos de productos
├─ Entradas, Sopas, Platos de Fondo, etc.

Productos           -- Menú del restaurante
├─ Nombre, Precio, Descripción
├─ FK: IdCategoria

Mesas               -- Mesas disponibles
├─ NumeroMesa, Capacidad, Estado

Empleados           -- Personal
├─ Nombre, Rol

Pedidos             -- Órdenes
├─ IdMesa, IdEmpleado, Estado, Total
├─ FK: IdMesa, IdEmpleado

DetallePedidos      -- Líneas de pedido
├─ IdPedido, IdProducto, Cantidad, Precio
├─ FK: IdPedido, IdProducto
```

### Datos de Ejemplo

**10 Categorías** de productos
**10 Mesas** con diferentes capacidades
**10 Empleados** con diferentes roles
**10 Productos** con precios variados
**10 Pedidos** con estados diversos

---

## 🔧 Cómo Funciona

### 1️⃣ **Conexión a BD**
```python
from connection import conectarBaseDatos
db = conectarBaseDatos()
```
- Lee credenciales del `.env`
- Crea tablas automáticamente
- Inserta datos de ejemplo

### 2️⃣ **Almacén Vectorial**
```python
# Se crea UNA SOLA VEZ por sesión
store = client.file_search_stores.create()
```
- Indexa el esquema de la BD
- Permite búsqueda semántica
- Persiste durante toda la sesión

### 3️⃣ **Clasificación de Pregunta**
```
Entrada: "¿Cuántos pedidos hay?"
↓
Búsqueda Vectorial + Análisis IA
↓
Salida: LECTURA (de Pedidos)
```

### 4️⃣ **Generación de SQL**
```
Contexto Vectorial + Pregunta
↓
IA Genera SQL Correcto
↓
Se ejecuta en la BD
```

### 5️⃣ **Respuesta Humanizada**
```
Resultado técnico
↓
IA humaniza la respuesta
↓
Usuario recibe texto natural
```

---

## 🎯 Casos de Uso en Restaurante

| Caso | Modo | Ejemplo |
|------|------|---------|
| Recomendación | Menú | "¿Qué recomiendas?" |
| Disponibilidad | Menú | "¿Tienen opciones veganas?" |
| Asignación | Empleados | "¿Quién atiende mesas hoy?" |
| Venta | Análisis | "¿Cuál es el plato más popular?" |
| Gestión | Análisis | "¿Cuánto vendimos hoy?" |
| Estadísticas | Análisis | "¿Cuál mesa consume más?" |

---

## 📁 Archivos del Proyecto

```
tarea_ia/
├── main.py                 # Aplicación Streamlit principal
├── connection.py           # Conexión a SQL Server
├── .env                    # Variables de entorno (NO subir a git)
├── .gitignore              # Archivos a ignorar
├── requirements.txt        # Dependencias
├── README.md               # Este archivo
├── EJEMPLOS_USO.md         # Ejemplos detallados
└── __pycache__/            # Caché de Python
```

---

## ⚙️ Configuración Avanzada

### Cambiar Modelo de IA
En `main.py`, línea con `model_name`:
```python
model_name = "gemini-2.0-pro"  # O cualquier otro modelo de Google
```

### Personalizar Prompts
Edita los prompts en `main.py` para que se ajusten a tu restaurante específico.

### Agregar Más Datos
En `connection.py`, expande el script `SETUP_SQL` con más categorías, productos, etc.

---

## 🔐 Seguridad

⚠️ **Importante:**
- **Nunca** subas `.env` a Git
- Usa `.gitignore` para archivos sensibles
- Las credenciales son solo para desarrollo local
- Para producción, usa variables de entorno del servidor

---

## 🐛 Troubleshooting

### Error: "No se pudo conectar a la base de datos"
- Verifica credenciales en `.env`
- Asegúrate que SQL Server está corriendo
- Comprueba conectividad de red

### Error: "Invalid API Key"
- Verifica tu `api_google_key` en `.env`
- Revisa que tengas créditos en Google GenAI

### La IA genera SQL incorrecto
- Agrega más ejemplos en los prompts
- Usa modo específico (Recomendaciones, Empleados, Análisis)
- Reformula tu pregunta más específicamente

---

## 📚 Recursos

- [Google GenAI Docs](https://ai.google.dev/)
- [Streamlit Docs](https://docs.streamlit.io/)
- [LangChain SQL](https://js.langchain.com/docs/modules/agents/toolkits/sql_database)
- [SQL Server T-SQL](https://learn.microsoft.com/en-us/sql/t-sql/language-reference)

---

## 📝 Licencia

Este proyecto es de código abierto. Úsalo libremente.

---

## 👨‍💻 Autor

Edgardo Jorge

---

## 🎓 Nota Educativa

Este proyecto demuestra:
✅ Integración de APIs modernas
✅ Búsqueda vectorial semántica
✅ Generación de SQL con IA
✅ Interfaz web con Streamlit
✅ Procesamiento de lenguaje natural

