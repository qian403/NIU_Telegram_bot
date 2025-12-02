import sqlite3
import os
from datetime import datetime
from typing import Optional, Tuple
from .encryption import encrypt_password, decrypt_password

DB_DIR = "data"
DB_FILE = os.path.join(DB_DIR, "users.db")

def ensure_db_dir():
    """確保資料目錄存在"""
    if not os.path.exists(DB_DIR):
        os.makedirs(DB_DIR)

def init_db():
    """初始化資料庫"""
    ensure_db_dir()
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    
    # 建立使用者資料表
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            student_id TEXT NOT NULL,
            encrypted_password TEXT NOT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    conn.commit()
    conn.close()

def save_user_credentials(user_id: int, student_id: str, password: str) -> bool:
    """
    儲存使用者憑證
    
    Args:
        user_id: Telegram User ID
        student_id: 學號
        password: 密碼 (將被加密儲存)
        
    Returns:
        是否成功
    """
    try:
        init_db()
        encrypted_pwd = encrypt_password(password)
        if not encrypted_pwd:
            return False
            
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        
        # 使用 UPSERT (INSERT OR REPLACE)
        c.execute('''
            INSERT OR REPLACE INTO users (user_id, student_id, encrypted_password, updated_at)
            VALUES (?, ?, ?, ?)
        ''', (user_id, student_id, encrypted_pwd, datetime.now()))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"儲存使用者憑證失敗: {e}")
        return False

def get_user_credentials(user_id: int) -> Optional[Tuple[str, str]]:
    """
    取得使用者憑證
    
    Args:
        user_id: Telegram User ID
        
    Returns:
        (student_id, password) 或 None
    """
    try:
        init_db()
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        
        c.execute('SELECT student_id, encrypted_password FROM users WHERE user_id = ?', (user_id,))
        result = c.fetchone()
        conn.close()
        
        if result:
            student_id, encrypted_pwd = result
            password = decrypt_password(encrypted_pwd)
            if password:
                return student_id, password
        return None
    except Exception as e:
        print(f"取得使用者憑證失敗: {e}")
        return None

def delete_user_credentials(user_id: int) -> bool:
    """
    刪除使用者憑證
    
    Args:
        user_id: Telegram User ID
        
    Returns:
        是否成功
    """
    try:
        init_db()
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        
        c.execute('DELETE FROM users WHERE user_id = ?', (user_id,))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"刪除使用者憑證失敗: {e}")
        return False
