from flask import Blueprint

def register_blueprints(app):
    from .auth_routes import auth_bp
    from .product_routes import product_bp
    from .cart_routes import cart_bp
    from .order_routes import orders_bp
    from .asset_routes import asset_bp
    
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(product_bp, url_prefix='/api')
    app.register_blueprint(cart_bp,url_prefix='/api')
    app.register_blueprint(orders_bp,url_prefix='/api')
    app.register_blueprint(asset_bp, url_prefix='/api')