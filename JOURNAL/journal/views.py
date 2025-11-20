# journal/views.py

from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from .models import Teacher, Student, Course, Grade, Subject, Attendance, Group
from django.db.models import Prefetch
from django.db.models import Avg
from django.shortcuts import get_object_or_404
from django.db import transaction
from django.utils import timezone
from django.http import Http404, HttpResponseNotFound, HttpResponseForbidden
from django.views.decorators.cache import cache_page
from django.core.cache import cache

from django.urls import reverse

from calendar import monthrange
from datetime import date as _date, datetime


ATTENDANCE_CHOICES = Attendance.ATTENDANCE_CHOICES

def page_not_found_view(request, exception):
    # Если 'exception' не используется, это может вызвать ошибку.
    # Если вы не передаете 'request.path', это не вызовет 500, но это хорошая практика.
    context = {
        'request_path': request.path,
    }
    # Добавление status=404 обязательно для корректного ответа.
    return render(request, '404.html', context, status=404)



@login_required
def dashboard_router(request):
    """
    Перенаправляет вошедшего пользователя на соответствующую страницу:
    либо дашборд учителя, либо дашборд студента.
    """
    user = request.user
    
    # 1. Проверка на учителя
    if Teacher.objects.filter(user=user).exists():
        # Временный редирект на заглушку
        return redirect('teacher_dashboard') 

    # 2. Проверка на студента
    elif Student.objects.filter(user=user).exists():
        # Временный редирект на заглушку
        return redirect('student_dashboard')

    # 3. Если это суперпользователь или пользователь без профиля
    else:
        return render(request, 'no_profile.html', {'user': user}) 

# Заглушки, которые мы заменим на полные View позже
@login_required
# @cache_page(60 * 15)  # Кэшируем страницу на 15 минут
def teacher_dashboard(request):
    """
    Отображает список всех курсов преподавателя с возможностью фильтрации по предмету и поиска по группе.
    """
    user = request.user

    if  not Teacher.objects.filter(user=user).exists():
        return redirect('student_dashboard') # Перенаправляем на дашборд студента
    teacher = get_object_or_404(Teacher, user=user)
    
    # Инициализируем QuerySet для курсов, которые ведет текущий преподаватель
    courses = Course.objects.filter(teacher=teacher).select_related('subject', 'group')

    # --- ЛОГИКА ФИЛЬТРАЦИИ И ПОИСКА ---
    
    # 1. Получаем все уникальные предметы и группы для текущего преподавателя (для выпадающих списков)
    all_subjects = Subject.objects.filter(course__teacher=teacher).distinct()
    all_groups = Group.objects.filter(course__teacher=teacher).distinct()

    # 2. Обработка GET-параметров
    subject_id = request.GET.get('subject')
    group_query = request.GET.get('group_search')

    # Применяем фильтр по предмету
    if subject_id:
        # Важно: id должен быть числом и существовать
        courses = courses.filter(subject__id=subject_id)

    # Применяем поиск по группе (частичное совпадение по имени)
    if group_query:
        # __icontains - регистронезависимый поиск по части строки
        courses = courses.filter(group__name__icontains=group_query)

    # ------------------------------------

    context = {
        'teacher_name': teacher.get_full_name(),
        'courses': courses, # Отфильтрованный список курсов
        'all_subjects': all_subjects, # Список для выпадающего меню "Предмет"
        'all_groups': all_groups, # Список для выпадающего меню "Группа"
        'selected_subject': subject_id, # Для сохранения выбранного значения в форме
        'search_query': group_query if group_query else '', # Для сохранения введенного текста
    }
    return render(request, 'teacher_dashboard.html', context)


@login_required
def student_dashboard(request):
    return render(request, 'student_dashboard.html', {'message': 'Это дашборд студента.'})


# journal/views.py (Обновленная функция gradebook_view)

@login_required
def gradebook_view(request, course_id):
    """
    Обрабатывает отображение журнала для конкретного курса 
    и POST-запрос на выставление новой оценки.
    """

    user = request.user
    if not Teacher.objects.filter(user=user).exists():
        return redirect('student_dashboard') # Перенаправляем на дашборд студента
    teacher = get_object_or_404(Teacher, user=user) # Теперь эта строка безопасна, т.к. мы уже проверили существование
    course = get_object_or_404(Course, id=course_id)
    
    # 1. Проверка, что преподаватель ведет этот курс
    if course.teacher != teacher:
        # Можно добавить сообщение: messages.error(request, "У вас нет прав на этот курс.")
        return redirect('teacher_dashboard') 

    # --- 2. Обработка POST-запроса (Сохранение оценок) ---
    if request.method == 'POST':
        grade_date_str = request.POST.get('grade_date')

        if not grade_date_str:

            return redirect('gradebook_view', course_id=course.id)
        new_grades = []
        
        # Используем transaction.atomic для гарантии, что все оценки будут сохранены
        with transaction.atomic():
            # Итерируем по всем элементам POST-запроса, ища скрытые поля student_id
            for key, student_id_str in request.POST.items():
                if key.startswith('student_id_'):
                    
                    student_id = int(student_id_str)
                    
                    # Имена полей в форме
                    grade_value_key = f'grade_value_{student_id}'
                    grade_type_key = f'grade_type_{student_id}'
                    
                    value_str = request.POST.get(grade_value_key)
                    grade_type = request.POST.get(grade_type_key)
                    
                    # Проверяем, что оценка была выбрана (не пустая строка) и является числом
                    if value_str and value_str.isdigit() and grade_type:
                        value = int(value_str)
                        
                        # Получаем объект Студента
                        student = get_object_or_404(Student, id=student_id)
                        
                        # Создаем объект Grade в памяти, не сохраняя его в базу
                        new_grades.append(
                            Grade(
                                student=student,
                                course=course,
                                value=value,
                                grade_type=grade_type,
                                date=grade_date_str
                            )
                        )

            # Сохраняем все собранные оценки одним эффективным запросом
            if new_grades:
                Grade.objects.bulk_create(new_grades)
                cache.delete(f'gradebook_view_{course.id}')
                for grade in new_grades:
                    cache.delete(f"grades_student_{grade.student.id}")
                # messages.success(request, "Оценки успешно сохранены!") # Можно добавить позже
        
        # Перенаправляем обратно на ту же страницу, чтобы обновить журнал
        return redirect('gradebook_view', course_id=course.id)

    # --- 3. Получение данных для отображения (остается без изменений) ---
    students_in_group = Student.objects.filter(group=course.group).prefetch_related(
        Prefetch(
            'grade_set',
            queryset=Grade.objects.filter(course=course).order_by('date'),
            to_attr='course_grades'
        )
    ).order_by('user__last_name')

    GRADE_CHOICES = Grade.GRADE_CHOICES
    GRADE_TYPE_CHOICES = Grade.GRADE_TYPE_CHOICES

    context = {
        'course': course,
        'subject_name': course.subject.name,
        'group_name': course.group.name,
        'students': students_in_group,
        'grade_choices': GRADE_CHOICES,
        'grade_type_choices': GRADE_TYPE_CHOICES,
    }
    return render(request, 'gradebook_view.html', context)



@login_required
@cache_page(60 * 15)  # Кэшируем страницу на 15 минут
def student_dashboard(request):
    user = request.user
    student = get_object_or_404(Student, user=user)
    student_group = student.group
    
    # 1. Получаем курсы, относящиеся к группе студента
    # Выбираем связанные объекты для оптимизации запросов
    relevant_courses = Course.objects.filter(group=student_group).select_related('subject', 'teacher', 'teacher__user')

    # Инициализация для расчетов среднего балла
    subject_sums = {}
    subject_counts = {}
    total_grade_sum = 0
    total_grade_count = 0
    
    # Инициализация словаря оценок по предметам
    grades_by_subject = {}

    for course in relevant_courses:
        subject_name = course.subject.name
        
        # <<< ИЗМЕНЕНИЕ ЗДЕСЬ: Вызываем метод get_full_name() из модели Teacher >>>
        # Этот метод должен быть реализован в models.py для включения отчества.
        teacher_name = course.teacher.get_full_name() or course.teacher.user.username 
        
        # Мы инициализируем список только один раз для каждого предмета
        if subject_name not in grades_by_subject:
             grades_by_subject[subject_name] = {
                "teacher_name": teacher_name, 
                "grades": [],
                "average_grade": None
            }
    
    # 2. Получаем все оценки студента, упорядоченные по предмету и дате (новые сверху)
    all_grades = Grade.objects.filter(student=student) \
        .select_related('course', 'course__subject', 'course__teacher') \
        .order_by('course__subject__name', '-date')
        
    # 3. Распределяем оценки по предметам и рассчитываем суммы
    for grade in all_grades:
        subject = grade.course.subject.name
        
        if subject in grades_by_subject:
            # 3.1. Накопление для общего среднего балла
            total_grade_sum += grade.value
            total_grade_count += 1
            
            # 3.2. Накопление для среднего балла по предмету
            subject_sums[subject] = subject_sums.get(subject, 0) + grade.value
            subject_counts[subject] = subject_counts.get(subject, 0) + 1
            
            # 3.3. Добавление данных об оценке
            grades_by_subject[subject]["grades"].append({
                "value": grade.get_value_display(),
                "value_int": grade.value,
                "type": grade.get_grade_type_display(),
                "date": grade.date,
            })

    # 4. Расчет и сохранение среднего балла по каждому предмету
    for subject, sum_val in subject_sums.items():
        count = subject_counts[subject]
        if count > 0:
            avg = sum_val / count
            # Округляем до двух знаков после запятой
            grades_by_subject[subject]["average_grade"] = round(avg, 2)

    # 5. Расчет общего среднего балла
    overall_average = round(total_grade_sum / total_grade_count, 2) if total_grade_count > 0 else None

    context = {
        'full_name': student.user.get_full_name() or student.user.username,
        'group_name': student_group.name,
        'grades_by_subject': grades_by_subject,
        'overall_average': overall_average,
    }
    return render(request, 'student_dashboard.html', context)
@login_required
def process_attendance(request, course_id):
    """
    Обрабатывает POST-запрос для сохранения отметок о посещаемости.
    """
    if request.method != 'POST':
        return redirect('gradebook_view', course_id=course_id)

    teacher = get_object_or_404(Teacher, user=request.user)
    course = get_object_or_404(Course, pk=course_id, teacher=teacher)
    
    attendance_date_str = request.POST.get('attendance_date')
    if not attendance_date_str:
        # Если дата не указана (хотя в шаблоне это поле должно быть)
        return redirect('gradebook_view', course_id=course_id) 

    try:
        attendance_date = timezone.datetime.strptime(attendance_date_str, '%Y-%m-%d').date()
    except ValueError:
        # Обработка неверного формата даты
        return redirect('gradebook_view', course_id=course_id)

    with transaction.atomic():
        for key, status_value in request.POST.items():
            if key.startswith('attendance_status_'):
                try:
                    student_id = int(key.split('_')[-1])
                    student = get_object_or_404(Student, pk=student_id)
                    
                    # Если статус выбран (не пустая строка)
                    if status_value:
                        Attendance.objects.update_or_create(
                            student=student,
                            course=course,
                            date=attendance_date,
                            defaults={'status': status_value}
                        )
                    else:
                        # Если статус сброшен, удаляем запись, если она существует
                        Attendance.objects.filter(
                            student=student,
                            course=course,
                            date=attendance_date
                        ).delete()
                        
                except ValueError:
                    # Пропускаем, если не удалось распарсить student_id
                    continue
                
    # Вместо gradebook_view нужно редиректить на новую view с отметками посещаемости
    return redirect('gradebook_view', course_id=course_id)



@login_required
def gradebook_month_view(request, course_id):
    """
    Журнал — классический вид (столбцы = дни месяца, строки = студенты).
    GET: показывает таблицу за month/year из query params (month, year) или текущий.
    POST: сохраняет все введённые оценки (тип работы берётся из селекта сверху).
    """
    user = request.user
    course = get_object_or_404(Course, id=course_id)

    # --- проверка, что пользователь — преподаватель этого курса ---
    # предполагается, что Course.teacher — связь на Teacher (OneToOne -> User)
    # подстрой при другой структуре
    if hasattr(course, 'teacher'):
        # допустим course.teacher.user — user преподавателя
        try:
            teacher_user = course.teacher.user
        except Exception:
            teacher_user = None
        if teacher_user != user and not user.is_superuser:
            return HttpResponseForbidden("У вас нет доступа к этому журналу.")
    else:
        # если нет поля teacher — можно проверять по группе/правам
        pass

    # --- месяц / год ---
    now = timezone.localtime(timezone.now())
    month = int(request.GET.get('month', now.month))
    year = int(request.GET.get('year', now.year))

    # корректируем границы
    days_in_month = monthrange(year, month)[1]
    start_date = _date(year, month, 1)
    end_date = _date(year, month, days_in_month)

    # --- студенты группы ---
    students_qs = Student.objects.filter(group=course.group).select_related('user').order_by('user__last_name', 'user__first_name')
    students = list(students_qs)

    # --- подтянуть оценки за диапазон для этого курса ---
    grades_qs = Grade.objects.filter(course=course, date__range=(start_date, end_date)).select_related('student').order_by('date', 'id')
    # сгруппируем по student.id -> list of grades
    grades_by_student = {}
    for g in grades_qs:
        sid = g.student_id
        grades_by_student.setdefault(sid, []).append(g)

    # --- для каждого студента делаем map day -> grade (берём последнюю по id если несколько) ---
    students_for_template = []
    for s in students:
        day_map = {}
        for g in grades_by_student.get(s.id, []):
            d = g.date.day
            # если несколько оценок в один день — замещаем (поставим последнюю из queryset order)
            day_map[d] = g
        students_for_template.append({
            'student': s,
            'grades_by_day': day_map
        })

    if request.method == 'POST':
        # сохраняем все введённые оценки
        grade_type = request.POST.get('grade_type') or None

        # защита: не разрешаем ставить на дату > today (можно изменить)
        today = timezone.localdate()

        created = 0
        updated = 0
        with transaction.atomic():
            for s in students_for_template:
                stu = s['student']
                for day in range(1, days_in_month + 1):
                    field_name = f"grade_{stu.id}_{day}"
                    raw = request.POST.get(field_name, '').strip()
                    if raw == '':
                        continue  # ничего не ввели — пропускаем
                    # нормализуем: ожидаем целое число
                    try:
                        value = int(raw)
                    except ValueError:
                        # пропускаем некорректные значения
                        continue

                    # составляем дату
                    try:
                        grade_date = _date(year, month, day)
                    except ValueError:
                        continue

                    if grade_date > today:
                        # не даём ставить на будущее (изменяем по желанию)
                        continue

                    # попытка найти существующую запись за этот день
                    existing = Grade.objects.filter(course=course, student=stu, date=grade_date).order_by('-id').first()
                    if existing:
                        existing.value = value
                        if grade_type:
                            existing.grade_type = grade_type
                        existing.save()
                        updated += 1
                    else:
                        Grade.objects.create(
                            course=course,
                            student=stu,
                            value=value,
                            grade_type=grade_type if grade_type else getattr(Grade, 'DEFAULT_GRADE_TYPE', None),
                            date=grade_date
                        )
                        created += 1

        # после сохранения редирект на ту же страницу (чтобы убрать POST)
        return redirect(f"{reverse('gradebook_month', kwargs={'course_id': course.id})}?month={month}&year={year}")

    # контекст
    # prev/next month/year для навигации
    prev_month = month - 1
    prev_year = year
    next_month = month + 1
    next_year = year
    if prev_month == 0:
        prev_month = 12
        prev_year -= 1
    if next_month == 13:
        next_month = 1
        next_year += 1

    # grade choices and types (если у модели есть GRADE_TYPE_CHOICES)
    grade_type_choices = getattr(Grade, 'GRADE_TYPE_CHOICES', [])
    grade_choices = getattr(Grade, 'GRADE_CHOICES', [])

    context = {
        'course': course,
        'subject_name': getattr(course, 'subject').name if hasattr(course, 'subject') else str(course),
        'group_name': getattr(course, 'group').name if hasattr(course, 'group') else str(getattr(course, 'group', '')),
        'students': students_for_template,
        'days_in_month': range(1, days_in_month + 1),
        'month': month,
        'year': year,
        'prev_month': prev_month,
        'prev_year': prev_year,
        'next_month': next_month,
        'next_year': next_year,
        'grade_type_choices': grade_type_choices,
        'grade_choices': grade_choices,
    }
    return render(request, 'journal_month.html', context)