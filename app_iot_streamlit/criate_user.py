import sqlite3
import hashlib

def add_user(username, password):
    conn = sqlite3.connect("firmware.db")
    cursor = conn.cursor()
    hashed_password = hashlib.sha256(password.encode()).hexdigest()
    try:
        cursor.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, hashed_password))
        conn.commit()
        print(f"Usuário '{username}' criado com sucesso!")
    except sqlite3.IntegrityError:
        print("Usuário já existe!")
    conn.close()

# Criar um usuário (exemplo: admin / senha: 1234)
add_user("admin", "1234")