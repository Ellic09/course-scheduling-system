from flask import Flask
from flask_sqlalchemy import SQLAlchemy
import os

db = SQLAlchemy()


def create_app():
    app = Flask(__name__)

    app.config.from_object('config')

    db_path = os.path.join(os.path.dirname(__file__), 'database', 'scheduling.db')
    os.makedirs(os.path.dirname(db_path), exist_ok=True)

    db.init_app(app)

    from app.controllers import bp
    app.register_blueprint(bp)

    with app.app_context():
        db.create_all()

    return app

