from models import Cart, CartItem, db

def merge_carts(user_id, session_id):
    print(f"User ID: {user_id}, Session ID: {session_id}")
    
    guest_cart = Cart.query.filter_by(session_id=session_id).first()
    user_cart = Cart.query.filter_by(user_id=user_id).first()
    
    if not guest_cart:
        return
    
    if not user_cart:
        guest_cart.user_id = user_id
        guest_cart.session_id = None
        db.session.commit()
        return
    
    # Merge items
    for guest_item in guest_cart.items:
        user_item = CartItem.query.filter_by(
            cart_id=user_cart.id,
            product_id=guest_item.product_id
        ).first()
        
        if user_item:
            user_item.quantity += guest_item.quantity
            print(f"Merged: Product {guest_item.product_id}")
        else:
            # CREATE NEW item instead of moving
            new_item = CartItem(
                cart_id=user_cart.id,
                product_id=guest_item.product_id,
                quantity=guest_item.quantity,
                price_at_addition=guest_item.price_at_addition
            )
            db.session.add(new_item)
            print(f"Created new: Product {guest_item.product_id}")
    
    db.session.delete(guest_cart)  # This deletes guest items too (cascade)
    db.session.commit()
    print("Merge complete!")