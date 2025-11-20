# journal/models.py

from django.db import models
from django.contrib.auth.models import User
import time 
from django.utils import timezone


# --- 1. Структурные модели ---

class Group(models.Model):
    """Учебные группы колледжа (например, П-41, И-32)."""
    name = models.CharField(max_length=50, unique=True, verbose_name="Название группы")

    class Meta:
        verbose_name = "Группа"
        verbose_name_plural = "Группы"

    def __str__(self):
        return self.name

class Subject(models.Model):
    """Предметы, преподаваемые в колледже (например, Математика, Физкультура)."""
    name = models.CharField(max_length=100, unique=True, verbose_name="Название предмета")

    class Meta:
        verbose_name = "Предмет"
        verbose_name_plural = "Предметы"

    def __str__(self):
        return self.name

# --- 2. Модели пользователей (Профили) ---

class Teacher(models.Model):
    """Профиль преподавателя, связанный с встроенным пользователем Django."""
    # One-to-One связь с базовым пользователем
    user = models.OneToOneField(User, on_delete=models.CASCADE, verbose_name="Пользователь")
    middle_name = models.CharField(max_length=30, blank=True, verbose_name="Отчество")
    # Many-to-Many связь с предметами

    class Meta:
        verbose_name = "Преподаватель"
        verbose_name_plural = "Преподаватели"

    def get_full_name(self):
        name_parts = [ self.user.last_name, self.user.first_name]
        if self.middle_name:
            name_parts.append(self.middle_name)
        return " ".join(filter(None, name_parts))

    def __str__(self):
        return self.get_full_name() or self.user.username

class Student(models.Model):
    """Профиль студента, связанный с встроенным пользователем Django."""
    # One-to-One связь с базовым пользователем
    user = models.OneToOneField(User, on_delete=models.CASCADE, verbose_name="Пользователь")
    
    # Foreign Key к группе  
    group = models.ForeignKey(Group, on_delete=models.PROTECT, verbose_name="Группа", related_name="students")

    def get_full_name(self):
            # ФОРМАТ: Фамилия Имя (только)
            name_parts = [self.user.last_name, self.user.first_name]
            # Код для middle_name УДАЛЕН
            return " ".join(filter(None, name_parts))

    class Meta:
        verbose_name = "Студент"
        verbose_name_plural = "Студенты"

    def __str__(self):
        return f"{self.get_full_name() or self.user.username} ({self.group.name})"

# --- 3. Модель оценок ---

class Grade(models.Model):
    """Модель для хранения оценок."""

    GRADE_CHOICES = (
        (12, '12'),
        (11, '11'),
        (10, '10'),
        (9, '9'),
        (8, '8'),
        (7, '7'),
        (6, '6'),
        (5, '5'),
        (4, '4'),
        (3, '3'),
        (2, '2'),
        (1, '1'),
    )

    # Типы работ (для удобства фильтрации)
    GRADE_TYPE_CHOICES = (
        ('exam', 'Экзамен'),
        ('test', 'Контрольная работа'),
        ('lab', 'Лабораторная работа'),
        ('hometask', 'Домашнее задание'),
        ('other', 'Другое'),
    )

    student = models.ForeignKey(Student, on_delete=models.CASCADE, verbose_name="Студент")
    # subject = models.ForeignKey(Subject, on_delete=models.PROTECT, verbose_name="Предмет")
    # teacher = models.ForeignKey(Teacher, on_delete=models.PROTECT, verbose_name="Преподаватель")
    
    course = models.ForeignKey('Course', on_delete=models.PROTECT, verbose_name="Курс (Учитель-Предмет-Группа)")

    value = models.IntegerField(choices=GRADE_CHOICES, verbose_name="Оценка")
    grade_type = models.CharField(max_length=10, choices=GRADE_TYPE_CHOICES, default='other', verbose_name="Тип работы")
    date = models.DateField(
            verbose_name="Дата выставления", 
            default=timezone.now
        )    
    # Ограничение: один учитель может поставить оценку только по своему предмету (можно добавить позже)
    
    class Meta:
        verbose_name = "Оценка"
        verbose_name_plural = "Оценки"
        ordering = ['-date'] # Сортировка по дате (сначала новые)
        
    def __str__(self):
        return f"{self.student} - {self.course.subject.name}: {self.value}"
    
    # journal/models.py (Новая модель Course)

class Course(models.Model):
    """Связующая модель, описывающая, какой учитель ведет какой предмет в какой группе."""
    
    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE, verbose_name="Преподаватель")
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, verbose_name="Предмет")
    group = models.ForeignKey(Group, on_delete=models.CASCADE, verbose_name="Группа")

    class Meta:
        verbose_name = "Учебное назначение (Курс)"
        verbose_name_plural = "Учебные назначения (Курсы)"
        # Ограничение: один учитель может вести один предмет в одной группе только один раз.
        unique_together = ('teacher', 'subject', 'group')

    def __str__(self):
        return f"{self.teacher} | {self.subject} | {self.group}"
    

class Attendance(models.Model):
    """Модель для хранения отметок о посещаемости."""
    
    ATTENDANCE_CHOICES = (
        ('present', 'Присутствовал'),
        ('absent', 'Отсутствовал'),
        ('late', 'Опоздал'),
        ('excused', 'Отсутствовал по уваж. причине'),
    )

    student = models.ForeignKey(Student, on_delete=models.CASCADE, verbose_name="Студент")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, verbose_name="Курс") 
    
    # Дата, когда была отмечена посещаемость (дата занятия)
    date = models.DateField(default=timezone.now, verbose_name="Дата занятия")
    
    # Статус посещаемости
    status = models.CharField(max_length=10, choices=ATTENDANCE_CHOICES, verbose_name="Статус")
    
    class Meta:
        verbose_name = "Отметка о посещаемости"
        verbose_name_plural = "Посещаемость"
        # Уникальность: по одному курсу, одному студенту, в одну дату может быть только одна отметка
        unique_together = ('student', 'course', 'date')
        ordering = ['date', 'student__user__last_name']
        
    def __str__(self):
        return f"{self.student.get_full_name()} | {self.course.subject.name} | {self.date} | {self.get_status_display()}"