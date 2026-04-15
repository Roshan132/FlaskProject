from flask import Flask, jsonify
from config import Config
from models import db
from flask_migrate import Migrate
from flask_bcrypt import Bcrypt
import os
from flask_cors import CORS
from authlib.integrations.flask_client import OAuth

import firebase_admin
from firebase_admin import credentials, auth as firebase_auth
import json

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY')
app.config['SESSION_TYPE'] = 'filesystem'
app.config.from_object(Config)

CORS(app, 
     origins=['https://flask-learning-env.solcraftdevs.com'],
     supports_credentials=True,
     allow_headers=['Content-Type', 'Authorization'],
     methods=['GET', 'POST', 'PUT', 'DELETE', 'OPTIONS'])

# Initialize extensions
db.init_app(app)
migrate = Migrate(app, db)
bcrypt = Bcrypt(app)

# Initialize Firebase Admin
firebase_creds = json.loads(os.getenv('FIREBASE_CREDENTIALS'))
cred = credentials.Certificate(firebase_creds)
firebase_admin.initialize_app(cred)

oauth = OAuth(app)
google = oauth.register(
    name='google',
    client_id=os.getenv('GOOGLE_CLIENT_ID'),
    client_secret=os.getenv('GOOGLE_CLIENT_SECRET'),
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
    client_kwargs={
        'scope': 'openid email profile'
    }
)

# Register blueprints
from routes import register_blueprints
register_blueprints(app)

# Only create tables in development
if os.getenv('FLASK_ENV') != 'production':
    with app.app_context():
        db.create_all()


@app.route('/')
def home():
    return jsonify({
        'message': 'Product API is running!',
        'environment': os.getenv('FLASK_ENV', 'development'),
        'version': '1.0.0'
    }), 200


@app.route('/health')
def health():
    return jsonify({'status': 'healthy'}), 200


# Error handlers
@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Endpoint not found'}), 404


@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return jsonify({'error': 'Internal server error'}), 500


if __name__ == '__main__':
    debug_mode = os.getenv('FLASK_ENV') != 'production'
    app.run(debug=debug_mode, host='0.0.0.0', port=5005)