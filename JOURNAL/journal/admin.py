# journal/admin.py

from django.contrib import admin
from .models import Group, Subject, Teacher, Student, Course, Grade
from django.utils.html import format_html
from django.db.models import Count

# --- 1. Кастомизация моделей ---

@admin.register(Teacher)
class TeacherAdmin(admin.ModelAdmin):
    # Добавляем middle_name в list_display (для просмотра)
    list_display = ('user', 'get_full_name_display', 'get_course_count')
    # Добавляем middle_name в search_fields (для поиска)
    search_fields = ('user__last_name', 'user__first_name', 'middle_name', 'user__username')
    
    # Добавляем поле middle_name для редактирования
    fieldsets = (
        (None, {
            'fields': ('user', 'middle_name') # Добавляем middle_name
        }),
    )

    def get_full_name_display(self, obj):
        # ИСПРАВЛЕНИЕ: Вызываем метод get_full_name() из модели Teacher (obj)
        return obj.get_full_name()
    get_full_name_display.short_description = 'Полное имя'
    
    def get_course_count(self, obj):
        return obj.course_set.count()
    get_course_count.short_description = 'Кол-во курсов'
    get_course_count.admin_order_field = 'course__count'

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        queryset = queryset.annotate(course__count=Count('course'))
        return queryset
@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ('user', 'group', 'get_full_name_display')
    # УДАЛЕНО: middle_name из search_fields, так как поля больше нет
    search_fields = ('user__last_name', 'user__first_name', 'group__name')
    list_filter = ('group',)
    
    fieldsets = (
        (None, {
            # Поле middle_name УДАЛЕНО из fieldsets
            'fields': ('user', 'group') 
        }),
    )

    def get_full_name_display(self, obj):
        return obj.get_full_name()
    get_full_name_display.short_description = 'Полное имя'
@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    """
    Новый раздел для настройки: УЧИТЕЛЬ - ПРЕДМЕТ - ГРУППА
    """
    list_display = ('teacher', 'subject', 'group', 'get_teacher_name', 'get_student_count')
    search_fields = ('teacher__user__last_name', 'subject__name', 'group__name')
    list_filter = ('teacher', 'subject', 'group')
    # Уникальное ограничение (unique_together) предотвращает дублирование связей

    def get_teacher_name(self, obj):
        return obj.teacher.user.get_full_name()
    get_teacher_name.short_description = 'ФИО Преподавателя'
    
    def get_student_count(self, obj):
        # Отображает количество студентов в группе
        return obj.group.students.count()
    get_student_count.short_description = 'Студентов в группе'


@admin.register(Grade)
class GradeAdmin(admin.ModelAdmin):
    list_display = ('student', 'course', 'value', 'display_value', 'grade_type', 'date') 
    # list_display = ('student', 'value', 'grade_type', 'date') # <-- Используем только существующие поля
    
    list_editable = ('value', 'grade_type')
    
    search_fields = ('student__user__last_name', 'course__subject__name', 'course__group__name') 
    # search_fields = ('student__user__last_name',)
    
    list_filter = ('course__subject', 'course__teacher', 'value', 'grade_type', 'date') 
    # list_filter = ('value', 'grade_type', 'date')
    fieldsets = (
        (None, {
            'fields': ('student', 'course', 'value', 'grade_type')
        }),
    )

    def display_value(self, obj):
        # Добавляем цветовое форматирование для оценок
        color = 'black'
        if obj.value >= 4:
            color = 'green'
        elif obj.value == 3:
            color = 'orange'
        else:
            color = 'red'
        return format_html('<span style="color: {}; font-weight: bold;">{}</span>', color, obj.get_value_display())
    display_value.short_description = 'Оценка (Вид)'
    display_value.admin_order_field = 'value'

# --- 2. Простая регистрация оставшихся моделей ---

@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = ('name', 'get_student_count')
    search_fields = ('name',)
    
    def get_student_count(self, obj):
        # Количество студентов в группе
        return obj.students.count()
    get_student_count.short_description = 'Студентов'

@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ('name',)
    search_fields = ('name',)