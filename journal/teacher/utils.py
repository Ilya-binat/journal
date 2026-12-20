from datetime import date, timedelta, datetime
from django.db.models import F, Sum, ExpressionWrapper, DurationField
from django.utils import timezone
from administrator.models import *
from django.db.models import Count

# Вывод дней недели
from datetime import timedelta

KPI_PASS_PERCENT = 65


def get_week_days(current_date):
    start_of_week = current_date - timedelta(days=current_date.weekday())

    week_days = []

    for i in range(7):
        day = start_of_week + timedelta(days=i)

        week_days.append({
            'day': day.day,
            'month': day.strftime('%b'),
            'weekday': day.strftime('%a'),
            'full_date': day.strftime('%Y-%m-%d'),
            'is_today': day == current_date
        })

    return week_days


# Функция для подсчета нагрузки на неделю
def count_training_time(coach):
    week_number = datetime.now().isocalendar()[1]
    total_duration = Slot.objects.filter(date__week=week_number, coach=coach).aggregate(
        total=Sum(
            ExpressionWrapper(
                F("end_time") - F("start_time"), output_field=DurationField()
            )
        )
    )["total"]

    if not total_duration:
        return '0 часов 0 минут'
    total_seconds = total_duration.total_seconds()

    hours = int(total_seconds // 3600)
    minutes = int((total_seconds % 3600) // 60)

    result = f"{hours} часов {minutes} минут"

    return result


#  Функция создания сетки тренировок

def build_schedule_slots(trainings):
    # Сортируем тренировки в порядке времени
    ordered_trainings = list(trainings.order_by('start_time'))

    if not ordered_trainings:
        return []
    # [10:00-11:30, 12:30-14:00, 14:00-15:00]
    slots = []
    cursor = time_to_mins(ordered_trainings[0].start_time)

    for training in ordered_trainings:
        training_start = time_to_mins(training.start_time)
        training_end = time_to_mins(training.end_time)

        if training_start > cursor:
            free_time = training_start - cursor
            slots.append({
                'type': 'free',
                'start_time': mins_to_time(cursor),
                'end_time': training.start_time,
                'duration_label': format_duration(free_time)
            })
        busy_time = training_end - training_start
        slots.append({
            'type': 'busy',
            'training': training,
            'duration_label': format_duration(busy_time),
        })
        cursor = training_end
    return slots


# Переводим часы в минуты  
def time_to_mins(t):
    return t.hour * 60 + t.minute


# Переводим минуты в часы
def mins_to_time(mins):
    return datetime.strptime(f'{mins // 60:02d}:{mins % 60:02d}', '%H:%M').time()


# Общая продлжительность тренировки
def format_duration(m):
    if m < 60:
        return f'{m} мин.'
    hours, minutes = divmod(m, 60)

    return f'{hours} ч.{minutes} мин.'


# Функция для подсчета нагрузки за недклю о дням

def get_week_training(request):
    today = timezone.now().date()
    start_week = today - timedelta(days=today.weekday())
    end_week = start_week + timedelta(days=6)
    slots = Slot.objects.filter(
        date__range=[start_week, end_week],
        coach=request.user
    )
    week_days = [
        'Понедельник',
        'Вторник',
        'Среда',
        'Четверг',
        'Пятница',
        'Суббота',
        'Воскресенье',
    ]
    result = {
        week_days[i]: 0 for i in range(7)
    }

    for slot in slots:
        day_index = slot.date.weekday()
        day_name = week_days[day_index]

        result[day_name] += 1

    for day, count in result.items():
        result[day] = {
            'count': count,
            'percent': round(count / 6 * 100)
        }

    return result


def get_attendance_count(slot_id):
    counts = (
        Attendance.objects
            .filter(slot_id=slot_id)
            .values("status")
            .annotate(count=Count("id"))
    )

    result = {item["status"]: item["count"] for item in counts}

    # Гарантируем наличие всех статусов
    for status in ("present", "absent", "excused"):
        result.setdefault(status, 0)

    return result


# Функция определяет результат сдачи студента по нормативу и полу

def is_score_passed(test_item, athlete, score):
    if test_item.min_value is not None and score < test_item.min_value:
        return False
    if test_item.max_value is not None and score > test_item.max_value:
        return False

    norm = test_item.max_cor_male if athlete.gender == 'Мужчина' else test_item.max_cor_female
    if norm is None:
        return None
    # Если результат меньше норматива и направление = lower, то сдал. Если напрвление higher и результат больше норматива то сдал
    if test_item.better_direction == 'lower':
        return score <= norm
    return score >= norm


# Находит вбранный экзамен в базе
def get_group_assessment(group, assessment_id=None):
    qs = Assessment.objects.filter(group=group)
    if assessment_id:
        assessment = qs.filter(pk=assessment_id).first()
        if assessment:
            return assessment
    return qs.order_by('-date_start', '-id').first()
