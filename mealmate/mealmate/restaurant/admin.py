from django.contrib import admin
from django.contrib.auth.models import User
from django.utils.html import format_html
from restaurant.models import CustomerProfile, Table, Menu_Item, Order, Order_Item, Order_Status_History, TableBooking

@admin.register(TableBooking)
class TableBookingAdmin(admin.ModelAdmin):
    list_display = ['id', 'table', 'customer', 'status', 'created_at', 'confirm_button']
    list_filter = ['status', 'created_at']
    search_fields = ['table__table_number', 'customer__user__username']
    readonly_fields = ['created_at']
    actions = ['confirm_bookings']
    
    def confirm_button(self, obj):
        if obj.status == 'pending':
            return format_html(
                '<a class="button" href="{}">ยืนยัน</a>',
                f'/admin/restaurant/tablebooking/{obj.id}/change/?confirm=1'
            )
        return obj.get_status_display()
    confirm_button.short_description = 'การดำเนินการ'
    
    def confirm_bookings(self, request, queryset):
        queryset.update(status='confirmed')
        self.message_user(request, f'ยืนยันการจอง {queryset.count()} รายการแล้ว')
    confirm_bookings.short_description = 'ยืนยันการจองที่เลือก'

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ['id', 'customer', 'table', 'status', 'created_at']
    list_filter = ['status', 'created_at']
    actions = ['mark_preparing', 'mark_served', 'mark_billed']

    def _decrement_stock_if_needed(self, order):
        old_status = Order.objects.get(id=order.id).status if order.id else None
        new_status = order.status
        # ลดสต็อกครั้งเดียวเมื่อยืนยันออเดอร์ (เดิม pending -> ใหม่ preparing/served/billed)
        if old_status == 'pending' and new_status in ('preparing', 'served', 'billed'):
            for item in order.order_item_set.select_related('menu_item').all():
                menu = item.menu_item
                if not menu:
                    continue
                new_stock = menu.stock - item.quantity
                if new_stock < 0:
                    new_stock = 0
                if new_stock != menu.stock:
                    menu.stock = new_stock
                    menu.save(update_fields=['stock'])

    def _mark_status(self, request, queryset, new_status):
        updated = 0
        for order in queryset:
            order.status = new_status
            # ลด stock ถ้ากำลังยืนยัน (preparing)
            self._decrement_stock_if_needed(order)
            order.save()
            Order_Status_History.objects.create(order=order, status=new_status, changed_by=request.user)
            updated += 1
        self.message_user(request, f'อัปเดตสถานะ {updated} ออเดอร์ เป็น {new_status}')

    def mark_preparing(self, request, queryset):
        self._mark_status(request, queryset, 'preparing')
    mark_preparing.short_description = 'ทำเครื่องหมายว่า Preparing'

    def mark_served(self, request, queryset):
        self._mark_status(request, queryset, 'served')
    mark_served.short_description = 'ทำเครื่องหมายว่า Served'

    def mark_billed(self, request, queryset):
        self._mark_status(request, queryset, 'billed')
    mark_billed.short_description = 'ทำเครื่องหมายว่า Billed'

    def save_model(self, request, obj, form, change):
        # รองรับกรณีแอดมินแก้สถานะรายตัวในฟอร์ม
        self._decrement_stock_if_needed(obj)
        super().save_model(request, obj, form, change)
        Order_Status_History.objects.create(order=obj, status=obj.status, changed_by=request.user)

admin.site.register(CustomerProfile)
admin.site.register(Table)
admin.site.register(Menu_Item)
admin.site.register(Order_Item)
admin.site.register(Order_Status_History)


# user for test
# customer = User.objects.create_user(username='customer1', password='12345', email='c1@test.com')
# customer.is_staff = False
# customer.save()

# CustomerProfile.objects.create(user=customer, phone='0123456789')

# # admin for test
# admin = User.objects.create_user(username='admin1', password='12345', email='admin@test.com')
# admin.is_admin = True
# admin.save()