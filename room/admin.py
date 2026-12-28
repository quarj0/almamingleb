from django.contrib import admin

from room.models import Charge, Circle, Plan, Report, Student

admin.site.register(Student)
admin.site.register(Plan)
admin.site.register(Circle)
admin.site.register(Report)
admin.site.register(Charge)
