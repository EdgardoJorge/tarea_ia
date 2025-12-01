import streamlit as st
from google import genai
from google.genai import types
import time
import os
import tempfile
import re
from dotenv import load_dotenv

from connection import conectarBaseDatos

st.set_page_config(page_title="Asistente de Base de Datos Vectorial", page_icon="🗃️")
st.title("🗃️ Asistente de Base de Datos Vectorial con Google GenAI")

load_dotenv()

try:
    try:
        api_key = os.getenv("api_google_key")
        client = genai.Client(api_key=api_key)
    except Exception as e:
        st.error(f"Error al conectar con Google AI. Verifica tu 'api_google_key'. Error: {e}")
        st.stop()

    try:
        with st.spinner("Conectando a la base de datos y generando embeddings vectoriales..."):
            db_connection = conectarBaseDatos()
            db_schema = db_connection.get_table_info()
    except Exception as e:
        st.error(f"Error al conectar o leer la base de datos. Verifica 'connection.py' y tus credenciales. Error: {e}")
        st.stop()

    # Crear almacén vectorial con Google GenAI
    store = None
    temp_file_path = None
    try:
        with st.spinner("Creando base de datos vectorial para búsqueda semántica..."):
            # Crear almacén de búsqueda (vectorial)
            store = client.file_search_stores.create(
                config={'display_name': f'vectorial_db_store_{int(time.time())}'}
            )
            
            # Crear archivo temporal con el esquema de la base de datos
            with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, encoding='utf-8') as temp_file:
                # Mejorar contenido para embeddings
                enhanced_schema = f"""
                ESQUEMA DE BASE DE DATOS
                ========================
                
                {db_schema}
                
                Este esquema contiene la estructura de todas las tablas, columnas y relaciones
                en la base de datos SQL Server. Utiliza esta información para entender
                la estructura de los datos y responder preguntas sobre ellos.
                """
                temp_file.write(enhanced_schema)
                temp_file_path = temp_file.name
            
            # Subir archivo al almacén vectorial
            operation = client.file_search_stores.upload_to_file_search_store(
                file=temp_file_path,
                file_search_store_name=store.name,
                config={'display_name': 'esquema_vectorial.txt'}
            )
            
            # Esperar a que se complete la operación
            while not operation.done:
                time.sleep(1)
                operation = client.operations.get(operation)

    except Exception as e:
        st.error(f"Error al crear base de datos vectorial: {e}")
        if store:
            try:
                client.file_search_stores.delete(name=store.name)
            except:
                pass
        st.stop()
    finally:
        if temp_file_path and os.path.exists(temp_file_path):
            os.remove(temp_file_path)

    if "messages" not in st.session_state:
        st.session_state.messages = []

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    if prompt := st.chat_input("Haz una pregunta sobre tu base de datos:"):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Procesando tu pregunta..."):
                
                # PASO 1: Búsqueda vectorial para entender la pregunta
                search_prompt = f"""
                Analiza esta pregunta del usuario: "{prompt}"
                
                Basándote en el esquema de la base de datos adjunto:
                1. ¿Es una pregunta de LECTURA (buscar, contar, filtrar datos)? → Responde "LECTURA"
                2. ¿Es una operación de CREACIÓN (INSERT, crear tabla, agregar datos)? → Responde "CREACION"
                3. ¿Es conversacional (saludo, pregunta general)? → Responde "CONVERSACIONAL"
                4. Especifica qué tablas se necesitan.
                
                Responde SOLO en este formato:
                TIPO: [LECTURA|CREACION|CONVERSACIONAL]
                TABLAS: [nombres de tablas]
                DESCRIPCION: [breve descripción]
                """

                model_name = "gemini-2.5-flash"
                
                # Búsqueda vectorial para clasificar la pregunta
                search_response = client.models.generate_content(
                    model=model_name,
                    contents=search_prompt,
                    config=types.GenerateContentConfig(
                        tools=[types.Tool(file_search=types.FileSearch(
                            file_search_store_names=[store.name]
                        ))]
                    )
                )
                
                search_result = search_response.text.strip()
                
                # Determinar tipo de operación
                operation_type = "CONVERSACIONAL"
                if "LECTURA" in search_result.upper():
                    operation_type = "LECTURA"
                elif "CREACION" in search_result.upper():
                    operation_type = "CREACION"
                
                st.caption(f"🔍 Tipo detectado: {operation_type}")
                
                # PASO 2: Procesar según tipo de operación
                if operation_type == "LECTURA":
                    # LECTURA: generar SELECT (ej. COUNT) basado en contexto vectorial, ejecutar y devolver respuesta precisa
                    st.info("📖 Generando y ejecutando consulta de lectura en la base de datos...")

                    try:
                        # Generar SQL SELECT usando el contexto recuperado
                        sql_generation_prompt = f"""
                        Pregunta del usuario: "{prompt}"
                        Contexto de búsqueda: {search_result}

                        Genera SOLO una consulta SELECT para Microsoft SQL Server que responda a la pregunta.
                        REGLAS:
                        - Usa nombres de tablas en ESPAÑOL tal como aparecen en el esquema (Pedidos, Clientes, etc.)
                        - NO uses backticks (`)
                        - Si la pregunta es sobre un conteo, devuelve una consulta tipo: SELECT COUNT(*) FROM Pedidos;
                        - Responde SOLO con el SQL, sin explicación adicional.
                        """

                        sql_response = client.models.generate_content(
                            model=model_name,
                            contents=sql_generation_prompt,
                            config=types.GenerateContentConfig(
                                tools=[types.Tool(file_search=types.FileSearch(
                                    file_search_store_names=[store.name]
                                ))]
                            )
                        )

                        initial_sql = sql_response.text.strip()
                        match = re.search(r"```(sql)?\s*([\s\S]+?)\s*```", initial_sql)
                        if match:
                            sql_query = match.group(2).strip()
                        else:
                            sql_query = initial_sql.strip()

                        # Limpiar backticks u otros caracteres peligrosos
                        sql_query = sql_query.replace('`', '')

                        st.code(sql_query, language="sql")

                        # Ejecutar la consulta en la base de datos
                        with st.spinner("Ejecutando consulta en la base de datos..."):
                            sql_result = db_connection.run(sql_query)

                        # Interpretar resultado para devolver respuesta natural precisa
                        # sql_result suele ser lista de filas; extraer primer valor si corresponde
                        value = None
                        try:
                            if isinstance(sql_result, (list, tuple)) and len(sql_result) > 0:
                                first = sql_result[0]
                                if isinstance(first, dict):
                                    # tomar primer valor del dict
                                    value = list(first.values())[0]
                                elif isinstance(first, (list, tuple)):
                                    value = first[0]
                                else:
                                    value = first
                            else:
                                value = sql_result
                        except Exception:
                            value = sql_result

                        # Si la consulta parece ser un COUNT, dar respuesta directa
                        if re.search(r"\bcount\s*\(", sql_query, re.I) and (isinstance(value, (int, float)) or (isinstance(value, str) and value.isdigit())):
                            final_response = f"Hay {value} registros en la tabla solicitada."
                        else:
                            # Si es una lista de filas, resumir
                            if isinstance(sql_result, (list, tuple)):
                                row_count = len(sql_result)
                                if row_count == 0:
                                    final_response = "No se encontraron registros." 
                                elif row_count == 1:
                                    final_response = f"Resultado: {value}"
                                else:
                                    final_response = f"Se obtuvieron {row_count} filas. Primera fila: {value}"
                            else:
                                final_response = f"Resultado: {value}"

                    except Exception as e:
                        final_response = f"❌ Error al ejecutar la consulta de lectura: {e}"
                
                elif operation_type == "CREACION":
                    # CREACION: Generar SQL y ejecutar
                    st.info("➕ Generando sentencia SQL para crear datos...")
                    
                    try:
                        # Generar SQL para creación
                        sql_generation_prompt = f"""
                        Pregunta del usuario: "{prompt}"
                        Contexto: {search_result}
                        
                        Genera una sentencia SQL (INSERT, UPDATE, DELETE, CREATE TABLE) 
                        para Microsoft SQL Server que realice lo solicitado.
                        
                        REGLAS CRÍTICAS:
                        - Usa nombres de TABLAS en ESPAÑOL exactamente como aparecen en el esquema
                        - NO uses backticks (`)
                        - NO traduzcas nombres de tablas
                        - Responde SOLO con el SQL, sin explicación
                        - Incluye valores de ejemplo si es necesario
                        
                        Ejemplo:
                        INSERT INTO Clientes (Nombre, Email) VALUES ('Juan', 'juan@email.com');
                        """
                        
                        sql_response = client.models.generate_content(
                            model=model_name,
                            contents=sql_generation_prompt,
                            config=types.GenerateContentConfig(
                                tools=[types.Tool(file_search=types.FileSearch(
                                    file_search_store_names=[store.name]
                                ))]
                            )
                        )
                        
                        initial_sql = sql_response.text.strip()
                        
                        # Extraer SQL del formato de bloque de código
                        match = re.search(r"```(sql)?\s*([\s\S]+?)\s*```", initial_sql)
                        if match:
                            sql_query = match.group(2).strip()
                        else:
                            sql_query = initial_sql.strip()
                        
                        # Remover backticks
                        sql_query = sql_query.replace('`', '')
                        
                        st.code(sql_query, language="sql")
                        
                        # Ejecutar SQL en la BD
                        with st.spinner("Ejecutando en SQL Server..."):
                            result = db_connection.run(sql_query)
                        
                        # Resumir resultado
                        summary_prompt = f"""
                        Se ejecutó esta operación: {sql_query}
                        Resultado: {result}
                        
                        Resume en una frase clara y en español qué se realizó.
                        """
                        
                        final_response = client.models.generate_content(
                            model=model_name,
                            contents=summary_prompt
                        ).text
                        
                        st.success(f"✅ {final_response}")
                        
                    except Exception as e:
                        final_response = f"❌ Error al crear datos: {e}"
                
                else:
                    # CONVERSACIONAL: Respuesta amigable
                    conversational_prompt = f"""
                    Pregunta: "{prompt}"
                    
                    Responde de forma amigable y útil en español.
                    """
                    
                    final_response = client.models.generate_content(
                        model=model_name,
                        contents=conversational_prompt
                    ).text

                if operation_type != "CREACION":
                    st.markdown(final_response)
                
                st.session_state.messages.append({"role": "assistant", "content": final_response})

except Exception as e:
    st.error(f"Error general en la aplicación: {e}")
finally:
    if 'store' in locals() and store:
        try:
            client.file_search_stores.delete(name=store.name)
            print(f"Almacén vectorial {store.name} borrado.")
        except Exception as e:
            print(f"No se pudo borrar el almacén: {e}")
