# import blueprint
from flask import Blueprint, request,jsonify,session
from models import db, Product, CartItem,Cart, User, Order, OrderItem
import uuid
from datetime import datetime
import jwt
from middleware import token_required
import os
import stripe 
import json
stripe.api_key = os.getenv('STRIPE_SECRET_KEY')

orders_bp = Blueprint('orders',__name__)

@orders_bp.route('/orders/create', methods=['POST'])
@token_required  # Add this decorator
def create_order(current_user):  # Add current_user parameter
    try:
        # No need for manual token checking anymore!
        user_id = current_user.id
        
        # Get user's cart
        cart = Cart.query.filter_by(user_id=user_id).first()
        if not cart or not cart.items:
            return jsonify({'error': 'Your cart is empty'}), 400
        
        # Calculate total
        total_amount = sum(item.subtotal for item in cart.items)
        
        # Create order
        order = Order(
            user_id=user_id,
            total_amount=total_amount,
            status='pending'
        )
        db.session.add(order)
        db.session.flush()
        
        # Create order items from cart items
        for cart_item in cart.items:
            order_item = OrderItem(
                order_id=order.id,
                product_id=cart_item.product_id,
                quantity=cart_item.quantity,
                price=float(cart_item.price_at_addition)
            )
            db.session.add(order_item)
        
        # Clear cart after order creation
        CartItem.query.filter_by(cart_id=cart.id).delete()
        
        db.session.commit()
        
        return jsonify({
            'message': 'Order created successfully',
            'order': {
                'id': order.id,
                'total_amount': order.total_amount,
                'status': order.status,
                'created_at': order.created_at.isoformat()
            }
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
    



# order admin routes

# PATCH APPROVE: PATCH /orders/approve

@orders_bp.route('/orders/approve',methods=['PATCH'])
@token_required
def approve_order(current_user):

    try:
    
        print(current_user.role)

        if current_user.role != 'admin':
            return jsonify({
                'message':'You are not admin. You are not authorized to access this route'
            }), 403
        
        
        data = request.get_json()
        order_id = data.get('order_id')

        if not order_id:
            return jsonify({
                'message':'order_id is required'
            }) 
        
        # check if order exists

        order = Order.query.get(order_id)

        if not order:
            return jsonify({'message':'Order not found.'})
        
        if order.status == 'approved':
            return jsonify({
                'message' : 'Order is already approved'
            })

        # approve order

        order.status = 'approved'
        order.approved_by = current_user.id 
        order.approved_at = datetime.now()

        # commit

        db.session.commit()
            

        return jsonify({
            'message': 'Order approved successfully',
            'order': {
                'id': order.id,
                'status': order.status,
                'approved_by': order.approved_by,
                'total_amount': order.total_amount
            }
        }), 200
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
    

@orders_bp.route('/orders/pending', methods=['PATCH'])
@token_required
def pending_order(current_user):
    try:
        if current_user.role != 'admin':
            return jsonify({
                'message': 'You are not admin. You are not authorized to access this route'
            }), 403
        
        data = request.get_json()
        order_id = data.get('order_id')

        if not order_id:
            return jsonify({
                'message': 'order_id is required'
            }), 400  # Add status code
        
        # Check if order exists
        order = Order.query.get(order_id)

        if not order:
            return jsonify({'message': 'Order not found.'}), 404  # Add status code
        
        if order.status == 'pending':
            return jsonify({
                'message': 'Order is already pending'
            }), 400  # Add status code

        # Reject order
        order.status = 'pending'
        order.approved_by = None
        order.approved_at = datetime.now()  # Use utcnow() for consistency

        # Commit
        db.session.commit()
            
        return jsonify({
            'message': 'Order status has been changed to pending',
            'order': {
                'id': order.id,
                'status': order.status,
                'approved_by': order.approved_by,
                'total_amount': order.total_amount
            }
        }), 200
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@orders_bp.route('/orders/reject', methods=['PATCH'])
@token_required
def reject_order(current_user):
    try:
        if current_user.role != 'admin':
            return jsonify({
                'message': 'You are not admin. You are not authorized to access this route'
            }), 403
        
        data = request.get_json()
        order_id = data.get('order_id')

        if not order_id:
            return jsonify({
                'message': 'order_id is required'
            }), 400  # Add status code
        
        # Check if order exists
        order = Order.query.get(order_id)

        if not order:
            return jsonify({'message': 'Order not found.'}), 404  # Add status code
        
        if order.status == 'rejected':
            return jsonify({
                'message': 'Order is already rejected'
            }), 400  # Add status code

        # Reject order
        order.status = 'rejected'
        order.approved_by = None
        order.approved_at = datetime.now()  # Use utcnow() for consistency

        # Commit
        db.session.commit()
            
        return jsonify({
            'message': 'Order rejected successfully',
            'order': {
                'id': order.id,
                'status': order.status,
                'approved_by': order.approved_by,
                'total_amount': order.total_amount
            }
        }), 200
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
    

@orders_bp.route('/orders/<int:id>', methods=['GET'])
@token_required
def order_detail(current_user, id):
    try:
        # Get the order with relationships loaded
        order = Order.query.get(id)
        
        if not order:
            return jsonify({'message': 'Order not found'}), 404
        
        # Authorization check: Admin OR the customer who placed the order
        if current_user.role != 'admin' and order.user_id != current_user.id:
            return jsonify({
                'message': 'You are not authorized to view this order'
            }), 403
        
        # Build order items list with product details
        order_items = []
        for item in order.order_items:  # Using order_items relationship
            order_items.append({
                'id': item.id,
                'product_id': item.product_id,
                'product_name': item.product.name if item.product else 'Unknown',
                'product_description': item.product.description if item.product else None,
                'quantity': item.quantity,
                'price': item.price,
                'subtotal': item.subtotal  # Using the @property method
            })
        
        # Customer details (using user relationship)
        customer = {
            'id': order.user.id,
            'email': order.user.email,
            'role': order.user.role
        }
        
        # Approver details (using approver relationship)
        approver = None
        if order.approved_by and order.approver:
            approver = {
                'id': order.approver.id,
                'email': order.approver.email
            }
        
        return jsonify({
            'order': {
                'payment_status': order.payment_status,
                'id': order.id,
                'status': order.status,
                'total_amount': order.total_amount,
                'created_at': order.created_at.isoformat(),
                'approved_at': order.approved_at.isoformat() if order.approved_at else None,
                'customer': customer,
                'approved_by': approver,
                'items': order_items,
                'items_count': len(order_items),
            }
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    


@orders_bp.route('/orders/<int:order_id>/create-payment', methods=['POST'])
def create_payment_session(order_id):
    # Get the order
    order = Order.query.get(order_id)
    
    if not order:
        return jsonify({'error': 'Order not found'}), 404
    
    # Check if order is approved
    if order.status != 'approved':
        return jsonify({'error': 'Order must be approved before payment'}), 400
    
    # Check if already paid
    if order.payment_status == 'paid':
        return jsonify({'error': 'Order already paid'}), 400
    
    # Create Stripe checkout session
    try:
        checkout_session = stripe.checkout.Session.create(
            payment_method_types=['card'],
            line_items=[{
                'price_data': {
                    'currency': 'inr',
                    'product_data': {
                        'name': f'Order #{order.id}',
                    },
                    'unit_amount': int(order.total_amount * 100),
                },
                'quantity': 1,
            }],
            mode='payment',
            billing_address_collection='required',
            phone_number_collection={'enabled': True},
            customer_email=order.user.email,
            success_url='http://localhost:3000/payment-success?order_id=' + str(order.id),
            cancel_url='http://localhost:3000/payment-cancelled',
            metadata={'order_id': order.id}
        )
        
        return jsonify({
            'checkout_url': checkout_session.url,
            'session_id': checkout_session.id
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    

@orders_bp.route('/webhooks/stripe', methods=['POST'])
def stripe_webhook():
    payload = request.data
    
    try:
        event = stripe.Event.construct_from(
            json.loads(payload), stripe.api_key
        )
    except Exception as e:
        return jsonify({'error': str(e)}), 400
    
    # Handle the checkout.session.completed event
    if event['type'] == 'checkout.session.completed':
        session = event['data']['object']
        order_id = session['metadata']['order_id']
        
        # Update order to paid
        order = Order.query.get(order_id)
        if order:
            order.payment_status = 'paid'
            db.session.commit()
            print(f"✅ Order {order_id} marked as paid!")
    
    return jsonify({'status': 'success'}), 200