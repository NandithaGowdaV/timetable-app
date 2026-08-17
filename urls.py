from django.urls import path
from . import views

urlpatterns = [
    path('generate/', views.generate_timetable, name='generate_timetable'),
    path('select/', views.select_slots, name='select_slots'),
    path('view/', views.view_timetable, name='view_timetable'),
]
