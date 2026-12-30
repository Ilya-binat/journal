from django.db import models
from django.utils import timezone
from datetime import datetime

SLOT_STATUS = [
    ("planned", "Запланирована"),
    ("completed", "Проведена"),
    ("cancelled", "Отменена"),
]


class Coach(models.Model):
    first_name = models.CharField(max_length=255)
    last_name = models.CharField(max_length=255)
    middle_name = models.CharField(max_length=255)


# Модель вида спорта
class TrainingType(models.Model):
    name = models.CharField(max_length=255)

    # str функция отображает поле name вместо TrainingType object
    def __str__(self):
        return self.name


class Hall(models.Model):
    hall_name = models.CharField(max_length=255)
    training_type = models.ForeignKey(
        "administrator.TrainingType", on_delete=models.SET_NULL, null=True, blank=True
    )  # on_delet=models.SET_NULL - при удаление вида спорта не будет удален зал, а тип спорта станет нулевым.


# Модель тренировки
class Slot(models.Model):
    date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    coach = models.ForeignKey(
        "users.CustomUser", on_delete=models.SET_NULL, null=True, blank=True
    )  # null - делает поле не обязательным в базе данных
    hall = models.ForeignKey(
        "administrator.Hall", on_delete=models.SET_NULL, null=True, blank=True
    )  # blank - делает поле не обязательным в форме
    group = models.ForeignKey(
        "administrator.Group", on_delete=models.SET_NULL, null=True, blank=True
    )
    status = models.CharField(max_length=20, choices=SLOT_STATUS, default="planned")
    schedule = models.ForeignKey(
        "administrator.Schedule",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="slots",
    )
    notes = models.TextField(blank=True)

    def __str__(self):
        return f"{self.date} - {self.coach.get_short_name()}"

    @property
    def current_status(self):

        now = timezone.localtime()
        start_datetime = timezone.make_aware(
            datetime.combine(self.date, self.start_time)
        )
        end_datetime = timezone.make_aware(
            datetime.combine(self.date, self.end_time)
        )
        if start_datetime <= now <= end_datetime:
            return 'active'
        elif now < start_datetime:
            return 'planned'
        else:
            return 'past'

    @property
    def is_active(self):
        now = timezone.localtime()
        start_datetime = timezone.make_aware(
            datetime.combine(self.date, self.start_time)
        )
        end_datetime = timezone.make_aware(
            datetime.combine(self.date, self.end_time)
        )

        return start_datetime <= now <= end_datetime

    @property
    def has_notes(self):

        return bool(self.notes and self.notes.strip())


stage_choices = [
    ("НП1", "НП1"),
    ("НП2", "НП2"),
    ("ТЭ до 1г.", "ТЭ до 1г."),
    ("ТЭ св 1г(1).", "ТЭ св 1г(1)."),
    ("ТЭ св 1г(2)", "ТЭ св 1г(2)"),
    ("ТЭ св 3-х лет", "ТЭ св 3-х лет"),
    ("ТЭ св 3-х лет(2)", "ТЭ св 3-х лет(2)"),
    ("ТЭ св 3-х лет(3)", "ТЭ св 3-х лет(3)"),
    ("ССМ(1)", "ССМ(1)"),
    ("ССМ(2)", "ССМ(2)"),
    ("ССМ(3)", "ССМ(3)"),
    ("ВСМ", "ВСМ"),
]


class Group(models.Model):
    stage = models.CharField(max_length=255, choices=stage_choices)
    group_name = models.CharField(max_length=255, unique=True)
    coach = models.ForeignKey(
        "users.CustomUser",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="coach_groups",
    )

    def __str__(self):
        return self.group_name


class StudentGroup(models.Model):
    student = models.ForeignKey(
        "users.CustomUser",
        on_delete=models.CASCADE,
        related_name="current_groups",
        limit_choices_to={"role": "Спортсмен"},
    )
    group = models.ForeignKey(
        "administrator.Group",
        on_delete=models.CASCADE,
        related_name="group_students",
    )


# Модель истории состова группы-журнал изменений
class GroupMembership(models.Model):
    student = models.ForeignKey(
        "users.CustomUser",
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    group = models.ForeignKey(
        "administrator.Group",
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    joined_at = models.DateField(null=True, blank=True)
    left_at = models.DateField(null=True, blank=True)
    left_reason = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['-joined_at', '-id']

    def __str__(self):
        return f"{self.student} · {self.group} · {self.joined_at or '—'}…{self.left_at or 'сейчас'}"


# Модель расписания
class Schedule(models.Model):
    coach = models.ForeignKey(
        "users.CustomUser",
        on_delete=models.CASCADE,
        limit_choices_to={"role": "Тренер"},
    )

    group = models.ForeignKey("administrator.Group", on_delete=models.CASCADE)
    hall = models.ForeignKey("administrator.Hall", on_delete=models.CASCADE)

    weekdays = models.ManyToManyField("administrator.WeekDay")
    #  Связь с расписания с периодами
    period = models.ForeignKey(
        "administrator.SchedulePeriod",
        on_delete=models.CASCADE,
        related_name="schedules",
    )

    start_time = models.TimeField()
    end_time = models.TimeField()

    is_active = models.BooleanField(default=True)

    # __str__ функция -
    def __str__(self):
        return f"{self.coach.get_short_name()} - {self.group.group_name}"


# Модель периода
class SchedulePeriod(models.Model):
    name = models.CharField(max_length=100)  # Имя периода
    date_start = models.DateField()
    date_end = models.DateField()

    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} ({self.date_start} – {self.date_end})"


# Модель дня недели


class WeekDay(models.Model):
    name = models.CharField(max_length=255)
    short_name = models.CharField(max_length=2, null=True)

    def __str__(self):
        return self.name


STATUS_CHOICES = [
    ("present", "Присутствовал"),
    ("absent", "Отсутствовал"),
    ("excused", "Уважительная причина"),
    ("late", "Опаздал"),
]

ABSENCE_REASON_CHOICES = [
    ("unspecified", "Причина не указана"),
    ("illness", "Болезнь"),
    ("other", "Другое")
]


# Модель расписания
class Attendance(models.Model):
    slot = models.ForeignKey(Slot, on_delete=models.CASCADE, related_name="attendances")
    student = models.ForeignKey(
        "users.CustomUser",
        on_delete=models.CASCADE,
        related_name="attendances",
        limit_choices_to={"role": "Спортсмен"},
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="absent")
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    marked_by = models.ForeignKey(
        "users.CustomUser",
        on_delete=models.SET_NULL,
        null=True,
        related_name="marked_attendances",
    )
    arrival_time = models.TimeField(null=True, blank=True)
    absence_reason = models.CharField(max_length=20, choices=ABSENCE_REASON_CHOICES, default="unspecified")

    class Meta:
        unique_together = ("slot", "student")

    def __str__(self):
        return f"{self.student} — {self.slot.date} ({self.get_status_display()})"


# Модель графика соревнований


class Competition(models.Model):
    title = models.CharField(max_length=255)
    address = models.CharField(max_length=255)
    sport_type = models.ForeignKey(TrainingType, on_delete=models.CASCADE)
    date_start = models.DateTimeField()
    date_end = models.DateTimeField()

    class Meta:
        unique_together = ("title", "sport_type", "date_start", "date_end")

    def __str__(self):
        return f"{self.title} - {self.date_start} -{self.date_end}"


# Модель КПИ
ASSESSMENT_TYPE_CHOICES = [
    ('general', 'ОФП'),
    ('special', 'СФП')
]


class Assessment(models.Model):
    name = models.CharField(max_length=255)
    coach = models.ForeignKey(
        "users.CustomUser",
        on_delete=models.CASCADE,
        limit_choices_to={"role": "Тренер"},
    )
    group = models.ForeignKey(
        "administrator.Group",
        on_delete=models.CASCADE,
    )
    sport_type = models.ForeignKey(TrainingType, on_delete=models.CASCADE)
    next_stage = models.CharField(choices=stage_choices, max_length=255)
    date_start = models.DateField()
    date_end = models.DateField()

    class Meta:
        unique_together = ("name", "coach", "group", "date_start", "date_end")

    def is_assessment_passed(self):
        # Если все испытания сданы
        return all(result.passed for result in self.results.all())

    def __str__(self):
        return f"{self.name} - {self.group}-{self.date_start} -{self.date_end}"


#  Модель тестовых испытаний
unit_choices = [
    ('секунды', 'сек.'),
    ('минуты', 'мин.'),
    ('сантиметры', 'см.'),
    ('метры', 'м.'),
    ('количество повторений', 'кол-во.повт.')
]

BETTER_DIRECTION_CHOICES = [
    ('lower', 'Меньше-лучше'),
    ('higher', 'Больше-лучше')
]


class TestItem(models.Model):
    name = models.CharField(max_length=255)
    stage = models.CharField(max_length=255, choices=stage_choices)
    unit = models.CharField(max_length=255, choices=unit_choices)
    max_cor_male = models.FloatField()
    max_cor_female = models.FloatField()
    assessment_type = models.CharField(choices=ASSESSMENT_TYPE_CHOICES, max_length=50)
    sport_type = models.ForeignKey(TrainingType, on_delete=models.CASCADE)
    min_value = models.FloatField(null=True, blank=True)
    max_value = models.FloatField(null=True, blank=True)
    better_direction = models.CharField(max_length=10, default='lower', choices=BETTER_DIRECTION_CHOICES)

    def __str__(self):
        return f'{self.name}-{self.stage}-{self.assessment_type}'


# Модель результатов сдачи КПИ
ASSESSMENT_RESULT_CHOICES = [
    ('passed', 'Сдал'),
    ('failed', 'Не сдал'),
    ('absent', 'Отсутствовал'),
    ('exempted', 'Освобожден'),
    ('empty', 'Нет результата')
]


# Модель результата КПИ для отдельного студента
class AssessmentResult(models.Model):
    assessment = models.ForeignKey(
        "Assessment", on_delete=models.CASCADE, related_name="results"
    )
    test_item = models.ForeignKey("TestItem", on_delete=models.CASCADE)
    athlete = models.ForeignKey(
        "users.CustomUser",
        on_delete=models.CASCADE,
        limit_choices_to={"role": "Спортсмен"},
    )
    score = models.FloatField(null=True, blank=True)  # Результат выполнения
    result = models.CharField(max_length=50, choices=ASSESSMENT_RESULT_CHOICES)  # Поле выбора

    def __str__(self):
        return f"{self.athlete} - {self.test_item} ({self.score})"
