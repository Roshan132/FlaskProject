from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

product_assets = db.Table('product_assets',
    db.Column('product_id', db.Integer, db.ForeignKey('products.id'), primary_key=True),
    db.Column('asset_id', db.Integer, db.ForeignKey('assets.id'), primary_key=True)
)

class Product(db.Model):
    __tablename__ = 'products'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True)
    price = db.Column(db.Float, nullable=False)
    stock = db.Column(db.Integer, default=0)
    currency = db.Column(db.String(3), default='INR')
    category = db.Column(db.String(50), default='General')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # 2. Add the relationship
    assets = db.relationship('Asset', secondary=product_assets, lazy='subquery',
        backref=db.backref('products', lazy=True))
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'price': self.price,
            'stock': self.stock,
            'currency': self.currency,
            'category': self.category,
            'created_at': self.created_at.isoformat(),
            # 3. Add the IDs as requested
            'asset_ids': [asset.id for asset in self.assets],
            # I'm also adding the full asset objects so your frontend can actually display the images later
            'assets': [asset.to_dict() for asset in self.assets]
        }


class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer,primary_key=True)
    email = db.Column(db.String(100),nullable=False)
    password = db.Column(db.String(100),nullable=True)
    role = db.Column(db.String(20), default='customer')

    def to_dict(self):
        return {
            'id' : self.id,
            'email' : self.email,
            'password':self.password,
            'role':self.role
        }



class Cart(db.Model):
    __tablename__="carts"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, unique=True)
    
    # For guest users - using session identifier
    session_id = db.Column(db.String(255), nullable=True, unique=True, index=True)
    
    created_at = db.Column(db.DateTime, default=datetime.now, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.utcnow, nullable=False)
    
    # Relationships
    user = db.relationship('User', backref=db.backref('cart', uselist=False, lazy=True))
    items = db.relationship('CartItem', backref='cart', lazy=True, cascade='all, delete-orphan')

    __table_args__ = (
        db.CheckConstraint(
            '(user_id IS NOT NULL AND session_id IS NULL) OR (user_id IS NULL AND session_id IS NOT NULL)',
            name='check_user_or_session'
        ),
    )

class CartItem(db.Model):
    __tablename__ = 'cart_items'
    
    id = db.Column(db.Integer, primary_key=True)
    
    cart_id = db.Column(db.Integer, db.ForeignKey('carts.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    
    quantity = db.Column(db.Integer, nullable=False, default=1)
    
    # Store price at the time of adding to cart (price snapshot)
    # This prevents issues if product price changes later
    price_at_addition = db.Column(db.Numeric(10, 2), nullable=False)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Relationships
    product = db.relationship('Product', backref='cart_items', lazy=True)
    
    # Constraints
    __table_args__ = (
        # Ensure same product isn't added twice to the same cart
        db.UniqueConstraint('cart_id', 'product_id', name='unique_cart_product'),
        # Ensure quantity is positive
        db.CheckConstraint('quantity > 0', name='check_positive_quantity'),
    )
    
    def __repr__(self):
        return f'<CartItem cart_id={self.cart_id} product_id={self.product_id} quantity={self.quantity}>'
    
    @property
    def subtotal(self):
        """Calculate subtotal for this cart item"""
        return self.price_at_addition * self.quantity
    

class Order(db.Model):
    __tablename__ = 'orders'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    total_amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default='pending')  # pending/approved/rejected
    approved_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    approved_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    user = db.relationship('User', foreign_keys=[user_id], backref='orders')
    approver = db.relationship('User', foreign_keys=[approved_by])
    order_items = db.relationship('OrderItem', backref='order', cascade='all, delete-orphan')

    # payment status

    payment_status = db.Column(db.String(20),default='unpaid')







class OrderItem(db.Model):
    __tablename__ = 'order_items'
    
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Float, nullable=False)  # Price at time of order
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    product = db.relationship('Product', backref='order_items')
    
    @property
    def subtotal(self):
        return self.price * self.quantity
    


class Asset(db.Model):
    __tablename__ = 'assets'
    
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False)
    url = db.Column(db.String(500), nullable=False)
    mime_type = db.Column(db.String(100), nullable=True)
    size = db.Column(db.Integer, nullable=True)  # size in bytes
    bucket = db.Column(db.String(100), default='ecommerce-media')
    uploaded_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    uploader = db.relationship('User', backref='uploaded_assets')
    
    def to_dict(self):
        return {
            'id': self.id,
            'filename': self.filename,
            'url': self.url,
            'mime_type': self.mime_type,
            'size': self.size,
            'uploaded_by': self.uploaded_by,
            'created_at': self.created_at.isoformat()
        }