import streamlit as st
import sqlite3
import hashlib
import os
import threading
from flask import Flask, jsonify, send_file
from flask_cors import CORS  # Importação do CORS adicionada

# Inicializa o Flask para criar API
temp_app = Flask(__name__)
CORS(temp_app)  # Habilita CORS para todas as rotas

def init_db():
    conn = sqlite3.connect("firmware.db")
    cursor = conn.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        username TEXT UNIQUE,
        password TEXT
    )
    """)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS firmware (
        id INTEGER PRIMARY KEY,
        version TEXT,
        file_path TEXT,
        uploaded_by TEXT,
        upload_date TEXT
    )
    """)
    
    # Adiciona usuário admin padrão se não existir
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        hashed_password = hashlib.sha256("admin123".encode()).hexdigest()
        cursor.execute("INSERT INTO users (username, password) VALUES (?, ?)", 
                      ("admin", hashed_password))
        conn.commit()
    conn.close()  # Corrigido: removida dupla chamada de close()

# Função para adicionar um usuário
def add_user(username, password):
    conn = sqlite3.connect("firmware.db")
    cursor = conn.cursor()
    hashed_password = hashlib.sha256(password.encode()).hexdigest()
    try:
        cursor.execute("INSERT INTO users (username, password) VALUES (?, ?)", 
                      (username, hashed_password))
        conn.commit()
    except sqlite3.IntegrityError:
        pass
    finally:
        conn.close()

# Função de autenticação
def authenticate(username, password):
    conn = sqlite3.connect("firmware.db")
    cursor = conn.cursor()
    hashed_password = hashlib.sha256(password.encode()).hexdigest()
    cursor.execute("SELECT * FROM users WHERE username = ? AND password = ?", 
                  (username, hashed_password))
    user = cursor.fetchone()
    conn.close()
    return user

# Inicializa o banco de dados
init_db()

@temp_app.route("/latest_version", methods=["GET"])
def latest_version():
    conn = sqlite3.connect("firmware.db")
    cursor = conn.cursor()
    cursor.execute("SELECT version FROM firmware ORDER BY upload_date DESC LIMIT 1")
    row = cursor.fetchone()
    conn.close()
    return jsonify({"latest_version": row[0]}) if row else jsonify({"error": "No version available"}), 200 if row else 404

@temp_app.route("/download_firmware", methods=["GET"])
def download_firmware():
    conn = sqlite3.connect("firmware.db")
    cursor = conn.cursor()
    cursor.execute("SELECT file_path FROM firmware ORDER BY upload_date DESC LIMIT 1")
    row = cursor.fetchone()
    conn.close()
    
    if row:
        absolute_path = os.path.abspath(row[0])
        if os.path.exists(absolute_path):
            return send_file(absolute_path, as_attachment=True)
    return jsonify({"error": "File not found"}), 404

def run_flask():
    temp_app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)

threading.Thread(target=run_flask, daemon=True).start()

# Interface Streamlit
st.title("ESP32 Firmware Updater")

if "authenticated" not in st.session_state:
    st.session_state["authenticated"] = False

if not st.session_state["authenticated"]:
    st.sidebar.header("Login")
    username = st.sidebar.text_input("Usuário")
    password = st.sidebar.text_input("Senha", type="password")
    
    if st.sidebar.button("Entrar"):
        user = authenticate(username, password)
        if user:
            st.session_state["authenticated"] = True
            st.session_state["user"] = user[1]  # Pega o username
            st.sidebar.success("Login bem-sucedido!")
            st.rerun()
        else:
            st.sidebar.error("Credenciais inválidas")
else:
    st.sidebar.success(f"Logado como {st.session_state['user']}")
    if st.sidebar.button("Sair"):
        st.session_state.clear()
        st.rerun()

    # Seção de upload
    st.subheader("Upload de Firmware")
    uploaded_file = st.file_uploader("Selecione o arquivo .bin", type=["bin"])
    version = st.text_input("Versão do Firmware (ex: 1.0.0)")
    
    if uploaded_file and version and st.button("Enviar Firmware"):
        # Sanitiza o nome do arquivo
        safe_version = "".join(c for c in version if c.isdigit() or c == ".")
        filename = f"firmware_v{safe_version}.bin"
        upload_dir = os.path.abspath("firmwares")
        os.makedirs(upload_dir, exist_ok=True)
        file_path = os.path.join(upload_dir, filename)
        
        try:
            with open(file_path, "wb") as f:
                f.write(uploaded_file.getbuffer())
            
            conn = sqlite3.connect("firmware.db")
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO firmware 
                (version, file_path, uploaded_by, upload_date)
                VALUES (?, ?, ?, datetime('now'))
            """, (version, file_path, st.session_state["user"]))
            conn.commit()
            st.success(f"Versão {version} enviada com sucesso!")
            
        except Exception as e:
            st.error(f"Erro no upload: {str(e)}")
        finally:
            if 'conn' in locals():
                conn.close()

    # Histórico de versões
    st.subheader("Histórico de Versões")
    conn = sqlite3.connect("firmware.db")
    cursor = conn.cursor()
    cursor.execute("""
        SELECT version, upload_date, uploaded_by 
        FROM firmware 
        ORDER BY upload_date DESC
    """)
    firmwares = cursor.fetchall()
    conn.close()
    
    if firmwares:
        for fw in firmwares:
            st.code(f"{fw[1]} | v{fw[0]} | por {fw[2]}")
    else:
        st.info("Nenhum firmware disponível")