
# import blueprint
from flask import Blueprint, request,jsonify,session
from models import db, Product, CartItem,Cart, User
import uuid
from datetime import datetime
import jwt
from middleware import token_required
import os

cart_bp = Blueprint('cart',__name__)

@cart_bp.route('/cart/add', methods=['POST'])
def add_to_cart():
    try:
        data = request.get_json()
        product_id = data.get('product_id')
        quantity = data.get('quantity', 1)

        # Validate
        if not product_id:
            return jsonify({'error': 'Product ID is required'}), 400
        
        if quantity <= 0:
            return jsonify({'error': 'Quantity must be positive'}), 400
        
        # Check if product exists
        product = Product.query.get(product_id)
        if not product:
            return jsonify({'error': 'Product not found'}), 404
        
        # Determine cart: authenticated user or guest
        cart = None
        token = request.headers.get('Authorization', '').replace('Bearer ', '').strip()
        
        if token:
            # Authenticated user
            try:
                jwt_data = jwt.decode(token, os.getenv('SECRET_KEY'), algorithms=["HS256"])
                user_id = jwt_data.get('user_id')
                cart = Cart.query.filter_by(user_id=user_id).first()
                if not cart:
                    cart = Cart(user_id=user_id)
                    db.session.add(cart)
                    db.session.flush()
            except:
                pass  # Invalid token, treat as guest
        
        if not cart:
            # Guest user
            if 'cart_session_id' not in session:
                session['cart_session_id'] = str(uuid.uuid4())
            
            session_id = session['cart_session_id']
            cart = Cart.query.filter_by(session_id=session_id).first()
            if not cart:
                cart = Cart(session_id=session_id)
                db.session.add(cart)
                db.session.flush()
        
        # Add/update cart item
        cart_item = CartItem.query.filter_by(
            cart_id=cart.id, 
            product_id=product_id
        ).first()

        if cart_item:
            cart_item.quantity += quantity
            cart_item.updated_at = datetime.utcnow()
        else:
            cart_item = CartItem(
                cart_id=cart.id,
                product_id=product_id,
                quantity=quantity,
                price_at_addition=product.price
            )
            db.session.add(cart_item)

        db.session.commit()

        return jsonify({
            'message': 'Product added to cart',
            'cart_item': {
                'product_id': product_id,
                'quantity': cart_item.quantity,
                'price': str(cart_item.price_at_addition)
            }
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
    





@cart_bp.route('/cart', methods=['GET'])
def view_cart():
    try:
        cart = None
        
        # Check if user is authenticated
        token = request.headers.get('Authorization')

        if token is not None and token.startswith('Bearer '):
            token = token[7:]
        
        if token:
            # Authenticated user - find cart by user_id
            try:
                data = jwt.decode(token, os.getenv('SECRET_KEY'), algorithms=["HS256"])
                user_id = data.get('user_id')
                cart = Cart.query.filter_by(user_id=user_id).first()
            except jwt.ExpiredSignatureError:
                return jsonify({'error': 'Token expired'}), 401
            except jwt.InvalidTokenError:
                return jsonify({'error': 'Invalid token'}), 401
        else:
            # Guest user - find cart by session_id
            session_id = session.get('cart_session_id')
            if session_id:
                cart = Cart.query.filter_by(session_id=session_id).first()
        
        # Handle empty cart
        if not cart or not cart.items:
            return jsonify({
                'message': 'Cart is empty',
                'items': [],
                'total': '0.00'
            }), 200
        
        # Build cart items response
        cart_items = []
        total = 0
        
        for item in cart.items:
            subtotal = item.subtotal
            total += subtotal
            
            cart_items.append({
                'id': item.id,
                'product_id': item.product_id,
                'product_name': item.product.name,
                'quantity': item.quantity,
                'price': str(item.price_at_addition),
                'subtotal': str(subtotal)
            })
        
        return jsonify({
            'cart_id': cart.id,
            'items': cart_items,
            'total': str(total),
            'item_count': len(cart_items)
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    



@cart_bp.route('/cart/clear', methods=['DELETE'])
def clear_cart():
    try:
        # Determine cart: authenticated user or guest
        cart = None
        token = request.headers.get('Authorization', '').replace('Bearer ', '').strip()
        
        if token:
            # Authenticated user
            try:
                jwt_data = jwt.decode(token, os.getenv('SECRET_KEY'), algorithms=["HS256"])
                user_id = jwt_data.get('user_id')
                cart = Cart.query.filter_by(user_id=user_id).first()
            except:
                pass  # Invalid token, treat as guest
        
        if not cart:
            # Guest user
            if 'cart_session_id' in session:
                session_id = session['cart_session_id']
                cart = Cart.query.filter_by(session_id=session_id).first()
        
        # If no cart found, return success (nothing to clear)
        if not cart:
            return jsonify({'message': 'Cart is already empty'}), 200
        
        # Get count before deletion for response
        items_count = CartItem.query.filter_by(cart_id=cart.id).count()
        
        # Delete all cart items
        CartItem.query.filter_by(cart_id=cart.id).delete()
        
        db.session.commit()

        return jsonify({
            'message': 'Cart cleared successfully',
            'cleared_items_count': items_count
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
    


@cart_bp.route('/cart/increment', methods=['POST'])
def increment_cart_item():
    try:
        data = request.get_json()
        product_id = data.get('product_id')

        # Validate
        if not product_id:
            return jsonify({'error': 'Product ID is required'}), 400
        
        # Check if product exists
        product = Product.query.get(product_id)
        if not product:
            return jsonify({'error': 'Product not found'}), 404
        
        # Determine cart: authenticated user or guest
        cart = None
        token = request.headers.get('Authorization', '').replace('Bearer ', '').strip()
        
        if token:
            # Authenticated user
            try:
                jwt_data = jwt.decode(token, os.getenv('SECRET_KEY'), algorithms=["HS256"])
                user_id = jwt_data.get('user_id')
                cart = Cart.query.filter_by(user_id=user_id).first()
            except:
                pass  # Invalid token, treat as guest
        
        if not cart:
            # Guest user
            if 'cart_session_id' in session:
                session_id = session['cart_session_id']
                cart = Cart.query.filter_by(session_id=session_id).first()
        
        # If no cart found, return error
        if not cart:
            return jsonify({'error': 'Cart not found'}), 404
        
        # Find the cart item
        cart_item = CartItem.query.filter_by(
            cart_id=cart.id, 
            product_id=product_id
        ).first()

        if not cart_item:
            return jsonify({'error': 'Product not found in cart'}), 404
        
        # Increment quantity by 1
        cart_item.quantity += 1
        cart_item.updated_at = datetime.utcnow()
        
        db.session.commit()

        return jsonify({
            'message': 'Product quantity incremented',
            'cart_item': {
                'product_id': product_id,
                'quantity': cart_item.quantity,
                'price': str(cart_item.price_at_addition)
            }
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
    


@cart_bp.route('/cart/decrement', methods=['POST'])
def decrement_cart_item():
    try:
        data = request.get_json()
        product_id = data.get('product_id')

        # Validate
        if not product_id:
            return jsonify({'error': 'Product ID is required'}), 400
        
        # Check if product exists
        product = Product.query.get(product_id)
        if not product:
            return jsonify({'error': 'Product not found'}), 404
        
        # Determine cart: authenticated user or guest
        cart = None
        token = request.headers.get('Authorization', '').replace('Bearer ', '').strip()
        
        if token:
            # Authenticated user
            try:
                jwt_data = jwt.decode(token, os.getenv('SECRET_KEY'), algorithms=["HS256"])
                user_id = jwt_data.get('user_id')
                cart = Cart.query.filter_by(user_id=user_id).first()
            except:
                pass  # Invalid token, treat as guest
        
        if not cart:
            # Guest user
            if 'cart_session_id' in session:
                session_id = session['cart_session_id']
                cart = Cart.query.filter_by(session_id=session_id).first()
        
        # If no cart found, return error
        if not cart:
            return jsonify({'error': 'Cart not found'}), 404
        
        # Find the cart item
        cart_item = CartItem.query.filter_by(
            cart_id=cart.id, 
            product_id=product_id
        ).first()

        if not cart_item:
            return jsonify({'error': 'Product not found in cart'}), 404
        
        # Decrement quantity by 1, but don't go below 1
        if cart_item.quantity > 1:
            cart_item.quantity -= 1
            cart_item.updated_at = datetime.utcnow()
            message = 'Product quantity decremented'
        else:
            # If quantity is 1, remove the item from cart
            db.session.delete(cart_item)
            message = 'Product removed from cart (quantity was 1)'
        
        db.session.commit()

        response_data = {
            'message': message,
        }

        # Only include cart_item details if it still exists (wasn't deleted)
        if cart_item.quantity > 0:
            response_data['cart_item'] = {
                'product_id': product_id,
                'quantity': cart_item.quantity,
                'price': str(cart_item.price_at_addition)
            }
        else:
            response_data['removed_product_id'] = product_id

        return jsonify(response_data), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500