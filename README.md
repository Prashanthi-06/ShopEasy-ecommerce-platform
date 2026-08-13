# ShopEasy — E-Commerce Shopping Platform

Full-stack e-commerce app built with Django and MySQL, for the Data Alcott Systems
Free Python Full Stack Internship (Task ID: PY-EC-001, Student Code: DAS-EC-001).

Task link: https://www.freeinternships.in/blog/

## Features
- User registration, login, logout, profile with order history
- Product catalog with categories, search, sorting, pagination
- Session-based shopping cart (add / update / remove)
- Checkout with shipping details, Cash-on-Delivery or Razorpay (test mode)
- Order history and order detail pages, stock auto-decrements on order
- Wishlist
- Django admin for managing categories, products, and orders

## Tech Stack
Django 4.x · MySQL 8 · Bootstrap 5 · Razorpay (sandbox)

## Setup

```bash
# 1. Clone and enter the project
git clone <your-repo-url>
cd ecommerce_project

# 2. Virtual environment
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Create the MySQL database
mysql -u root -p
CREATE DATABASE ecommerce_db CHARACTER SET utf8mb4;
CREATE USER 'ecommerce_user'@'localhost' IDENTIFIED BY 'your_password';
GRANT ALL PRIVILEGES ON ecommerce_db.* TO 'ecommerce_user'@'localhost';
FLUSH PRIVILEGES;
EXIT;

# 5. Set environment variables (or edit ecommerce/settings.py directly)
export DB_NAME=ecommerce_db
export DB_USER=ecommerce_user
export DB_PASSWORD=your_password

# 6. Migrate and create an admin user
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser

# 7. (Optional) seed 20+ sample products across 5 categories
python manage.py seed_data

# 8. Run the dev server
python manage.py runserver
```

Visit http://127.0.0.1:8000/ for the storefront and http://127.0.0.1:8000/admin/ for the admin dashboard.

### Quick local test without MySQL
Swap the `DATABASES` engine in `ecommerce/settings.py` to `django.db.backends.sqlite3`
if you just want to click through the app before setting up MySQL.

### Razorpay
Set `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET` env vars with your test-mode keys from
the Razorpay dashboard. The checkout page (`shop/templates/shop/payment.html`) uses
Razorpay's Checkout.js in test mode. For production, verify the payment signature
server-side in `payment_callback` before marking an order as paid.

## Project Structure
```
ecommerce_project/
├── ecommerce/          # project settings, urls
├── shop/                # models, views, cart, forms, admin, templates
│   ├── management/commands/seed_data.py
│   ├── templates/
│   └── static/
├── manage.py
├── requirements.txt
└── README.md
```

## Database Design
- **Category** — name, slug, description, image
- **Product** — name, slug, category (FK), price, discount_price, stock, image, flags
- **Order** — user (FK), order_id, shipping details, totals, payment/order status
- **OrderItem** — order (FK), product (FK), snapshot name/price/quantity
- **Wishlist** — user (FK) + product (FK), unique together
- **Profile** — one-to-one with User, phone/address for checkout autofill

Cart is intentionally **not** a DB model — it's kept in the Django session
(`shop/cart.py`) so guests can shop without an account and it's created as an
Order + OrderItems only at checkout.

## Learning Outcomes
- Django MTV architecture, class-based vs function-based views
- MySQL schema design with Django ORM (FKs, unique constraints, choices)
- Session management for a stateful shopping cart
- Django's built-in auth system and permission-gated views
- Third-party payment gateway integration (Razorpay sandbox)
