from django.contrib import admin
from django.contrib.auth.models import User
from restaurant.models import CustomerProfile, Table, Menu_Item, Order, Order_Item, Order_Status_History

admin.site.register(CustomerProfile)
admin.site.register(Table)
admin.site.register(Menu_Item)
admin.site.register(Order)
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