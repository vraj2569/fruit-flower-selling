from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from config import Config
from database import db, init_db
from models import User, Category, Product, CartItem, Order, OrderItem, ContactMessage
import os

# Initialize Flask App
app = Flask(__name__)
app.config.from_object(Config)

# Initialize Database
db.init_app(app)

# Initialize Login Manager
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please login to access this page.'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Helper function for file uploads
def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in Config.ALLOWED_EXTENSIONS

# Create database tables
with app.app_context():
    db.create_all()
    
    # Create admin user if not exists
    admin = User.query.filter_by(username='admin').first()
    if not admin:
        admin = User(
            username='admin',
            email='admin@example.com',
            is_admin=True
        )
        admin.set_password('admin123')
        db.session.add(admin)
        db.session.commit()
        print("[OK] Admin user created: admin / admin123")
    
    # Create default categories if not exist
    if Category.query.count() == 0:
        categories = [
            Category(name='Fresh Fruits', description='Fresh and organic fruits', category_type='fruit'),
            Category(name='Exotic Fruits', description='Rare and exotic fruits', category_type='fruit'),
            Category(name='Fresh Flowers', description='Beautiful fresh flowers', category_type='flower'),
            Category(name='Bouquets', description='Flower bouquets for all occasions', category_type='flower'),
        ]
        db.session.add_all(categories)
        db.session.commit()
        print("[OK] Default categories created!")
    
    # Create sample products if not exist
    if Product.query.count() == 0:
        products = [
            Product(name='Fresh Apples', description='Crispy red apples from organic farms', 
                   price=4.99, stock=100, product_type='fruit', category_id=1, is_featured=True),
            Product(name='Banana Bundle', description='Fresh yellow bananas', 
                   price=2.99, stock=150, product_type='fruit', category_id=1),
            Product(name='Orange Pack', description='Juicy oranges rich in Vitamin C', 
                   price=5.99, stock=80, product_type='fruit', category_id=1, is_featured=True),
            Product(name='Mango Box', description='Sweet tropical mangoes', 
                   price=8.99, stock=50, product_type='fruit', category_id=2),
            Product(name='Red Roses Bouquet', description='Beautiful red roses for your loved ones', 
                   price=29.99, stock=30, product_type='flower', category_id=4, is_featured=True),
            Product(name='Sunflower Bunch', description='Bright and cheerful sunflowers', 
                   price=19.99, stock=40, product_type='flower', category_id=3),
            Product(name='Mixed Flower Bouquet', description='Colorful mixed flower arrangement', 
                   price=39.99, stock=25, product_type='flower', category_id=4, is_featured=True),
            Product(name='Tulips Collection', description='Elegant tulips in various colors', 
                   price=24.99, stock=35, product_type='flower', category_id=3),
        ]
        db.session.add_all(products)
        db.session.commit()
        print("[OK] Sample products created!")


# ====================== PUBLIC ROUTES ======================

@app.route('/')
def index():
    """Home page"""
    featured_products = Product.query.filter_by(is_featured=True, is_active=True).limit(8).all()
    fruits = Product.query.filter_by(product_type='fruit', is_active=True).limit(4).all()
    flowers = Product.query.filter_by(product_type='flower', is_active=True).limit(4).all()
    categories = Category.query.all()
    return render_template('index.html', 
                         featured_products=featured_products,
                         fruits=fruits,
                         flowers=flowers,
                         categories=categories)


@app.route('/products')
def products():
    """All products page"""
    product_type = request.args.get('type', 'all')
    category_id = request.args.get('category')
    search = request.args.get('search', '')
    
    query = Product.query.filter_by(is_active=True)
    
    if product_type != 'all':
        query = query.filter_by(product_type=product_type)
    
    if category_id:
        query = query.filter_by(category_id=category_id)
    
    if search:
        query = query.filter(Product.name.ilike(f'%{search}%'))
    
    products = query.all()
    categories = Category.query.all()
    
    return render_template('products.html', 
                         products=products, 
                         categories=categories,
                         current_type=product_type,
                         current_category=category_id,
                         search=search)


@app.route('/product/<int:product_id>')
def product_detail(product_id):
    """Single product detail page"""
    product = Product.query.get_or_404(product_id)
    related_products = Product.query.filter_by(
        product_type=product.product_type, 
        is_active=True
    ).filter(Product.id != product_id).limit(4).all()
    return render_template('product_detail.html', product=product, related_products=related_products)


# ====================== AUTHENTICATION ROUTES ======================

@app.route('/register', methods=['GET', 'POST'])
def register():
    """User registration"""
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        phone = request.form.get('phone')
        address = request.form.get('address')
        
        # Validation
        if not all([username, email, password]):
            flash('Please fill in all required fields.', 'error')
            return redirect(url_for('register'))
        
        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return redirect(url_for('register'))
        
        if User.query.filter_by(username=username).first():
            flash('Username already exists.', 'error')
            return redirect(url_for('register'))
        
        if User.query.filter_by(email=email).first():
            flash('Email already registered.', 'error')
            return redirect(url_for('register'))
        
        # Create new user
        user = User(
            username=username,
            email=email,
            phone=phone,
            address=address
        )
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login"""
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        remember = request.form.get('remember', False)
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user, remember=remember)
            flash(f'Welcome back, {user.username}!', 'success')
            
            next_page = request.args.get('next')
            if next_page:
                return redirect(next_page)
            
            if user.is_admin:
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('index'))
        else:
            flash('Invalid username or password.', 'error')
    
    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    """User logout"""
    logout_user()
    flash('You have been logged out.', 'success')
    return redirect(url_for('index'))


# ====================== CART ROUTES ======================

@app.route('/cart')
@login_required
def cart():
    """Shopping cart page"""
    cart_items = CartItem.query.filter_by(user_id=current_user.id).all()
    total = sum(item.product.final_price * item.quantity for item in cart_items)
    return render_template('cart.html', cart_items=cart_items, total=total)


@app.route('/add-to-cart/<int:product_id>', methods=['POST'])
@login_required
def add_to_cart(product_id):
    """Add product to cart"""
    product = Product.query.get_or_404(product_id)
    quantity = int(request.form.get('quantity', 1))
    
    # Check if product already in cart
    cart_item = CartItem.query.filter_by(
        user_id=current_user.id, 
        product_id=product_id
    ).first()
    
    if cart_item:
        cart_item.quantity += quantity
    else:
        cart_item = CartItem(
            user_id=current_user.id,
            product_id=product_id,
            quantity=quantity
        )
        db.session.add(cart_item)
    
    db.session.commit()
    flash(f'{product.name} added to cart!', 'success')
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        cart_count = CartItem.query.filter_by(user_id=current_user.id).count()
        return jsonify({'success': True, 'cart_count': cart_count})
    
    return redirect(request.referrer or url_for('products'))


@app.route('/update-cart/<int:item_id>', methods=['POST'])
@login_required
def update_cart(item_id):
    """Update cart item quantity"""
    cart_item = CartItem.query.get_or_404(item_id)
    
    if cart_item.user_id != current_user.id:
        flash('Unauthorized action.', 'error')
        return redirect(url_for('cart'))
    
    quantity = int(request.form.get('quantity', 1))
    
    if quantity <= 0:
        db.session.delete(cart_item)
    else:
        cart_item.quantity = quantity
    
    db.session.commit()
    flash('Cart updated!', 'success')
    return redirect(url_for('cart'))


@app.route('/remove-from-cart/<int:item_id>')
@login_required
def remove_from_cart(item_id):
    """Remove item from cart"""
    cart_item = CartItem.query.get_or_404(item_id)
    
    if cart_item.user_id != current_user.id:
        flash('Unauthorized action.', 'error')
        return redirect(url_for('cart'))
    
    db.session.delete(cart_item)
    db.session.commit()
    flash('Item removed from cart!', 'success')
    return redirect(url_for('cart'))


# ====================== CHECKOUT & ORDER ROUTES ======================

@app.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    """Checkout page"""
    cart_items = CartItem.query.filter_by(user_id=current_user.id).all()
    
    if not cart_items:
        flash('Your cart is empty!', 'error')
        return redirect(url_for('products'))
    
    total = sum(item.product.final_price * item.quantity for item in cart_items)
    
    if request.method == 'POST':
        shipping_address = request.form.get('address')
        phone = request.form.get('phone')
        payment_method = request.form.get('payment_method', 'cod')
        notes = request.form.get('notes')
        
        if not all([shipping_address, phone]):
            flash('Please fill in all required fields.', 'error')
            return redirect(url_for('checkout'))
        
        # Create order
        order = Order(
            user_id=current_user.id,
            total_amount=total,
            shipping_address=shipping_address,
            phone=phone,
            payment_method=payment_method,
            notes=notes
        )
        db.session.add(order)
        db.session.flush()
        
        # Create order items
        for cart_item in cart_items:
            order_item = OrderItem(
                order_id=order.id,
                product_id=cart_item.product_id,
                quantity=cart_item.quantity,
                price=cart_item.product.final_price
            )
            db.session.add(order_item)
            
            # Update product stock
            cart_item.product.stock -= cart_item.quantity
            
            # Remove from cart
            db.session.delete(cart_item)
        
        db.session.commit()
        flash(f'Order #{order.id} placed successfully!', 'success')
        return redirect(url_for('order_success', order_id=order.id))
    
    return render_template('checkout.html', cart_items=cart_items, total=total)


@app.route('/order-success/<int:order_id>')
@login_required
def order_success(order_id):
    """Order success page"""
    order = Order.query.get_or_404(order_id)
    if order.user_id != current_user.id:
        flash('Unauthorized access.', 'error')
        return redirect(url_for('index'))
    return render_template('order_success.html', order=order)


@app.route('/orders')
@login_required
def orders():
    """User orders page"""
    user_orders = Order.query.filter_by(user_id=current_user.id).order_by(Order.created_at.desc()).all()
    return render_template('orders.html', orders=user_orders)


# ====================== ADMIN ROUTES ======================

@app.route('/admin')
@login_required
def admin_dashboard():
    """Admin dashboard"""
    if not current_user.is_admin:
        flash('Access denied. Admin only.', 'error')
        return redirect(url_for('index'))
    
    total_products = Product.query.count()
    total_orders = Order.query.count()
    total_users = User.query.count()
    recent_orders = Order.query.order_by(Order.created_at.desc()).limit(10).all()
    total_revenue = db.session.query(db.func.sum(Order.total_amount)).scalar() or 0
    
    return render_template('admin/dashboard.html',
                         total_products=total_products,
                         total_orders=total_orders,
                         total_users=total_users,
                         recent_orders=recent_orders,
                         total_revenue=total_revenue)


@app.route('/admin/add-product', methods=['GET', 'POST'])
@login_required
def add_product():
    """Add new product"""
    if not current_user.is_admin:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    categories = Category.query.all()
    
    if request.method == 'POST':
        name = request.form.get('name')
        description = request.form.get('description')
        price = float(request.form.get('price', 0))
        discount_price = request.form.get('discount_price')
        stock = int(request.form.get('stock', 0))
        product_type = request.form.get('product_type')
        category_id = request.form.get('category_id')
        is_featured = request.form.get('is_featured') == 'on'
        
        # Handle image upload
        image_filename = None
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                # Add timestamp to filename to avoid duplicates
                import time
                filename = f"{int(time.time())}_{filename}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                image_filename = filename
        
        product = Product(
            name=name,
            description=description,
            price=price,
            discount_price=float(discount_price) if discount_price else None,
            stock=stock,
            product_type=product_type,
            category_id=category_id if category_id else None,
            image=image_filename,
            is_featured=is_featured
        )
        
        db.session.add(product)
        db.session.commit()
        
        flash(f'Product "{name}" added successfully!', 'success')
        return redirect(url_for('admin_dashboard'))
    
    return render_template('admin/add_product.html', categories=categories)


@app.route('/admin/edit-product/<int:product_id>', methods=['GET', 'POST'])
@login_required
def edit_product(product_id):
    """Edit product"""
    if not current_user.is_admin:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    product = Product.query.get_or_404(product_id)
    categories = Category.query.all()
    
    if request.method == 'POST':
        product.name = request.form.get('name')
        product.description = request.form.get('description')
        product.price = float(request.form.get('price', 0))
        discount_price = request.form.get('discount_price')
        product.discount_price = float(discount_price) if discount_price else None
        product.stock = int(request.form.get('stock', 0))
        product.product_type = request.form.get('product_type')
        product.category_id = request.form.get('category_id') or None
        product.is_featured = request.form.get('is_featured') == 'on'
        product.is_active = request.form.get('is_active') == 'on'
        
        # Handle image upload
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                import time
                filename = f"{int(time.time())}_{filename}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                product.image = filename
        
        db.session.commit()
        flash(f'Product "{product.name}" updated!', 'success')
        return redirect(url_for('admin_dashboard'))
    
    return render_template('admin/add_product.html', product=product, categories=categories)


@app.route('/admin/delete-product/<int:product_id>')
@login_required
def delete_product(product_id):
    """Delete product"""
    if not current_user.is_admin:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    product = Product.query.get_or_404(product_id)
    db.session.delete(product)
    db.session.commit()
    
    flash(f'Product deleted!', 'success')
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/update-order/<int:order_id>', methods=['POST'])
@login_required
def update_order_status(order_id):
    """Update order status"""
    if not current_user.is_admin:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    order = Order.query.get_or_404(order_id)
    order.status = request.form.get('status')
    db.session.commit()
    
    flash(f'Order #{order.id} status updated!', 'success')
    return redirect(url_for('admin_dashboard'))


# ====================== API ROUTES ======================

@app.route('/api/cart-count')
@login_required
def cart_count():
    """Get cart item count"""
    count = CartItem.query.filter_by(user_id=current_user.id).count()
    return jsonify({'count': count})


# ====================== ERROR HANDLERS ======================

@app.errorhandler(404)
def page_not_found(e):
    return render_template('404.html'), 404


@app.errorhandler(500)
def internal_error(e):
    db.session.rollback()
    return render_template('500.html'), 500


# ====================== CONTEXT PROCESSORS ======================

@app.context_processor
def utility_processor():
    """Make cart count available in all templates"""
    def get_cart_count():
        if current_user.is_authenticated:
            return CartItem.query.filter_by(user_id=current_user.id).count()
        return 0
    return dict(get_cart_count=get_cart_count)


# ====================== RUN APPLICATION ======================

if __name__ == '__main__':
    # Ensure upload folder exists
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    
    print("\n" + "="*50)
    print("Fruit & Flower Shop Started!")
    print("="*50)
    print("Open: http://127.0.0.1:5000")
    print("Admin: admin / admin123")
    print("="*50 + "\n")
    
    app.run(debug=True, port=5000)