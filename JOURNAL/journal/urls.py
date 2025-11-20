# journal/urls.py

from django.urls import path
from . import views



urlpatterns = [
    # Главная страница, которая будет проверять роль пользователя
    path('', views.dashboard_router, name='home'), 
    # Дополнительные маршруты будут добавлены здесь позже (teacher_dashboard, student_dashboard)
    path('teacher/dashboard/', views.teacher_dashboard, name='teacher_dashboard'),
    path('teacher/gradebook/<int:course_id>/', views.gradebook_view, name='gradebook_view'),
    path('student/dashboard/', views.student_dashboard, name='student_dashboard'),
    path('course/<int:course_id>/attendance/process/', views.process_attendance, name='process_attendance'),
    path('teacher/gradebook/<int:course_id>/month/', views.gradebook_month_view, name='gradebook_month'),

]