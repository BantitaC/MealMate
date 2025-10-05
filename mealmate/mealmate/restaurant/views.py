from django.shortcuts import render, redirect
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import Table, Menu_Item, Order, Order_Item, CustomerProfile, TableBooking, Order_Status_History

# Create your views here.

def user_list_page(request):
    users = User.objects.all()
    return render(request, 'user_list.html', {'users': users})

@login_required
def order_food_page(request):
    selected_table_id = request.GET.get('table_id') or request.POST.get('table_id')
    if not selected_table_id:
        # try last order's table
        try:
            customer = CustomerProfile.objects.get(user=request.user)
            last_order = Order.objects.filter(customer=customer).order_by('-created_at').first()
            if last_order:
                selected_table_id = last_order.table_id
            else:
                confirmed_booking = TableBooking.objects.filter(customer=customer, status='confirmed').order_by('-created_at').first()
                if confirmed_booking:
                    selected_table_id = confirmed_booking.table_id
        except CustomerProfile.DoesNotExist:
            pass
    if not selected_table_id:
        return redirect('select_table_page')

    # Clamp session cart to DB stock
    session_cart = request.session.get('cart', [])
    clamped_cart = []
    changed = False
    for entry in session_cart:
        try:
            menu = Menu_Item.objects.get(id=entry.get('menu_item_id'))
        except Menu_Item.DoesNotExist:
            changed = True
            continue
        qty = max(0, int(entry.get('quantity', 0)))
        max_allowed = int(menu.stock)
        if qty > max_allowed:
            qty = max_allowed
            changed = True
        if qty > 0:
            clamped_cart.append({'menu_item_id': menu.id, 'quantity': qty})
        else:
            changed = True
    if changed:
        request.session['cart'] = clamped_cart
    session_cart = clamped_cart if changed else session_cart

    menu_items = Menu_Item.objects.filter(stock__gt=0)
    # Build current quantities from session cart
    id_to_qty = {int(entry.get('menu_item_id')): int(entry.get('quantity', 0)) for entry in session_cart}
    menu_items_data = [{
        'item': mi,
        'quantity': max(0, id_to_qty.get(mi.id, 0))
    } for mi in menu_items]

    message = None
    if request.method == 'POST':
        menu_id = request.POST.get('menu_item')
        quantity = int(request.POST.get('quantity', 1))
        menu_item = Menu_Item.objects.get(id=menu_id)
        if quantity > menu_item.stock:
            message = 'ไม่สามารถสั่งเกินจำนวน stock ได้'
        else:
            table = Table.objects.get(id=selected_table_id)
            customer = CustomerProfile.objects.get(user=request.user)
            order = Order.objects.create(customer=customer, table=table)
            Order_Item.objects.create(order=order, menu_item=menu_item, quantity=quantity)
            message = 'สั่งอาหารเรียบร้อย!'
    return render(request, 'order_form.html', {'menu_items_data': menu_items_data, 'message': message, 'selected_table_id': selected_table_id, 'current_table_id': selected_table_id})

def select_table_page(request):
    tables = Table.objects.all()
    return render(request, 'select_table.html', {'tables': tables})

@login_required
def book_table(request):
    if request.method == 'POST':
        table_id = request.POST.get('table_id')
        customer = CustomerProfile.objects.get(user=request.user)
        table = Table.objects.get(id=table_id)
        booking = TableBooking.objects.create(table=table, customer=customer)
        return redirect('wait_for_confirm', booking_id=booking.id)
    return redirect('select_table_page')

def wait_for_confirm(request, booking_id):
    booking = TableBooking.objects.get(id=booking_id)
    return render(request, 'wait_for_confirm.html', {'booking': booking})


def check_booking_status(request, booking_id):
    from django.http import JsonResponse
    booking = TableBooking.objects.get(id=booking_id)
    return JsonResponse({'status': booking.status})

@login_required
def cart_view(request):
    table_id = request.GET.get('table_id')
    if not table_id:
        return redirect('select_table_page')

    # Clamp session cart to DB stock
    session_cart = request.session.get('cart', [])
    clamped_cart = []
    changed = False
    for entry in session_cart:
        try:
            menu = Menu_Item.objects.get(id=entry.get('menu_item_id'))
        except Menu_Item.DoesNotExist:
            changed = True
            continue
        qty = max(0, int(entry.get('quantity', 0)))
        max_allowed = int(menu.stock)
        if qty > max_allowed:
            qty = max_allowed
            changed = True
        if qty > 0:
            clamped_cart.append({'menu_item_id': menu.id, 'quantity': qty})
        else:
            changed = True
    if changed:
        request.session['cart'] = clamped_cart
    session_cart = clamped_cart if changed else session_cart

    cart_items = []
    total_amount = 0
    for entry in session_cart:
        try:
            menu = Menu_Item.objects.get(id=entry.get('menu_item_id'))
            quantity = max(0, int(entry.get('quantity', 0)))
            line_total = float(menu.price) * quantity
            total_amount += line_total
            cart_items.append({
                'id': menu.id,
                'menu_item': menu,
                'quantity': quantity,
                'total_price': line_total,
            })
        except Menu_Item.DoesNotExist:
            changed = True
            continue

    return render(request, 'cart.html', {
        'cart_items': cart_items,
        'total_amount': total_amount,
        'table_id': table_id,
        'current_table_id': table_id,
    })

@login_required
def update_cart_item(request):
    from django.http import JsonResponse
    import json

    if request.method == 'POST':
        data = json.loads(request.body)
        menu_item_id = int(data.get('menu_item_id'))
        quantity_delta = int(data.get('quantity_delta', 0))

        try:
            menu = Menu_Item.objects.get(id=menu_item_id)
        except Menu_Item.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'Menu not found'})

        cart = request.session.get('cart', [])
        found = False
        for item in cart:
            if int(item.get('menu_item_id')) == menu_item_id:
                new_qty = int(item.get('quantity', 0)) + quantity_delta
                if new_qty < 0:
                    new_qty = 0
                if new_qty > menu.stock:
                    new_qty = menu.stock
                item['quantity'] = new_qty
                found = True
                # remove if zero
                if new_qty == 0:
                    cart = [c for c in cart if int(c.get('menu_item_id')) != menu_item_id]
                break
        if not found and quantity_delta > 0:
            cart.append({'menu_item_id': menu_item_id, 'quantity': min(quantity_delta, menu.stock)})

        request.session['cart'] = cart
        # return new quantity
        new_quantity = 0
        for item in cart:
            if int(item.get('menu_item_id')) == menu_item_id:
                new_quantity = int(item.get('quantity', 0))
                break
        return JsonResponse({'success': True, 'new_quantity': new_quantity})

    return JsonResponse({'success': False})

@login_required
def confirm_order(request):
    from django.http import JsonResponse
    import json

    if request.method == 'POST':
        cart = request.session.get('cart', [])
        if not cart:
            return JsonResponse({'success': False, 'message': 'ตะกร้าว่าง'})

        try:
            data = json.loads(request.body or '{}')
        except Exception:
            data = {}

        # สร้าง Order และ Order_Item
        table_id = request.GET.get('table_id') or request.POST.get('table_id') or data.get('table_id')
        if not table_id:
            return JsonResponse({'success': False, 'message': 'ไม่พบ table_id'})
        table = Table.objects.get(id=table_id)
        customer = CustomerProfile.objects.get(user=request.user)
        order = Order.objects.create(customer=customer, table=table, status='pending')

        for item in cart:
            menu_item = Menu_Item.objects.get(id=item['menu_item_id'])
            Order_Item.objects.create(
                order=order,
                menu_item=menu_item,
                quantity=item['quantity']
            )

        # เขียนประวัติสถานะเริ่มต้น
        Order_Status_History.objects.create(order=order, status=order.status, changed_by=request.user)

        # ล้างตะกร้า
        request.session['cart'] = []

        return JsonResponse({'success': True, 'order_id': order.id})

    return JsonResponse({'success': False})

@login_required
def order_status_page(request, order_id):
    from django.http import Http404
    try:
        customer = CustomerProfile.objects.get(user=request.user)
        order = Order.objects.get(id=order_id, customer=customer)
    except (CustomerProfile.DoesNotExist, Order.DoesNotExist):
        raise Http404
    history = Order_Status_History.objects.filter(order=order).order_by('changed_at')
    return render(request, 'order_status.html', {'order': order, 'history': history, 'current_table_id': order.table.id})

@login_required
def check_order_status(request, order_id):
    from django.http import JsonResponse, Http404
    try:
        customer = CustomerProfile.objects.get(user=request.user)
        order = Order.objects.get(id=order_id, customer=customer)
    except (CustomerProfile.DoesNotExist, Order.DoesNotExist):
        raise Http404
    return JsonResponse({'status': order.status})

@login_required
def order_history(request):
    customer = CustomerProfile.objects.get(user=request.user)
    orders = (Order.objects
              .filter(customer=customer)
              .order_by('-created_at')
              .prefetch_related('order_item_set__menu_item', 'table'))
    current_table_id = orders[0].table_id if orders else None
    return render(request, 'order_history.html', {'orders': orders, 'current_table_id': current_table_id})

def login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('check_table_status')
        else:
            return render(request, 'login.html', {'error': 'ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง'})
    return render(request, 'login.html')

def register_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        phone = request.POST.get('phone')
        password = request.POST.get('password')
        confirm_password = request.POST.get('confirm_password')

        if password != confirm_password:
            return render(request, 'register.html', {'error': 'รหัสผ่านไม่ตรงกัน'})

        if User.objects.filter(username=username).exists():
            return render(request, 'register.html', {'error': 'ชื่อผู้ใช้นี้มีอยู่แล้ว'})

        try:
            user = User.objects.create_user(username=username, email=email, password=password)
            CustomerProfile.objects.create(user=user, phone=phone)
            return render(request, 'register.html', {'success': 'สมัครสมาชิกสำเร็จ! กรุณาเข้าสู่ระบบ'})
        except Exception as e:
            return render(request, 'register.html', {'error': 'เกิดข้อผิดพลาดในการสมัครสมาชิก'})

    return render(request, 'register.html')

def logout_view(request):
    if request.method == 'POST':
        logout(request)
        return redirect('login')
    # ถ้าเป็น GET ให้แสดงหน้า logout form
    return render(request, 'logout.html')

@login_required
def check_table_status(request):
    # ตรวจสอบว่าผู้ใช้มีโต๊ะที่ยืนยันแล้วหรือไม่
    try:
        customer = CustomerProfile.objects.get(user=request.user)
        confirmed_booking = TableBooking.objects.filter(
            customer=customer,
            status='confirmed'
        ).first()

        if confirmed_booking:
            # มีโต๊ะแล้ว ไปหน้า order
            return redirect(f'/order/?table_id={confirmed_booking.table.id}')
        else:
            # ยังไม่มีโต๊ะ ไปหน้าเลือกโต๊ะ
            return redirect('select_table_page')
    except CustomerProfile.DoesNotExist:
        # ยังไม่มี profile ไปหน้าเลือกโต๊ะ
        return redirect('select_table_page')

def home_redirect(request):
    # ถ้ายังไม่ login ให้ไปหน้า login
    if not request.user.is_authenticated:
        return redirect('login')
    # ถ้า login แล้วให้ไปตรวจสอบสถานะโต๊ะ
    return redirect('check_table_status')
