import os


SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]
SQLALCHEMY_DATABASE_URI = "sqlite:////app/superset_home/superset.db?check_same_thread=false"
ROW_LIMIT = 5000
BABEL_DEFAULT_LOCALE = "vi"
WTF_CSRF_ENABLED = True
