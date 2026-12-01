import os
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, session, abort
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-secret-before-deployment")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(app.root_path, "database.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    category = db.Column(db.String(40), nullable=False)
    description = db.Column(db.Text, default="")
    price = db.Column(db.Float, nullable=False)
    old_price = db.Column(db.Float, default=0)
    image = db.Column(db.String(500), nullable=False)
    sizes = db.Column(db.String(100), default="XS,S,M,L,XL")
    colour = db.Column(db.String(50), default="Multi")
    stock = db.Column(db.Integer, default=20)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class CartItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False)
    size = db.Column(db.String(10), default="M")
    quantity = db.Column(db.Integer, default=1)
    product = db.relationship("Product")

class WishlistItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False)
    product = db.relationship("Product")

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    total = db.Column(db.Float, nullable=False)
    address = db.Column(db.Text, nullable=False)
    payment_method = db.Column(db.String(40), nullable=False)
    status = db.Column(db.String(40), default="Order placed")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    items = db.relationship("OrderItem", cascade="all, delete-orphan")

class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("order.id"), nullable=False)
    product_name = db.Column(db.String(160), nullable=False)
    price = db.Column(db.Float, nullable=False)
    size = db.Column(db.String(10), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)

def current_user():
    uid = session.get("user_id")
    return db.session.get(User, uid) if uid else None

@app.context_processor
def inject_globals():
    user = current_user()
    cart_count = CartItem.query.filter_by(user_id=user.id).with_entities(db.func.sum(CartItem.quantity)).scalar() or 0 if user else 0
    return {"current_user": user, "cart_count": cart_count}

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            flash("Please log in to continue.", "info")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped

def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = current_user()
        if not user or not user.is_admin:
            abort(403)
        return view(*args, **kwargs)
    return wrapped

@app.route("/")
def home():
    featured = Product.query.order_by(Product.created_at.desc()).limit(8).all()
    return render_template("index.html", featured=featured)

@app.route("/products")
def products():
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    sort = request.args.get("sort", "latest")
    query = Product.query
    if q:
        query = query.filter(Product.name.ilike(f"%{q}%"))
    if category:
        query = query.filter(Product.category == category)
    if sort == "low":
        query = query.order_by(Product.price.asc())
    elif sort == "high":
        query = query.order_by(Product.price.desc())
    else:
        query = query.order_by(Product.created_at.desc())
    return render_template("products.html", products=query.all(), q=q, category=category, sort=sort)

@app.route("/product/<int:product_id>")
def product_detail(product_id):
    product = Product.query.get_or_404(product_id)
    return render_template("product_details.html", product=product)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or len(password) < 8:
            flash("Enter your name, a valid email and a password of at least 8 characters.", "error")
        elif User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "error")
        else:
            user = User(name=name, email=email, password=generate_password_hash(password))
            db.session.add(user)
            db.session.commit()
            session["user_id"] = user.id
            flash("Welcome to KNRR! Your account is ready.", "success")
            return redirect(url_for("home"))
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, password):
            session["user_id"] = user.id
            flash("You are now logged in.", "success")
            destination = request.args.get("next")
            return redirect(destination if destination and destination.startswith("/") else url_for("home"))
        flash("Email or password is incorrect.", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("home"))

@app.route("/wishlist")
@login_required
def wishlist():
    items = WishlistItem.query.filter_by(user_id=current_user().id).all()
    return render_template("wishlist.html", items=items)

@app.route("/wishlist/toggle/<int:product_id>", methods=["POST"])
@login_required
def wishlist_toggle(product_id):
    Product.query.get_or_404(product_id)
    user = current_user()
    item = WishlistItem.query.filter_by(user_id=user.id, product_id=product_id).first()
    if item:
        db.session.delete(item)
        flash("Removed from wishlist.", "info")
    else:
        db.session.add(WishlistItem(user_id=user.id, product_id=product_id))
        flash("Added to wishlist.", "success")
    db.session.commit()
    return redirect(request.referrer or url_for("products"))

@app.route("/cart")
@login_required
def cart():
    items = CartItem.query.filter_by(user_id=current_user().id).all()
    total = sum(i.product.price * i.quantity for i in items)
    return render_template("cart.html", items=items, total=total)

@app.route("/cart/add/<int:product_id>", methods=["POST"])
@login_required
def cart_add(product_id):
    product = Product.query.get_or_404(product_id)
    size = request.form.get("size", "M")
    if size not in product.sizes.split(","):
        flash("Please choose a valid size.", "error")
        return redirect(url_for("product_detail", product_id=product.id))
    if product.stock < 1:
        flash("This item is currently out of stock.", "error")
        return redirect(url_for("product_detail", product_id=product.id))
    item = CartItem.query.filter_by(user_id=current_user().id, product_id=product.id, size=size).first()
    if item:
        if item.quantity < product.stock:
            item.quantity += 1
    else:
        db.session.add(CartItem(user_id=current_user().id, product_id=product.id, size=size))
    db.session.commit()
    flash("Added to your shopping bag.", "success")
    return redirect(url_for("cart"))

@app.route("/cart/update/<int:item_id>", methods=["POST"])
@login_required
def cart_update(item_id):
    item = CartItem.query.filter_by(id=item_id, user_id=current_user().id).first_or_404()
    try:
        quantity = int(request.form.get("quantity", 1))
    except ValueError:
        quantity = 1
    if quantity <= 0:
        db.session.delete(item)
    else:
        item.quantity = min(quantity, item.product.stock)
    db.session.commit()
    return redirect(url_for("cart"))

@app.route("/cart/remove/<int:item_id>", methods=["POST"])
@login_required
def cart_remove(item_id):
    item = CartItem.query.filter_by(id=item_id, user_id=current_user().id).first_or_404()
    db.session.delete(item)
    db.session.commit()
    flash("Item removed from your bag.", "info")
    return redirect(url_for("cart"))

@app.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    items = CartItem.query.filter_by(user_id=current_user().id).all()
    if not items:
        flash("Your shopping bag is empty.", "info")
        return redirect(url_for("products"))
    total = sum(i.product.price * i.quantity for i in items)
    if request.method == "POST":
        address = request.form.get("address", "").strip()
        payment = request.form.get("payment", "Cash on Delivery")
        if len(address) < 12:
            flash("Please enter your complete delivery address.", "error")
        elif payment not in ["Cash on Delivery", "Demo UPI", "Demo Card"]:
            flash("Choose a valid demo payment option.", "error")
        elif any(i.quantity > i.product.stock for i in items):
            flash("One or more products no longer have enough stock.", "error")
        else:
            order = Order(user_id=current_user().id, total=total, address=address, payment_method=payment)
            db.session.add(order)
            db.session.flush()
            for item in items:
                db.session.add(OrderItem(order_id=order.id, product_name=item.product.name,
                    price=item.product.price, size=item.size, quantity=item.quantity))
                item.product.stock -= item.quantity
                db.session.delete(item)
            db.session.commit()
            flash(f"Order #{order.id} placed successfully. This is a demo checkout.", "success")
            return redirect(url_for("orders"))
    return render_template("checkout.html", items=items, total=total)

@app.route("/orders")
@login_required
def orders():
    orders = Order.query.filter_by(user_id=current_user().id).order_by(Order.created_at.desc()).all()
    return render_template("orders.html", orders=orders)

@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    user = current_user()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if name:
            user.name = name
            db.session.commit()
            flash("Profile updated.", "success")
            return redirect(url_for("profile"))
        flash("Name cannot be empty.", "error")
    return render_template("profile.html", user=user)

@app.route("/admin", methods=["GET", "POST"])
@admin_required
def admin():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "")
        description = request.form.get("description", "").strip()
        image = request.form.get("image", "").strip()
        try:
            price = float(request.form.get("price", "0"))
            old_price = float(request.form.get("old_price", "0") or 0)
            stock = int(request.form.get("stock", "0"))
        except ValueError:
            flash("Enter valid price and stock values.", "error")
            return redirect(url_for("admin"))
        if not name or category not in ["Men", "Women", "Kids", "Beauty", "Accessories"] or not image or price <= 0 or stock < 0:
            flash("Complete all product fields correctly.", "error")
        else:
            product = Product(name=name, category=category, description=description, image=image,
                price=price, old_price=old_price, stock=stock,
                sizes=request.form.get("sizes", "XS,S,M,L,XL"), colour=request.form.get("colour", "Multi"))
            db.session.add(product)
            db.session.commit()
            flash("Product added.", "success")
        return redirect(url_for("admin"))
    return render_template("admin.html", products=Product.query.order_by(Product.id.desc()).all())

@app.route("/admin/delete/<int:product_id>", methods=["POST"])
@admin_required
def admin_delete(product_id):
    product = Product.query.get_or_404(product_id)
    CartItem.query.filter_by(product_id=product.id).delete()
    WishlistItem.query.filter_by(product_id=product.id).delete()
    db.session.delete(product)
    db.session.commit()
    flash("Product deleted.", "info")
    return redirect(url_for("admin"))

@app.errorhandler(403)
def forbidden(_):
    return render_template("message.html", title="Access denied", message="This page is only available to the KNRR administrator."), 403

@app.errorhandler(404)
def not_found(_):
    return render_template("message.html", title="Page not found", message="We couldn't find that page or product."), 404

def seed_database():
    if not User.query.filter_by(email="admin@knrr.com").first():
        db.session.add(User(name="KNRR Admin", email="admin@knrr.com",
            password=generate_password_hash("ChangeMe123!"), is_admin=True))
    if Product.query.count() == 0:
        demo = [
          ("Relaxed Fit Cotton Shirt","Men","A versatile everyday cotton shirt with a relaxed fit.",1299,1799,"https://images.unsplash.com/photo-1602810318383-e386cc2a3ccf?w=800","S,M,L,XL","Blue",25),
          ("Classic Casual Jacket","Men","A clean layer for everyday outfits.",2499,3299,"https://images.unsplash.com/photo-1551028719-00167b16eac5?w=800","S,M,L,XL","Black",14),
          ("Floral Summer Dress","Women","A light floral dress for sunny days.",1899,2499,"https://images.unsplash.com/photo-151 плать?w=800","XS,S,M,L","Pink",18),
          ("Everyday Straight Jeans","Women","Comfortable denim with a timeless straight fit.",1599,2199,"https://images.unsplash.com/photo-1541099649105-f69ad21f3246?w=800","26,28,30,32","Blue",20),
          ("Kids Printed T-Shirt","Kids","Soft everyday tee with a playful print.",599,799,"https://images.unsplash.com/photo-1503919005314-30d93d07d823?w=800","2Y,4Y,6Y,8Y","Yellow",30),
          ("Minimal Shoulder Bag","Accessories","A compact bag for daily essentials.",1499,1999,"https://images.unsplash.com/photo-1584917865442-de89df76afd3?w=800","FREE","Tan",12),
          ("Everyday Sneakers","Men","Comfortable sneakers for daily wear.",2199,2899,"https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=800","7,8,9,10","White",16),
          ("Soft Knit Top","Women","A soft knit top that pairs with denim or trousers.",1199,1599,"https://images.unsplash.com/photo-1551163943-3f6a855d1153?w=800","XS,S,M,L","Cream",22),
        ]
        for name, cat, desc, price, old, image, sizes, colour, stock in demo:
            # Replace malformed demo image URL with a valid general fashion image.
            if " " in image or "п" in image:
                image = "https://images.unsplash.com/photo-1539008835657-9e8e9680c956?w=800"
            db.session.add(Product(name=name, category=cat, description=desc, price=price,
                old_price=old, image=image, sizes=sizes, colour=colour, stock=stock))
    db.session.commit()

with app.app_context():
    db.create_all()
    seed_database()

if __name__ == "__main__":
    app.run(debug=True)
