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

    # Crear almacén vectorial con Google GenAI (solo una vez)
    if "vectorial_store" not in st.session_state:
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
                
                # Guardar en session_state
                st.session_state.vectorial_store = store.name

        except Exception as e:
            st.error(f"Error al crear base de datos vectorial: {e}")
            st.stop()
        finally:
            if temp_file_path and os.path.exists(temp_file_path):
                os.remove(temp_file_path)
    
    store_name = st.session_state.vectorial_store

    if "messages" not in st.session_state:
        st.session_state.messages = []

    # Sidebar con opciones especiales para restaurante
    st.sidebar.header("🍽️ Opciones Especiales")
    search_mode = st.sidebar.radio(
        "Tipo de búsqueda:",
        ("Consulta General", "Recomendaciones de Menú", "Búsqueda de Empleados", "Análisis de Pedidos", "Búsqueda de Alergenos")
    )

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
                            file_search_store_names=[store_name]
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
                
                # PASO 2: Procesar según tipo de búsqueda especial del restaurante
                
                # Aplicar búsqueda vectorial especializada si está habilitada
                if search_mode == "Recomendaciones de Menú" and operation_type == "LECTURA":
                    st.info("🍽️ Usando búsqueda semántica de menú para recomendaciones...")
                    
                    try:
                        # Búsqueda vectorial para encontrar productos similares
                        recommendation_prompt = f"""
                        Pregunta del usuario: "{prompt}"
                        
                        Basándote en el esquema de productos adjunto, analiza qué tipo de plato está buscando.
                        Identifica características clave como: tipo de comida, sabor, ingredientes principales, tipo de servicio.
                        
                        Responde en este formato:
                        CARACTERISTICAS: [lista de características clave]
                        CATEGORIA: [categoría más relevante]
                        PALABRAS_CLAVE: [palabras para buscar productos similares]
                        """
                        
                        rec_response = client.models.generate_content(
                            model=model_name,
                            contents=recommendation_prompt,
                            config=types.GenerateContentConfig(
                                tools=[types.Tool(file_search=types.FileSearch(
                                    file_search_store_names=[store_name]
                                ))]
                            )
                        )
                        
                        rec_analysis = rec_response.text.strip()
                        st.caption(f"📊 Análisis de búsqueda: {rec_analysis}")
                    except Exception as rec_error:
                        st.warning(f"⚠️ No se pudo completar análisis de recomendación: {rec_error}")
                
                elif search_mode == "Búsqueda de Empleados" and operation_type == "LECTURA":
                    st.info("👥 Buscando empleado más relevante por competencia...")
                    
                    try:
                        # Búsqueda vectorial para encontrar empleados
                        employee_prompt = f"""
                        Pregunta del usuario: "{prompt}"
                        
                        Basándote en el esquema de empleados adjunto, identifica:
                        1. ¿Qué rol está buscando? (Mesero, Cocinero, Caja, etc.)
                        2. ¿Qué características o experiencia se requiere?
                        3. ¿Cuál sería el empleado ideal para esta tarea?
                        
                        Responde en este formato:
                        ROL_BUSCADO: [rol]
                        CARACTERISTICAS: [características requeridas]
                        EMPLEADO_IDEAL: [nombre del empleado]
                        """
                        
                        emp_response = client.models.generate_content(
                            model=model_name,
                            contents=employee_prompt,
                            config=types.GenerateContentConfig(
                                tools=[types.Tool(file_search=types.FileSearch(
                                    file_search_store_names=[store_name]
                                ))]
                            )
                        )
                        
                        emp_analysis = emp_response.text.strip()
                        st.caption(f"🔎 Análisis de búsqueda: {emp_analysis}")
                    except Exception as emp_error:
                        st.warning(f"⚠️ No se pudo completar análisis de empleados: {emp_error}")
                
                elif search_mode == "Análisis de Pedidos" and operation_type == "LECTURA":
                    st.info("📈 Analizando patrones de pedidos...")
                    
                    try:
                        # Búsqueda vectorial para análisis de pedidos
                        analysis_prompt = f"""
                        Pregunta del usuario: "{prompt}"
                        
                        Basándote en el esquema de pedidos y detalles adjunto, analiza:
                        1. ¿Qué métricas se requieren? (ventas, popularidad, estado, etc.)
                        2. ¿Qué período de tiempo se implica? (hoy, semana, total, etc.)
                        3. ¿Hay algún filtro especial? (por mesa, empleado, producto, etc.)
                        
                        Responde en este formato:
                        METRICA: [métrica a analizar]
                        PERIODO: [período de tiempo]
                        FILTROS: [filtros aplicables]
                        """
                        
                        analysis_response = client.models.generate_content(
                            model=model_name,
                            contents=analysis_prompt,
                            config=types.GenerateContentConfig(
                                tools=[types.Tool(file_search=types.FileSearch(
                                    file_search_store_names=[store_name]
                                ))]
                            )
                        )
                        
                        analysis_result = analysis_response.text.strip()
                        st.caption(f"📊 Análisis identificado: {analysis_result}")
                    except Exception as analysis_error:
                        st.warning(f"⚠️ No se pudo completar análisis de pedidos: {analysis_error}")
                
                elif search_mode == "Búsqueda de Alergenos" and operation_type == "LECTURA":
                    st.info("⚠️ Buscando productos seguros según alergenos...")
                    
                    try:
                        # Obtener todos los productos con sus descripciones
                        products_query = "SELECT IdProducto, Nombre, Descripcion, Precio FROM Productos WHERE EstaActivo = 1"
                        products_result = db_connection.run(products_query)
                        
                        # Formatear productos para la IA
                        products_info = "PRODUCTOS DEL RESTAURANTE:\n"
                        if isinstance(products_result, (list, tuple)):
                            for idx, product in enumerate(products_result, 1):
                                if isinstance(product, dict):
                                    name = product.get('Nombre', 'N/A')
                                    desc = product.get('Descripcion', 'N/A')
                                    price = product.get('Precio', 'N/A')
                                    products_info += f"{idx}. {name} - ${price}\n   Descripción: {desc}\n"
                        
                        # Usar IA para analizar alergenos
                        allergen_prompt = f"""
                        Pregunta del usuario: "{prompt}"
                        
                        {products_info}
                        
                        IMPORTANTE: Eres un asistente de restaurante experto en alergenos alimentarios.
                        
                        Analiza la pregunta del usuario sobre alergenos y:
                        1. Identifica claramente qué alergia/intolerancia busca (gluten, lactosa, maní, etc.)
                        2. Basándote en conocimiento general de alimentos, identifica qué productos PODRÍAN contener ese alergeno
                        3. Sugiere productos SEGUROS basándote en sus descripciones
                        4. Explica POR QUÉ cada producto es seguro o no
                        
                        Responde en este formato exacto:
                        
                        ALERGIA_DETECTADA: [tipo de alergia]
                        
                        PRODUCTOS_A_EVITAR: [lista con razones]
                        - Producto X: Razón (contiene ingrediente Y)
                        
                        PRODUCTOS_RECOMENDADOS: [lista con razones]
                        - Producto X: Razón (libre de alergeno)
                        
                        RECOMENDACIÓN: [consejo general]
                        
                        ⚠️ ADVERTENCIA MÉDICA: Siempre confirmar con el personal del restaurante para alergias severas.
                        """
                        
                        allergen_response = client.models.generate_content(
                            model=model_name,
                            contents=allergen_prompt
                        )
                        
                        allergen_result = allergen_response.text.strip()
                        st.caption(f"🔍 {allergen_result}")
                        
                        # Mostrar advertencia importante
                        st.warning("⚠️ IMPORTANTE: Esta es información basada en ingredientes típicos. Para alergias severas, consulta directamente con el chef o gerente.")
                        
                    except Exception as allergen_error:
                        st.error(f"Error en búsqueda de alergenos: {allergen_error}")
                
                # DETECCIÓN AUTOMÁTICA: ¿Es una pregunta sobre alergenos sin modo especial?
                allergen_keywords = ['alergeno', 'alergia', 'gluten', 'lactosa', 'maní', 'nuez', 'sin gluten', 'sin lactosa', 'vegano', 'vegetariano', 'intolerancia', 'intolerante', 'celíaco', 'alérgico']
                is_allergen_question = any(keyword in prompt.lower() for keyword in allergen_keywords)
                
                if is_allergen_question and search_mode != "Búsqueda de Alergenos" and operation_type == "LECTURA":
                    st.info("⚠️ Detectada pregunta sobre alergenos. Buscando opciones seguras...")
                    
                    try:
                        # Obtener todos los productos con sus descripciones
                        products_query = "SELECT IdProducto, Nombre, Descripcion, Precio FROM Productos WHERE EstaActivo = 1"
                        products_result = db_connection.run(products_query)
                        
                        # Formatear productos para la IA
                        products_info = "PRODUCTOS DEL RESTAURANTE:\n"
                        if isinstance(products_result, (list, tuple)):
                            for idx, product in enumerate(products_result, 1):
                                if isinstance(product, dict):
                                    name = product.get('Nombre', 'N/A')
                                    desc = product.get('Descripcion', 'N/A')
                                    price = product.get('Precio', 'N/A')
                                    products_info += f"{idx}. {name} - ${price}: {desc}\n"
                        
                        # Usar IA para analizar alergenos
                        allergen_auto_prompt = f"""
                        Pregunta del usuario: "{prompt}"
                        
                        {products_info}
                        
                        El usuario está haciendo una pregunta sobre alergenos/intolerancias alimentarias.
                        
                        Basándote en conocimiento general de nutrición y alimentos:
                        1. Identifica qué alergia/intolerancia menciona
                        2. Analiza los productos y recomienda cuáles son SEGUROS
                        3. Explica brevemente por qué cada recomendación es segura
                        
                        Sé breve pero informativo. Incluye una advertencia sobre consultar con el chef.
                        """
                        
                        allergen_auto_response = client.models.generate_content(
                            model=model_name,
                            contents=allergen_auto_prompt
                        )
                        
                        allergen_auto_result = allergen_auto_response.text.strip()
                        st.info(f"✅ {allergen_auto_result}")
                        st.warning("⚠️ Para alergias severas, confirma siempre con el personal del restaurante.")
                        
                    except Exception as auto_allergen_error:
                        st.warning(f"No se pudo analizar los alergenos: {auto_allergen_error}")
                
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
                                    file_search_store_names=[store_name]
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
                            final_response = f"Encontré **{value} registros** en la base de datos que coinciden con tu pregunta."
                        else:
                            # Si es una lista de filas, resumir
                            if isinstance(sql_result, (list, tuple)):
                                row_count = len(sql_result)
                                if row_count == 0:
                                    final_response = "No encontré registros que coincidan con lo que buscas. ¿Podrías reformular tu pregunta?" 
                                elif row_count == 1:
                                    final_response = f"Encontré un resultado: {value}"
                                else:
                                    final_response = f"Encontré **{row_count} resultados**. Aquí está el primero: {value}"
                            else:
                                final_response = f"El resultado es: **{value}**"
                        
                        # Generar respuesta más humana
                        humanize_prompt = f"""
                        Pregunta original: "{prompt}"
                        Respuesta técnica: {final_response}
                        
                        Reescribe esta respuesta de forma más natural y conversacional en español.
                        Mantén la información técnica pero hazla más amigable.
                        Responde brevemente (máximo 2 oraciones).
                        """
                        
                        humanized_response = client.models.generate_content(
                            model=model_name,
                            contents=humanize_prompt
                        ).text.strip()
                        
                        final_response = humanized_response

                    except Exception as e:
                        final_response = f"Lo siento, tuve un problema al procesar tu pregunta: {e}"
                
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
                                    file_search_store_names=[store_name]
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
                        
                        # Resumir resultado de forma natural
                        summary_prompt = f"""
                        Se ejecutó esta operación SQL: {sql_query}
                        Resultado: {result}
                        Pregunta original del usuario: "{prompt}"
                        
                        Resume en una frase amigable y clara en español qué se realizó.
                        Hazlo conversacional y natural, no técnico.
                        Máximo 1-2 oraciones.
                        """
                        
                        final_response = client.models.generate_content(
                            model=model_name,
                            contents=summary_prompt
                        ).text.strip()
                        
                        st.success(f"✅ {final_response}")
                        
                    except Exception as e:
                        final_response = f"❌ Error al crear datos: {e}"
                
                else:
                    # CONVERSACIONAL: Respuesta amigable
                    conversational_prompt = f"""
                    Pregunta: "{prompt}"
                    
                    Responde de forma amigable, natural y útil en español.
                    Mantén la respuesta concisa (máximo 2-3 oraciones).
                    """
                    
                    final_response = client.models.generate_content(
                        model=model_name,
                        contents=conversational_prompt
                    ).text.strip()

                if operation_type != "CREACION":
                    st.markdown(final_response)
                else:
                    st.markdown(final_response)
                
                st.session_state.messages.append({"role": "assistant", "content": final_response})

except Exception as e:
    st.error(f"Error general en la aplicación: {e}")
