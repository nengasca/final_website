from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from functools import wraps

app = Flask(__name__)
app.secret_key = '123'

# ---------- SQLITE CONFIGURATION ----------
# The database will be a file named 'site.db' in the project directory
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///site.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False


db = SQLAlchemy(app)

# ---------- DATABASE MODELS ----------
class User(db.Model):
    # Added explicit table name for clarity in SQLite
    __tablename__ = 'user'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)


class Order(db.Model):
    # Added explicit table name for clarity in SQLite
    __tablename__ = 'order'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    first_name = db.Column(db.String(100))
    last_name = db.Column(db.String(100))
    address = db.Column(db.String(255))
    postal_code = db.Column(db.String(20))
    contact = db.Column(db.String(50))
    total = db.Column(db.Float)
    status = db.Column(db.String(50), default='Confirmed')

    user = db.relationship('User', backref=db.backref('orders', lazy=True))
    # NEW RELATIONSHIP: Links this Order to multiple OrderItem records
    items = db.relationship('OrderItem', backref='order', lazy=True)


class OrderItem(db.Model):
    # NEW MODEL: Stores the specific products within an order
    __tablename__ = 'order_item'
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    product_name = db.Column(db.String(255), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    price_at_purchase = db.Column(db.Float, nullable=False) # Price is saved to prevent old orders from changing if product prices change


# ---------- SAMPLE PRODUCTS ----------
products_data = [
    {'id': 1, 'name': 'Velvet Matte Lipstick', 'price': 179, 'image': 'images/velvet.jpg'},
    {'id': 2, 'name': 'Volumizing Mascara', 'price': 99, 'image': 'images/mascara.jpg'},
    {'id': 3, 'name': 'Flawless Foundation', 'price': 150, 'image': 'images/foundation.jpg'},
    {'id': 4, 'name': 'Premium Brush Set', 'price': 359, 'image': 'images/brushset.jpg'},
    {'id': 5, 'name': 'Soft Finish Powder', 'price': 149, 'image': 'images/powder.jpg'},
    {'id': 6, 'name': 'Glam Eyeshadow Palette', 'price': 120, 'image': 'images/eyeshadow.jpg'},
    {'id': 7, 'name': 'Shimmer Lip Gloss', 'price': 99, 'image': 'images/lipgloss.jpg'},
    {'id': 8, 'name': 'Golden Glow Highlighter', 'price': 109, 'image': 'images/highlighter.jpg'},
    {'id': 9, 'name': 'Eyeliner', 'price': 99, 'image': 'images/eyeliner.jpg'},
    {'id': 10, 'name': 'Concealer', 'price': 89, 'image': 'images/concealer.jpg'},
    {'id': 11, 'name': 'Eyelash Curler', 'price': 49, 'image': 'images/lash.jpg'},
    {'id': 12, 'name': 'Matte Bronzer', 'price': 99, 'image': 'images/bronzer.jpg'},
    {'id': 13, 'name': 'Maybelline Fit Me! Matte + Poreless Foundation', 'price': 115, 'image': 'images/poreless.jpg'},
    {'id': 14, 'name': 'L’Oréal Infallible 24H Fresh Wear Foundation', 'price': 159, 'image': 'images/wear.jpg'},
    {'id': 15, 'name': 'L’Oréal Voluminous Lash Paradise Mascara', 'price': 129, 'image': 'images/paradise.jpg'},
]


# ---------- LOGIN REQUIRED DECORATOR ----------
def login_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if 'user' not in session:
            flash('Please log in first to continue.', 'warning')
            return redirect(url_for('login'))
        return func(*args, **kwargs)
    return wrapper


# ---------- ROUTES ----------
@app.route('/')
@login_required
def home():
    return render_template("index.html", user=session.get('user'))


@app.route('/about')
@login_required
def about():
    return render_template("about.html", user=session.get('user'))


@app.route('/products')
@login_required
def products():
    query = request.args.get('search', '').lower()
    filtered = [p for p in products_data if query in p['name'].lower()] if query else products_data
    cart = session.get('cart', {})
    return render_template("products.html", products=filtered, user=session.get('user'), cart=cart)


@app.route('/add_to_cart/<int:product_id>')
@login_required
def add_to_cart(product_id):
    product = next((p for p in products_data if p['id'] == product_id), None)
    if not product:
        flash("Product not found!", "error")
        return redirect(url_for('products'))

    cart = session.get('cart', {})
    name = product['name']
    if name in cart:
        cart[name]['quantity'] += 1
    else:
        cart[name] = {'price': product['price'], 'quantity': 1}

    session['cart'] = cart
    flash(f"{name} added to your cart!", "success")
    return redirect(url_for('products'))


@app.route('/cart')
@login_required
def cart():
    cart = session.get('cart', {})
    total = sum(item['price'] * item['quantity'] for item in cart.values())
    return render_template('cart.html', cart=cart, total=total)


@app.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    cart = session.get('cart', {})
    if not cart:
        flash("Your cart is empty. Add items before checkout.", "warning")
        return redirect(url_for('products'))

    if request.method == 'POST':
        user = User.query.filter_by(username=session['user']).first()

        # 1. Create the Order object
        order = Order(
            user_id=user.id,
            first_name=request.form['first_name'],
            last_name=request.form['last_name'],
            address=request.form['address'],
            postal_code=request.form['postal_code'],
            contact=request.form['contact'],
            total=sum(item['price'] * item['quantity'] for item in cart.values())
        )
        db.session.add(order)
        # Flush the session to assign an ID to the new order before adding items
        db.session.flush()

        # 2. Create OrderItem objects for each item in the cart
        for name, item in cart.items():
            order_item = OrderItem(
                order_id=order.id,
                product_name=name,
                quantity=item['quantity'],
                price_at_purchase=item['price']
            )
            db.session.add(order_item)

        # 3. Commit the Order and all OrderItems together
        db.session.commit()

        session.pop('cart', None)
        flash("Thank you for your purchase! Your order has been placed.", "success")
        return redirect(url_for('view_orders'))

    total = sum(item['price'] * item['quantity'] for item in cart.values())
    return render_template('checkout.html', cart=cart, total=total)


@app.route('/orders')
@login_required
def view_orders():
    user = User.query.filter_by(username=session['user']).first()
    # Eagerly load the items relationship to avoid extra queries (optional, but good practice)
    user_orders = Order.query.filter_by(user_id=user.id).order_by(Order.id.desc()).all()
    return render_template('orders.html', orders=user_orders, user=session.get('user'))


@app.route('/cancel_order/<int:order_id>')
@login_required
def cancel_order(order_id):
    order = Order.query.get(order_id)
    user = User.query.filter_by(username=session['user']).first()

    if order and order.user_id == user.id:
        if order.status == 'Cancelled':
            flash("This order is already cancelled.", "warning")
        else:
            order.status = 'Cancelled'
            db.session.commit()
            flash(f"Order #{order_id} has been cancelled.", "info")
    else:
        flash("Order not found or permission denied.", "error")

    return redirect(url_for('view_orders'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user' in session:
        return redirect(url_for('home'))

    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        user = User.query.filter_by(username=username, password=password).first()
        if user:
            session['user'] = username
            flash('Login successful! Welcome back.', 'success')
            return redirect(url_for('home'))
        else:
            flash('Invalid username or password', 'error')
            return redirect(url_for('login'))

    return render_template('login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user' in session:
        return redirect(url_for('home'))

    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        if User.query.filter_by(username=username).first():
            flash('Username already exists! Try another one.', 'error')
            return redirect(url_for('register'))

        new_user = User(username=username, password=password)
        db.session.add(new_user)
        db.session.commit()
        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/logout')
def logout():
    session.pop('user', None)
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))


# ---------- CREATE TABLES ----------
with app.app_context():
    db.create_all()


if __name__ == '__main__':
    app.run(debug=True)