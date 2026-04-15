from flask import Blueprint, request, jsonify,session,redirect
from models import db, User
from flask_bcrypt import Bcrypt
import jwt
import datetime
import os
from utils.cart_merge import merge_carts
from authlib.integrations.flask_client import OAuth
from app import google
from firebase_admin import auth as firebase_auth
auth_bp = Blueprint('auth', __name__)
bcrypt = Bcrypt()



@auth_bp.route('/google_login', methods=['GET'])
def google_login():
    redirect_uri = 'http://flask-products.solcraftdevs.com/api/auth/google_login_callback'
    return google.authorize_redirect(redirect_uri)

@auth_bp.route('/google_login_callback')
def google_login_callback():
    try:
        token = google.authorize_access_token()
        user_info = token.get('userinfo')
        
        if not user_info:
            return redirect('https://flask-learning-env.solcraftdevs.com/login?error=no_user_info')
        
        email = user_info.get('email')
        user = User.query.filter_by(email=email).first()
        
        if not user:
            user = User(email=email, password=None, role='customer')
            db.session.add(user)
            db.session.commit()
        
        jwt_token = jwt.encode({
            'user_id': user.id,
            'email': user.email,
            'exp': datetime.datetime.now() + datetime.timedelta(hours=24)
        }, os.getenv('SECRET_KEY'), algorithm="HS256")
        
        # Merge cart if needed
        if not user.role == 'admin':
            guest_session_id = session.get('cart_session_id')
            if guest_session_id:
                merge_carts(user.id, guest_session_id)
                session.pop('cart_session_id', None)
        
        # Redirect to React app with token
        return redirect(f'https://flask-learning-env.solcraftdevs.com/auth/google/callback?token={jwt_token}')
        
    except Exception as e:
        return redirect(f'https://flask-learning-env.solcraftdevs.com/login?error={str(e)}')

@auth_bp.route('/phone_login', methods=['POST'])
def phone_login():
    try:
        data = request.get_json()
        firebase_token = data.get('firebase_token')
        
        if not firebase_token:
            return jsonify({'message': 'Firebase token is required'}), 400
        
        # Verify the Firebase token
        decoded_token = firebase_auth.verify_id_token(firebase_token)
        phone_number = decoded_token.get('phone_number')
        firebase_uid = decoded_token.get('uid')
        
        if not phone_number:
            return jsonify({'message': 'Phone number not found in token'}), 400
        
        # Check if user exists
        user = User.query.filter_by(email=f"{phone_number}@phone.auth").first()
        
        # Create user if doesn't exist
        if not user:
            user = User(
                email=f"{phone_number}@phone.auth",  # Use phone as unique identifier
                password=None,
                role='customer'
            )
            db.session.add(user)
            db.session.commit()
        
        # Create JWT token
        jwt_token = jwt.encode({
            'user_id': user.id,
            'email': user.email,
            'phone': phone_number,
            'exp': datetime.datetime.now() + datetime.timedelta(hours=24)
        }, os.getenv('SECRET_KEY'), algorithm="HS256")
        
        # Merge cart if needed
        if not user.role == 'admin':
            guest_session_id = session.get('cart_session_id')
            if guest_session_id:
                merge_carts(user.id, guest_session_id)
                session.pop('cart_session_id', None)
        
        return jsonify({
            'message': 'Phone login successful!',
            'token': jwt_token,
            'email': user.email
        }), 200
        
    except Exception as e:
        return jsonify({'message': 'Phone login failed', 'error': str(e)}), 500


@auth_bp.route('/register', methods=['POST'])
def register():
    try:
        data = request.get_json()

        email = data.get('email')
        password = data.get('password')
        role = data.get('role', 'customer')  # Default to customer

        if not email or not password:
            return jsonify({
                'message': 'Both email & password are required fields'
            }), 400
        
        # Validate role
        if role not in ['customer', 'admin']:
            return jsonify({'message': 'Invalid role. Must be customer or admin'}), 400
        
        # Check if admin already exists
        if role == 'admin':
            existing_admin = User.query.filter_by(role='admin').first()
            if existing_admin:
                return jsonify({'message': 'Cannot create admin. Admin already exists'}), 400
        
        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            return jsonify({'message': 'User with this email already exists!'}), 400
        
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')

        new_user = User(
            email=email,
            password=hashed_password,
            role=role
        )
        
        db.session.add(new_user)
        db.session.commit()
        
        return jsonify({
            'message': 'User registered successfully!',
            'email': email,
            'role': role
        }), 201
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': 'An error occurred during registration', 'error': str(e)}), 500


@auth_bp.route('/login', methods=['POST'])
def login():
    try:
        data = request.get_json()
        email = data.get('email')
        password = data.get('password')

        if not email or not password:
            return jsonify({'message': 'Email and password are required!'}), 400
        
        user = User.query.filter_by(email=email).first()
        
        if not user or not bcrypt.check_password_hash(user.password, password):
            return jsonify({'message': 'Invalid email or password!'}), 401

        token = jwt.encode({
            'user_id': user.id,
            'email': user.email,
            'exp': datetime.datetime.now() + datetime.timedelta(hours=24)
        }, os.getenv('SECRET_KEY'), algorithm="HS256")

        print(f"Session ID on login: {session.get('cart_session_id')}")
        
        if not user.role == 'admin':
            # Only merge if there's an actual guest session
            guest_session_id = session.get('cart_session_id')
            if guest_session_id:  # ✅ Add this check
                merge_carts(user.id, guest_session_id)
                session.pop('cart_session_id', None)

            return jsonify({
                'message': 'Login successful!',
                'token': token,
                'email': user.email
            }), 200
        else:
            return jsonify({
                'token': token,
                'email': user.email,
                'message':'Login successful but Cart was not merged.'
            }), 200
    
    except Exception as e:
        return jsonify({'message': 'An error occurred during login', 'error': str(e)}), 500


@auth_bp.route('/me', methods=['GET'])
def get_current_user():
    from middleware import token_required
    
    @token_required
    def _get_user(current_user):
        return jsonify({
            'id': current_user.id,
            'email': current_user.email,
        }), 200
    
    return _get_user()




