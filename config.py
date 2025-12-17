import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'hospital_secret_key_12345'
    MYSQL_HOST = 'localhost'
    MYSQL_USER = 'root'
    MYSQL_PASSWORD = 'fahad497'
    MYSQL_DB = 'hospital_db'
    MYSQL_CURSORCLASS = 'DictCursor'