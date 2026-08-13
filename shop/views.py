from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.conf import settings
from django.views.decorators.http import require_POST

from .models import Category, Product, Order, OrderItem, Wishlist, Profile
from .forms import RegisterForm, CheckoutForm, ProfileForm
from .cart import Cart


# ---------- Catalog ----------

def home(request):
    featured = Product.objects.filter(is_active=True, is_featured=True)[:8]
    categories = Category.objects.all()
    return render(request, 'shop/home.html', {'featured': featured, 'categories': categories})


def product_list(request):
    products = Product.objects.filter(is_active=True)
    categories = Category.objects.all()

    category_slug = request.GET.get('category')
    if category_slug:
        products = products.filter(category__slug=category_slug)

    query = request.GET.get('q')
    if query:
        products = products.filter(Q(name__icontains=query) | Q(description__icontains=query))

    sort = request.GET.get('sort')
    if sort == 'price_asc':
        products = products.order_by('price')
    elif sort == 'price_desc':
        products = products.order_by('-price')

    paginator = Paginator(products, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'shop/product_list.html', {
        'page_obj': page_obj,
        'categories': categories,
        'selected_category': category_slug,
        'query': query or '',
    })


def product_detail(request, slug):
    product = get_object_or_404(Product, slug=slug, is_active=True)
    related = Product.objects.filter(category=product.category, is_active=True).exclude(id=product.id)[:4]
    in_wishlist = False
    if request.user.is_authenticated:
        in_wishlist = Wishlist.objects.filter(user=request.user, product=product).exists()
    return render(request, 'shop/product_detail.html', {
        'product': product, 'related': related, 'in_wishlist': in_wishlist,
    })


# ---------- Cart ----------

def cart_detail(request):
    cart = Cart(request)
    return render(request, 'shop/cart.html', {'cart': cart})


@require_POST
def cart_add(request, product_id):
    cart = Cart(request)
    product = get_object_or_404(Product, id=product_id)
    quantity = int(request.POST.get('quantity', 1))
    cart.add(product=product, quantity=quantity)
    messages.success(request, f"Added {product.name} to cart.")
    return redirect('cart_detail')


@require_POST
def cart_update(request, product_id):
    cart = Cart(request)
    product = get_object_or_404(Product, id=product_id)
    quantity = int(request.POST.get('quantity', 1))
    if quantity > 0:
        cart.add(product=product, quantity=quantity, override_quantity=True)
    else:
        cart.remove(product)
    return redirect('cart_detail')


def cart_remove(request, product_id):
    cart = Cart(request)
    product = get_object_or_404(Product, id=product_id)
    cart.remove(product)
    messages.info(request, "Item removed from cart.")
    return redirect('cart_detail')


# ---------- Checkout / Orders ----------

@login_required
def checkout(request):
    cart = Cart(request)
    if len(cart) == 0:
        messages.warning(request, "Your cart is empty.")
        return redirect('product_list')

    if request.method == 'POST':
        form = CheckoutForm(request.POST)
        if form.is_valid():
            order = form.save(commit=False)
            order.user = request.user
            order.total_amount = cart.get_total_price()
            order.save()

            for item in cart:
                OrderItem.objects.create(
                    order=order,
                    product=item['product'],
                    product_name=item['product'].name,
                    quantity=item['quantity'],
                    price=item['price'],
                )
                # reduce stock
                product = item['product']
                product.stock = max(0, product.stock - item['quantity'])
                product.save()

            cart.clear()

            if order.payment_method == 'razorpay':
                return redirect('payment_start', order_id=order.order_id)

            messages.success(request, f"Order {order.order_id} placed successfully!")
            return redirect('order_detail', order_id=order.order_id)
    else:
        initial = {'full_name': request.user.get_full_name() or request.user.username}
        form = CheckoutForm(initial=initial)

    return render(request, 'shop/checkout.html', {'form': form, 'cart': cart})


@login_required
def order_list(request):
    orders = Order.objects.filter(user=request.user)
    return render(request, 'shop/order_list.html', {'orders': orders})


@login_required
def order_detail(request, order_id):
    order = get_object_or_404(Order, order_id=order_id, user=request.user)
    return render(request, 'shop/order_detail.html', {'order': order})


# ---------- Payment (Razorpay - sandbox stub) ----------

@login_required
def payment_start(request, order_id):
    order = get_object_or_404(Order, order_id=order_id, user=request.user)
    context = {
        'order': order,
        'razorpay_key_id': settings.RAZORPAY_KEY_ID,
        'amount_paise': int(order.total_amount * 100),
    }
    return render(request, 'shop/payment.html', context)


@login_required
@require_POST
def payment_callback(request, order_id):
    """Handle the client-side callback after Razorpay checkout completes.
    In production, verify the signature with razorpay.utility before marking paid."""
    order = get_object_or_404(Order, order_id=order_id, user=request.user)
    payment_id = request.POST.get('razorpay_payment_id', '')
    order.razorpay_payment_id = payment_id
    order.payment_status = 'paid' if payment_id else 'failed'
    order.save()
    messages.success(request, "Payment received. Thank you!")
    return redirect('order_detail', order_id=order.order_id)


# ---------- Wishlist ----------

@login_required
def wishlist_view(request):
    items = Wishlist.objects.filter(user=request.user).select_related('product')
    return render(request, 'shop/wishlist.html', {'items': items})


@login_required
@require_POST
def wishlist_toggle(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    existing = Wishlist.objects.filter(user=request.user, product=product)
    if existing.exists():
        existing.delete()
        messages.info(request, "Removed from wishlist.")
    else:
        Wishlist.objects.create(user=request.user, product=product)
        messages.success(request, "Added to wishlist.")
    return redirect('product_detail', slug=product.slug)


# ---------- Auth / Profile ----------

def register(request):
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            Profile.objects.create(user=user)
            login(request, user)
            messages.success(request, "Welcome! Your account has been created.")
            return redirect('home')
    else:
        form = RegisterForm()
    return render(request, 'registration/register.html', {'form': form})


@login_required
def profile_view(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        form = ProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Profile updated.")
            return redirect('profile')
    else:
        form = ProfileForm(instance=profile)
    orders = Order.objects.filter(user=request.user)[:5]
    return render(request, 'registration/profile.html', {'form': form, 'orders': orders})
