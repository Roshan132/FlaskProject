from flask import Blueprint, request, jsonify
from middleware import token_required, admin_required
from models import db, Asset
from minio import Minio
from minio.error import S3Error
import os
from werkzeug.utils import secure_filename
import uuid
import json

asset_bp = Blueprint('assets', __name__)

# MinIO client setup for local development connecting to remote server
minio_client = Minio(
    endpoint="media.solcraftdevs.com",
    access_key=os.getenv('MINIO_ROOT_USER', 'minioadmin'),
    secret_key=os.getenv('MINIO_ROOT_PASSWORD', 'Django890!@#'),
    secure=True  # HTTPS
)

BUCKET_NAME = "ecommerce-media"
ALLOWED_EXTENSIONS = {
    # Images
    'png', 'jpg', 'jpeg', 'gif', 'webp', 'svg',
    # Documents
    'pdf', 'doc', 'docx',
    # Videos (if needed)
    'mp4', 'webm', 'mov'
}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@asset_bp.route('/assets/upload', methods=['POST'])
@token_required
@admin_required
def upload_assets(current_user):
    """Upload multiple images to MinIO"""
    
    # Check if bucket exists, create if not
    try:
        # FIXED: bucket_exists now requires bucket_name as keyword argument
        if not minio_client.bucket_exists(bucket_name=BUCKET_NAME):
            minio_client.make_bucket(bucket_name=BUCKET_NAME)
            # Set bucket policy to public-read
            policy = {
                "Version": "2012-10-17",
                "Statement": [{
                    "Effect": "Allow",
                    "Principal": {"AWS": "*"},
                    "Action": ["s3:GetObject"],
                    "Resource": [f"arn:aws:s3:::{BUCKET_NAME}/*"]
                }]
            }
            minio_client.set_bucket_policy(bucket_name=BUCKET_NAME, policy=json.dumps(policy))
    except S3Error as e:
        return jsonify({'error': f'Bucket error: {str(e)}'}), 500
    
    # Check if files are in request
    if 'files' not in request.files:
        return jsonify({'error': 'No files provided'}), 400
    
    files = request.files.getlist('files')
    
    if not files or files[0].filename == '':
        return jsonify({'error': 'No files selected'}), 400
    
    uploaded_assets = []
    errors = []
    
    for file in files:
        if not allowed_file(file.filename):
            errors.append(f'{file.filename}: Invalid file type')
            continue
        
        try:
            # Generate unique filename
            original_filename = secure_filename(file.filename)
            file_extension = original_filename.rsplit('.', 1)[1].lower()
            unique_filename = f"{uuid.uuid4()}.{file_extension}"
            
            # Upload to MinIO
            file.seek(0, os.SEEK_END)
            file_size = file.tell()
            file.seek(0)
            
            # FIXED: use keyword arguments
            minio_client.put_object(
                bucket_name=BUCKET_NAME,
                object_name=unique_filename,
                data=file,
                length=file_size,
                content_type=file.content_type
            )
            
            # Generate public URL
            file_url = f"https://media.solcraftdevs.com/{BUCKET_NAME}/{unique_filename}"
            
            # Save to database
            asset = Asset(
                filename=original_filename,
                url=file_url,
                mime_type=file.content_type,
                size=file_size,
                bucket=BUCKET_NAME,
                uploaded_by=current_user.id
            )
            db.session.add(asset)
            uploaded_assets.append(asset)
            
        except S3Error as e:
            errors.append(f'{file.filename}: {str(e)}')
        except Exception as e:
            errors.append(f'{file.filename}: {str(e)}')
    
    # Commit all successful uploads
    if uploaded_assets:
        db.session.commit()
    
    return jsonify({
        'message': f'Uploaded {len(uploaded_assets)} file(s)',
        'assets': [asset.to_dict() for asset in uploaded_assets],
        'errors': errors if errors else None
    }), 201 if uploaded_assets else 400