import os
from cryptography.fernet import Fernet
from dotenv import load_dotenv

# 載入環境變數
load_dotenv()

def get_key() -> bytes:
    """
    取得加密金鑰
    從環境變數 ENCRYPTION_KEY 讀取，如果沒有則拋出錯誤
    """
    key = os.getenv("ENCRYPTION_KEY")
    if not key:
        raise ValueError("未設定 ENCRYPTION_KEY 環境變數！請先生成金鑰並加入 .env 檔案。")
    return key.encode() if isinstance(key, str) else key

def encrypt_password(password: str) -> str:
    """
    加密密碼
    
    Args:
        password: 原始密碼
        
    Returns:
        加密後的密碼字串
    """
    try:
        f = Fernet(get_key())
        return f.encrypt(password.encode()).decode()
    except Exception as e:
        print(f"加密失敗: {e}")
        return ""

def decrypt_password(encrypted_password: str) -> str:
    """
    解密密碼
    
    Args:
        encrypted_password: 加密後的密碼字串
        
    Returns:
        原始密碼
    """
    try:
        f = Fernet(get_key())
        return f.decrypt(encrypted_password.encode()).decode()
    except Exception as e:
        print(f"解密失敗: {e}")
        return ""

def generate_key() -> str:
    """生成新的加密金鑰"""
    return Fernet.generate_key().decode()
