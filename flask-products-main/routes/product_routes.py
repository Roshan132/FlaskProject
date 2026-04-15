from flask import Blueprint, request, jsonify
from models import db, Product,Asset
import json
import os
from middleware import token_required, admin_required
from minio import Minio

minio_client = Minio(
    endpoint="media.solcraftdevs.com",
    access_key=os.getenv('MINIO_ROOT_USER', 'minioadmin'),
    secret_key=os.getenv('MINIO_ROOT_PASSWORD', 'Django890!@#'),
    secure=True 
)

product_bp = Blueprint('products', __name__)

@product_bp.route('/products', methods=['POST'])
@token_required
@admin_required
def create_product(current_user):
    try:
        data = request.get_json()
        
        if not data.get('name') or not data.get('price'):
            return jsonify({'error': 'Name and price are required'}), 400
        
        new_product = Product(
            name=data['name'],
            description=data.get('description', ''),
            price=data['price'],
            currency=data.get('currency', 'INR'),
            category=data.get('category', 'General'),
            stock=data.get('stock', 0)
        )
        
        db.session.add(new_product)
        db.session.commit()
        
        return jsonify({
            'message': 'Product created successfully',
            'product': new_product.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@product_bp.route('/products', methods=['GET'])
def get_products():
    try:
        category = request.args.get('category')
        
        if category:
            products = Product.query.filter_by(category=category).all()
        else:
            products = Product.query.all()
        
        return jsonify({
            'count': len(products),
            'products': [product.to_dict() for product in products]
        }), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@product_bp.route('/products/<int:id>', methods=['GET'])
def get_product(id):
    try:
        product = Product.query.get(id)
        
        if not product:
            return jsonify({'error': 'Product not found'}), 404
        
        return jsonify({'product': product.to_dict()}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@product_bp.route('/products/<int:id>', methods=['PUT'])
@token_required
@admin_required
def update_product(current_user,id):
    try:
        product = Product.query.get(id)
        
        if not product:
            return jsonify({'error': 'Product not found'}), 404
        
        data = request.get_json()
        
        if 'name' in data:
            product.name = data['name']
        if 'description' in data:
            product.description = data['description']
        if 'price' in data:
            product.price = data['price']
        if 'stock' in data:
            product.stock = data['stock']
        if 'currency' in data:
            product.currency = data['currency']
        if 'category' in data:
            product.category = data['category']
        
        db.session.commit()
        
        return jsonify({
            'message': 'Product updated successfully',
            'product': product.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


from urllib.parse import urlparse

@product_bp.route('/products/<int:id>', methods=['DELETE'])
@token_required
@admin_required
def delete_product(current_user, id):
    print(f"--- REQUEST RECEIVED: DELETE PRODUCT {id} ---", flush=True)
    try:
        # 1. Fetch the Product
        product = Product.query.get(id)
        if not product:
            return jsonify({'error': 'Product not found'}), 404

        print(f"--- START DELETE: Product ID {id} ---")

        # 2. Capture Asset IDs *before* deleting the product
        # We need a list of IDs because the relationship object will be cleared
        asset_ids = [a.id for a in product.assets]
        print(f"Associated Asset IDs: {asset_ids}")

        # 3. Delete Product from DB
        # This removes the row from 'products' and links in 'product_assets'
        db.session.delete(product)
        db.session.flush() # Commit this change locally so checks below see it
        print("Product deleted from DB. Relationships cleared.")

        # 4. Process Orphans (Clean up Assets)
        for asset_id in asset_ids:
            # Fetch fresh data for this asset
            asset = Asset.query.get(asset_id)
            
            if not asset:
                continue # Already deleted

            # Check if ANY other product uses this asset
            # Since we deleted the current product above, this count excludes it.
            usage_count = len(asset.products)
            
            if usage_count > 0:
                print(f"Skipping Asset {asset_id} (Shared by {usage_count} other products)")
                continue

            # --- DELETE ORPHAN ---
            print(f"Deleting Orphan Asset {asset_id}...")
            
            try:
                # LOGIC: 
                # URL: https://.../ecommerce-media/b3d758a0...jpg
                # We split by '/' and take the last part: b3d758a0...jpg
                object_key = asset.url.split('/')[-1]
                
                print(f" -> Removing MinIO Object: {object_key} in Bucket: {asset.bucket}")
                
                # Command to MinIO
                minio_client.remove_object(asset.bucket, object_key)
                
                # Remove Asset Record from DB
                db.session.delete(asset)
                print(" -> Asset record deleted.")

            except Exception as e:
                print(f" -> ERROR deleting asset file: {str(e)}")
                # We continue loop to try deleting other assets

        # 5. Final Commit
        db.session.commit()
        return jsonify({'message': 'Product and exclusive assets deleted'}), 200

    except Exception as e:
        db.session.rollback()
        print(f"CRITICAL FAILURE: {str(e)}")
        return jsonify({'error': str(e)}), 500

@product_bp.route('/seed-products', methods=['POST'])
@token_required
@admin_required
def seed_products(current_user):

    
    try:
        with open('products.json', 'r') as file:
            products_data = json.load(file)
        
        deleted_count = Product.query.delete()
        db.session.commit()
        
        added_products = []
        for product_data in products_data:
            product = Product(
                name=product_data['name'],
                description=product_data.get('description', ''),
                price=product_data['price'],
                currency=product_data.get('currency', 'INR'),
                category=product_data.get('category', 'General'),
                stock=product_data.get('stock', 0)
            )
            db.session.add(product)
            added_products.append(product)
        
        db.session.commit()
        
        return jsonify({
            'message': 'Database cleared and seeded successfully',
            'deleted': deleted_count,
            'added': len(added_products)
        }), 201
        
    except FileNotFoundError:
        return jsonify({'error': 'products.json file not found'}), 404
    except json.JSONDecodeError:
        return jsonify({'error': 'Invalid JSON format in products.json'}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500



@product_bp.route('/products/<int:id>/assets', methods=['POST'])
@token_required
@admin_required
def associate_assets(current_user, id):
    """
    Associate existing assets with a product.
    Payload: { "asset_ids": [1, 5, 8] }
    """
    try:
        product = Product.query.get(id)
        if not product:
            return jsonify({'error': 'Product not found'}), 404
            
        data = request.get_json()
        asset_ids = data.get('asset_ids', [])
        
        if not isinstance(asset_ids, list):
            return jsonify({'error': 'asset_ids must be a list of integers'}), 400
            
        # Fetch the assets ensuring they exist
        assets_to_add = Asset.query.filter(Asset.id.in_(asset_ids)).all()
        
        # Option A: Append new assets (Preserves existing ones)
        # for asset in assets_to_add:
        #     if asset not in product.assets:
        #         product.assets.append(asset)

        # Option B: Overwrite assets (This sets the list exactly to what you sent)
        # This is usually better for "Edit Product" forms where you might have removed an image
        product.assets = assets_to_add
        
        db.session.commit()
        
        return jsonify({
            'message': 'Assets updated successfully',
            'product': product.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500