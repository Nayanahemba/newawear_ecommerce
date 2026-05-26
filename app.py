import os
import hmac
import hashlib
import base64
import uuid
from datetime import datetime
from flask import (Flask, render_template, request, redirect, url_for,
                   flash, session, jsonify, abort)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import re

# ---------------------------------------------------------------------------
# App & DB setup
# ---------------------------------------------------------------------------
app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'newawear-secret-2024-boutique')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///newawear.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# ---------------------------------------------------------------------------
# eSewa configuration (TEST / RC environment)
# ---------------------------------------------------------------------------
ESEWA_PRODUCT_CODE = "EPAYTEST"
ESEWA_SECRET_KEY   = "8gBm/:&EnhH.1/q"          # eSewa test secret
ESEWA_ENDPOINT     = "https://rc-epay.esewa.com.np/api/epay/main/v2/form"
ESEWA_VERIFY_URL   = "https://rc-epay.esewa.com.np/api/epay/transaction/status/"
BASE_URL           = "http://127.0.0.1:5000"


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
class User(db.Model):
    id            = db.Column(db.Integer, primary_key=True)
    name          = db.Column(db.String(120), nullable=False)
    email         = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    is_admin      = db.Column(db.Boolean, default=False)
    created_at    = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, pw):
        self.password_hash = generate_password_hash(pw)

    def check_password(self, pw):
        return check_password_hash(self.password_hash, pw)


class Product(db.Model):
    id          = db.Column(db.Integer, primary_key=True)
    name        = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    price       = db.Column(db.Float, nullable=False)
    stock       = db.Column(db.Integer, nullable=False, default=0)
    image_url   = db.Column(db.String(500), nullable=False)
    category    = db.Column(db.String(100), default='Traditional')
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)


class Order(db.Model):
    id              = db.Column(db.Integer, primary_key=True)
    user_id         = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    transaction_uuid= db.Column(db.String(100), unique=True, nullable=False)
    total_amount    = db.Column(db.Float, nullable=False)
    tax_amount      = db.Column(db.Float, nullable=False, default=0)
    status          = db.Column(db.String(50), default='pending')  # pending/paid/failed
    created_at      = db.Column(db.DateTime, default=datetime.utcnow)
    items           = db.relationship('OrderItem', backref='order', lazy=True)
    user            = db.relationship('User', backref='orders')


class OrderItem(db.Model):
    id         = db.Column(db.Integer, primary_key=True)
    order_id   = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    quantity   = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Float, nullable=False)
    product    = db.relationship('Product')


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def current_user():
    uid = session.get('user_id')
    if uid:
        return User.query.get(uid)
    return None


def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('user_id'):
            flash('Please log in to continue.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        user = current_user()
        if not user or not user.is_admin:
            abort(403)
        return f(*args, **kwargs)
    return decorated


def get_cart():
    return session.get('cart', {})   # {str(product_id): qty}


def cart_count():
    return sum(get_cart().values())


def cart_total():
    cart = get_cart()
    total = 0.0
    for pid, qty in cart.items():
        p = Product.query.get(int(pid))
        if p:
            total += p.price * qty
    return round(total, 2)


def generate_esewa_signature(total_amount, transaction_uuid, product_code):
    message = f"total_amount={total_amount},transaction_uuid={transaction_uuid},product_code={product_code}"
    secret  = ESEWA_SECRET_KEY.encode('utf-8')
    h       = hmac.new(secret, message.encode('utf-8'), hashlib.sha256)
    return base64.b64encode(h.digest()).decode('utf-8')


app.jinja_env.globals.update(cart_count=cart_count, current_user=current_user)


# ---------------------------------------------------------------------------
# Seed data
# ---------------------------------------------------------------------------
def seed_database():
    if Product.query.first():
        return
    products = [
        Product(
            name="Haku Patasi",
            description="The quintessential Newari dress — a black cotton sari with a red border. Worn during festivals and everyday life alike, it embodies the timeless elegance of Newar women.",
            price=2499,
            stock=15,
            image_url="https://images.unsplash.com/photo-1610030469983-98e550d6193c?w=600&q=80",
            category="Sari"
        ),
        Product(
            name="Newari Silk Haku",
            description="A luxurious silk version of the traditional Haku Patasi, perfect for weddings and Jatras. The sheen of silk adds a regal touch to this classic design.",
            price=5999,
            stock=8,
            image_url="https://images.unsplash.com/photo-1583391733956-3750e0ff4e8b?w=600&q=80",
            category="Sari"
        ),
        Product(
            name="Embroidered Gunyu Cholo",
            description="A vibrant blouse adorned with traditional Newari embroidery. Paired beautifully with any sari, this cholo features intricate floral motifs in gold thread.",
            price=1899,
            stock=20,
            image_url="https://images.unsplash.com/photo-1617627143750-d86bc21e42bb?w=600&q=80",
            category="Blouse"
        ),
        Product(
            name="Dhaka Weave Kurta",
            description="A breathable kurta crafted from handwoven Dhaka fabric — Nepal's pride. Each piece is unique, with geometric patterns that tell stories of Himalayan heritage.",
            price=3200,
            stock=12,
            image_url="https://images.unsplash.com/photo-1594938298603-c8148c4b4457?w=600&q=80",
            category="Kurta"
        ),
        Product(
            name="Festive Patasi Set",
            description="Complete Newari attire for festivals — includes the Haku sari, matching blouse, and a traditional shawl. Ready-to-wear for Indra Jatra or Dashain.",
            price=7500,
            stock=5,
            image_url="https://images.unsplash.com/photo-1602910344008-22f323cc1817?w=600&q=80",
            category="Set"
        ),
        Product(
            name="Pashmina Shawl",
            description="A soft, warm pashmina shawl in deep burgundy, traditionally worn draped over the shoulder. Handspun from the finest Himalayan wool.",
            price=4200,
            stock=0,
            image_url="https://images.unsplash.com/photo-1558171813-f2f2b60ce8ff?w=600&q=80",
            category="Accessories"
        ),
        Product(
            name="Dhaka Topi Set",
            description="Traditional Newari men's attire — Dhaka topi paired with a matching vest. A celebration of Nepal's national dress in vibrant handwoven patterns.",
            price=2800,
            stock=18,
            image_url="https://images.unsplash.com/photo-1607082348824-0a96f2a4b9da?w=600&q=80",
            category="Menswear"
        ),
        Product(
            name="Cotton Patasi (Daily Wear)",
            description="A lightweight, everyday cotton Haku Patasi for comfort without compromising tradition. Soft, breathable, and elegantly simple.",
            price=1599,
            stock=25,
            image_url="https://images.unsplash.com/photo-1581044777550-4cfa60707c03?w=600&q=80",
            category="Sari"
        ),
    ]
    db.session.add_all(products)

    admin = User(name="Admin", email="admin@newawear.com", is_admin=True)
    admin.set_password("admin123")
    db.session.add(admin)
    db.session.commit()
    print("✓ Database seeded with products and admin account.")


# ---------------------------------------------------------------------------
# Context processor
# ---------------------------------------------------------------------------
@app.context_processor
def inject_globals():
    return dict(cart_count=cart_count(), current_user=current_user())


# ---------------------------------------------------------------------------
# Public routes
# ---------------------------------------------------------------------------
@app.route('/')
def index():
    featured  = Product.query.order_by(Product.created_at.desc()).limit(4).all()
    all_prods = Product.query.all()
    categories = list({p.category for p in all_prods})
    return render_template('index.html', featured=featured,
                           all_products=all_prods, categories=categories)


@app.route('/products')
def products():
    cat    = request.args.get('category', '')
    search = request.args.get('search', '')
    query  = Product.query
    if cat:
        query = query.filter_by(category=cat)
    if search:
        query = query.filter(Product.name.ilike(f'%{search}%'))
    all_prods  = query.all()
    categories = [r[0] for r in db.session.query(Product.category).distinct()]
    return render_template('products.html', products=all_prods,
                           categories=categories, selected_cat=cat, search=search)


@app.route('/product/<int:pid>')
def product_detail(pid):
    p = Product.query.get_or_404(pid)
    related = Product.query.filter(Product.category == p.category,
                                   Product.id != p.id).limit(3).all()
    return render_template('product.html', product=p, related=related)


# ---------------------------------------------------------------------------
# Auth routes
# ---------------------------------------------------------------------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if session.get('user_id'):
        return redirect(url_for('index'))
    if request.method == 'POST':
        name     = request.form.get('name', '').strip()
        email    = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm  = request.form.get('confirm_password', '')

        errors = []
        if not name or len(name) < 2:
            errors.append('Name must be at least 2 characters.')
        if not re.match(r'^[\w.+-]+@[\w-]+\.[a-z]{2,}$', email):
            errors.append('Please enter a valid email address.')
        if len(password) < 6:
            errors.append('Password must be at least 6 characters.')
        if password != confirm:
            errors.append('Passwords do not match.')
        if User.query.filter_by(email=email).first():
            errors.append('An account with this email already exists.')

        if errors:
            for e in errors:
                flash(e, 'danger')
            return render_template('register.html', name=name, email=email)

        user = User(name=name, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        session['user_id'] = user.id
        flash(f'Welcome, {user.name}! Your account has been created.', 'success')
        return redirect(url_for('index'))
    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if session.get('user_id'):
        return redirect(url_for('index'))
    if request.method == 'POST':
        email    = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            session['user_id'] = user.id
            flash(f'Welcome back, {user.name}!', 'success')
            nxt = request.args.get('next')
            if user.is_admin:
                return redirect(nxt or url_for('admin_dashboard'))
            return redirect(nxt or url_for('index'))
        flash('Invalid email or password.', 'danger')
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))


# ---------------------------------------------------------------------------
# Cart routes (AJAX)
# ---------------------------------------------------------------------------
@app.route('/cart/add', methods=['POST'])
def cart_add():
    if not session.get('user_id'):
        return jsonify({'success': False, 'message': 'Please log in to add items to cart.'}), 401

    data = request.get_json()
    pid  = str(data.get('product_id'))
    qty  = int(data.get('quantity', 1))

    product = Product.query.get(int(pid))
    if not product:
        return jsonify({'success': False, 'message': 'Product not found.'}), 404

    cart = get_cart()
    current_in_cart = cart.get(pid, 0)

    if current_in_cart + qty > product.stock:
        return jsonify({'success': False,
                        'message': f'Only {product.stock - current_in_cart} items left in stock.'}), 400

    cart[pid] = current_in_cart + qty
    session['cart'] = cart
    session.modified = True

    return jsonify({
        'success': True,
        'message': f'"{product.name}" added to cart!',
        'cart_count': cart_count(),
        'cart_total': cart_total()
    })


@app.route('/cart/remove', methods=['POST'])
@login_required
def cart_remove():
    data = request.get_json()
    pid  = str(data.get('product_id'))
    cart = get_cart()
    cart.pop(pid, None)
    session['cart'] = cart
    session.modified = True
    return jsonify({'success': True, 'cart_count': cart_count(), 'cart_total': cart_total()})


@app.route('/cart/update', methods=['POST'])
@login_required
def cart_update():
    data = request.get_json()
    pid  = str(data.get('product_id'))
    qty  = int(data.get('quantity', 1))
    product = Product.query.get(int(pid))
    if not product:
        return jsonify({'success': False, 'message': 'Product not found.'}), 404
    if qty < 1:
        cart = get_cart()
        cart.pop(pid, None)
    elif qty > product.stock:
        return jsonify({'success': False, 'message': f'Only {product.stock} in stock.'}), 400
    else:
        cart = get_cart()
        cart[pid] = qty
    session['cart'] = cart
    session.modified = True
    item_total = round(product.price * qty, 2) if qty >= 1 else 0
    return jsonify({'success': True, 'cart_count': cart_count(),
                    'cart_total': cart_total(), 'item_total': item_total})


@app.route('/cart')
@login_required
def cart_view():
    cart = get_cart()
    items = []
    for pid, qty in cart.items():
        p = Product.query.get(int(pid))
        if p:
            items.append({'product': p, 'quantity': qty,
                          'subtotal': round(p.price * qty, 2)})
    return render_template('cart.html', items=items, total=cart_total())


# ---------------------------------------------------------------------------
# Checkout / eSewa
# ---------------------------------------------------------------------------
@app.route('/checkout')
@login_required
def checkout():
    cart = get_cart()
    if not cart:
        flash('Your cart is empty.', 'warning')
        return redirect(url_for('cart_view'))

    items = []
    for pid, qty in cart.items():
        p = Product.query.get(int(pid))
        if p:
            items.append({'product': p, 'quantity': qty,
                          'subtotal': round(p.price * qty, 2)})

    total      = cart_total()
    tax_amount = round(total * 0.13, 2)   # 13% VAT
    grand_total= round(total + tax_amount, 2)

    return render_template('checkout.html', items=items, total=total,
                           tax=tax_amount, grand_total=grand_total)


@app.route('/checkout/esewa', methods=['POST'])
@login_required
def esewa_pay():
    cart = get_cart()
    if not cart:
        return redirect(url_for('cart_view'))

    # Verify stock before payment
    for pid, qty in cart.items():
        p = Product.query.get(int(pid))
        if not p or p.stock < qty:
            flash(f'"{p.name if p else "A product"}" is out of stock or has insufficient quantity.', 'danger')
            return redirect(url_for('cart_view'))

    total       = cart_total()
    tax_amount  = round(total * 0.13, 2)
    grand_total = round(total + tax_amount, 2)
    txn_uuid    = str(uuid.uuid4())

    # Store pending order in session
    session['pending_order'] = {
        'transaction_uuid': txn_uuid,
        'amount': total,
        'tax_amount': tax_amount,
        'total_amount': grand_total,
    }

    signature = generate_esewa_signature(grand_total, txn_uuid, ESEWA_PRODUCT_CODE)

    esewa_params = {
        'amount':           total,
        'tax_amount':       tax_amount,
        'total_amount':     grand_total,
        'transaction_uuid': txn_uuid,
        'product_code':     ESEWA_PRODUCT_CODE,
        'product_service_charge': 0,
        'product_delivery_charge': 0,
        'success_url':  BASE_URL + url_for('esewa_success'),
        'failure_url':  BASE_URL + url_for('esewa_failure'),
        'signed_field_names': 'total_amount,transaction_uuid,product_code',
        'signature':    signature,
    }

    return render_template('esewa_redirect.html', params=esewa_params,
                           endpoint=ESEWA_ENDPOINT)


@app.route('/payment/success')
@login_required
def esewa_success():
    pending = session.get('pending_order')
    if not pending:
        flash('No pending order found.', 'warning')
        return redirect(url_for('index'))

    user = current_user()
    cart = get_cart()

    # Create order
    order = Order(
        user_id=user.id,
        transaction_uuid=pending['transaction_uuid'],
        total_amount=pending['total_amount'],
        tax_amount=pending['tax_amount'],
        status='paid'
    )
    db.session.add(order)
    db.session.flush()

    for pid, qty in cart.items():
        p = Product.query.get(int(pid))
        if p:
            item = OrderItem(order_id=order.id, product_id=p.id,
                             quantity=qty, unit_price=p.price)
            db.session.add(item)
            p.stock = max(0, p.stock - qty)

    db.session.commit()
    session.pop('cart', None)
    session.pop('pending_order', None)

    flash('Payment successful! Your order has been placed. 🎉', 'success')
    return render_template('payment_success.html', order=order)


@app.route('/payment/failure')
@login_required
def esewa_failure():
    session.pop('pending_order', None)
    flash('Payment was cancelled or failed. Please try again.', 'danger')
    return render_template('payment_failure.html')


# ---------------------------------------------------------------------------
# Admin routes
# ---------------------------------------------------------------------------
@app.route('/admin')
@admin_required
def admin_dashboard():
    products = Product.query.order_by(Product.created_at.desc()).all()
    orders   = Order.query.order_by(Order.created_at.desc()).limit(10).all()
    users    = User.query.filter_by(is_admin=False).count()
    total_revenue = db.session.query(
        db.func.sum(Order.total_amount)).filter_by(status='paid').scalar() or 0
    return render_template('admin.html', products=products, orders=orders,
                           user_count=users, total_revenue=total_revenue)


@app.route('/admin/product/add', methods=['GET', 'POST'])
@admin_required
def admin_add_product():
    if request.method == 'POST':
        errors = _validate_product_form(request.form)
        if errors:
            for e in errors:
                flash(e, 'danger')
            return render_template('admin_product_form.html',
                                   action='Add', product=None, form=request.form)

        p = Product(
            name=request.form['name'].strip(),
            description=request.form['description'].strip(),
            price=float(request.form['price']),
            stock=int(request.form['stock']),
            image_url=request.form['image_url'].strip(),
            category=request.form.get('category', 'Traditional').strip()
        )
        db.session.add(p)
        db.session.commit()
        flash(f'Product "{p.name}" added successfully!', 'success')
        return redirect(url_for('admin_dashboard'))
    return render_template('admin_product_form.html', action='Add',
                           product=None, form={})


@app.route('/admin/product/edit/<int:pid>', methods=['GET', 'POST'])
@admin_required
def admin_edit_product(pid):
    p = Product.query.get_or_404(pid)
    if request.method == 'POST':
        errors = _validate_product_form(request.form)
        if errors:
            for e in errors:
                flash(e, 'danger')
            return render_template('admin_product_form.html',
                                   action='Edit', product=p, form=request.form)

        p.name        = request.form['name'].strip()
        p.description = request.form['description'].strip()
        p.price       = float(request.form['price'])
        p.stock       = int(request.form['stock'])
        p.image_url   = request.form['image_url'].strip()
        p.category    = request.form.get('category', 'Traditional').strip()
        db.session.commit()
        flash(f'Product "{p.name}" updated.', 'success')
        return redirect(url_for('admin_dashboard'))
    return render_template('admin_product_form.html', action='Edit',
                           product=p, form=p.__dict__)


@app.route('/admin/product/delete/<int:pid>', methods=['POST'])
@admin_required
def admin_delete_product(pid):
    p = Product.query.get_or_404(pid)
    name = p.name
    db.session.delete(p)
    db.session.commit()
    flash(f'Product "{name}" has been deleted.', 'info')
    return redirect(url_for('admin_dashboard'))


def _validate_product_form(form):
    errors = []
    name = form.get('name', '').strip()
    desc = form.get('description', '').strip()
    image= form.get('image_url', '').strip()

    if not name or len(name) < 2:
        errors.append('Product name must be at least 2 characters.')
    if not desc:
        errors.append('Description is required.')
    try:
        price = float(form.get('price', 0))
        if price <= 0:
            errors.append('Price must be a positive number.')
    except (ValueError, TypeError):
        errors.append('Price must be a valid number.')
    try:
        stock = int(form.get('stock', -1))
        if stock < 0:
            errors.append('Stock must be a non-negative integer.')
    except (ValueError, TypeError):
        errors.append('Stock must be a valid integer.')
    if not image or not image.startswith('http'):
        errors.append('A valid image URL (starting with http) is required.')
    return errors


# ---------------------------------------------------------------------------
# Error handlers
# ---------------------------------------------------------------------------
@app.errorhandler(403)
def forbidden(e):
    return render_template('error.html', code=403,
                           message="You don't have permission to access this page."), 403


@app.errorhandler(404)
def not_found(e):
    return render_template('error.html', code=404,
                           message="The page you're looking for doesn't exist."), 404


@app.errorhandler(500)
def server_error(e):
    return render_template('error.html', code=500,
                           message="Something went wrong on our end. Please try again."), 500


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        seed_database()
    app.run(debug=True)
