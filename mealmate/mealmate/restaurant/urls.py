from django.urls import path
from . import views

urlpatterns = [
    path('', views.home_redirect, name='home'),
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),
    path('check-status/', views.check_table_status, name='check_table_status'),
    path('users/', views.user_list_page, name='user_list_page'),
    path('order/', views.order_food_page, name='order_food_page'),
    path('select-table/', views.select_table_page, name='select_table_page'),
    path('book-table/', views.book_table, name='book_table'),
    path('wait-for-confirm/<int:booking_id>/', views.wait_for_confirm, name='wait_for_confirm'),
    path('check-booking-status/<int:booking_id>/', views.check_booking_status, name='check_booking_status'),
    path('cart/', views.cart_view, name='cart'),
    path('update-cart-item/', views.update_cart_item, name='update_cart_item'),
    path('confirm-order/', views.confirm_order, name='confirm_order'),
    path('order-status/<int:order_id>/', views.order_status_page, name='order_status_page'),
    path('order-status/<int:order_id>/check/', views.check_order_status, name='check_order_status'),
    path('orders/', views.order_history, name='order_history'),
]
