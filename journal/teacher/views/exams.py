# Функция для КПИ
import json
from collections import defaultdict
from datetime import date

from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404

from teacher.utils import is_score_passed, get_group_assessment, KPI_PASS_PERCENT
from users.decorators import role_required
from administrator.models import *


@role_required('Тренер')
def exams(request):
    groups = Group.objects.filter(coach=request.user)

    current_year = date.today().year
    years = [
        current_year,
        current_year - 1,
        current_year - 2,
        current_year - 3,
        current_year - 4
    ]

    return render(request, 'exams.html', {'groups': groups,
                                          'years': years,
                                          'selected_year': current_year
                                          })


# Функция для вывода кол-ва спортсменов и самих спортсменов
@role_required('Тренер')
def fetch_exams_data(request):
    group = request.GET.get('group')
    assessment = request.GET.get('assessment')
    return JsonResponse(build_exams_data(group, assessment))


# Добавление результатов экзамена
@role_required('Тренер')
def add_exam_result(request):
    data = json.loads(request.body)  # json строку переводим в python объект
    # берем id экзамена
    assessment_id = data.get('assessment_id')
    # берем id упражнение
    test_item_id = data.get('test_item_id')
    # id спортсмена
    athlete_id = data.get('athlete_id')
    # проставление результата
    action = data.get('action')

    # Находим упражнение
    test_item = get_object_or_404(TestItem, pk=test_item_id)
    # Находим спортсмена
    athlete = get_object_or_404(CustomUser, pk=athlete_id)

    # Создаем условие при котором заполняем результат экзамена
    if action == 'absent':
        result, score = 'absent', None
    elif action == 'exempted':
        result, score = 'exempted', None
    else:
        try:
            score = float(data.get('score'))
        except(TypeError, ValueError):
            return JsonResponse({
                'success': False,
                'error': 'Не корректоное значение результата',
            }, status=400)

        if test_item.min_value is not None and score < test_item.min_value:
            return JsonResponse({
                'success': False,
                'error': f'Результат не может быть меньше {test_item.min_value}'
            }, status=400)

        if test_item.max_value is not None and score > test_item.max_value:
            return JsonResponse({
                'success': False,
                'error': f'Результат не может быть боьше {test_item.min_value}'
            }, status=400)

        passed = is_score_passed(test_item, athlete, score)
        result = 'passed' if passed else 'failed'

    # Находим результат спортсмена по экзамену и упражнению и вносим результат
    updated = AssessmentResult.objects.filter(
        assessment_id=assessment_id,
        test_item_id=test_item_id,
        athlete_id=athlete_id
    ).update(score=score, result=result)

    if not updated:
        return JsonResponse({
            'success': False,
            'error': 'Результат не найден',
        }, status=404)
    return JsonResponse({
        'success': True,
        'score': score,
        'result': result
    }, status=200)


# Функция для получения данных станции
# станция это модальное окно для заполнения результатов экзамена
@role_required('Тренер')
def fetch_station_data(request):
    # Достаем группу
    group_id = request.GET.get('group')
    assessment_id = request.GET.get('assessment')
    # Берем испытания для группы сортирую подню начала в порядке убывания(от сегодня назад)
    assessment = get_group_assessment(group_id, assessment_id)

    # Если испытание не найдено возвращаем пустые данные
    if not assessment:
        return JsonResponse({
            'assessment_id': None,
            'test_items': [],
            'selected_test_item': None,
            'queue': []
        })
    # Список испытвний в экзамене(ищем через вид спрорта и этап подготовки)
    test_items = list(TestItem.objects.filter(
        sport_type=assessment.sport_type,
        stage=assessment.next_stage
    ).order_by('assessment_type', 'id'))

    test_item = request.GET.get('test_item')

    # Если выбрано конкретное испытание то возвращвем его
    if test_item:
        selected = get_object_or_404(TestItem, pk=test_item)
    # Если не выбрано выбираем первое испытние в котор не заполнены рез-ты
    else:
        selected = next(
            (i for i in test_items if AssessmentResult.objects.filter(
                assessment=assessment, test_item=i, result='empty'
            ).exists()),
            test_items[0]
            if test_items else None
        )
    items_data = []

    for item in test_items:
        qs = AssessmentResult.objects.filter(assessment=assessment, test_item=item)
        items_data.append({
            'id': item.id,
            'name': item.name,
            'unit': item.get_unit_display(),
            'assessment_type': item.assessment_type,
            'min_value': item.min_value,
            'max_value': item.max_value,
            'done': qs.exclude(result='empty').count(),
            'total': qs.count()
        })

    queue = []

    if selected:
        results = (
            AssessmentResult.objects.filter(assessment=assessment, test_item=selected)
                .select_related('athlete')  # select это загрузка связанных данных - информации о спортсмене
                .order_by('athlete__last_name', 'athlete__first_name')
        )
        queue = [{
            'athlete_id': i.athlete_id,
            'name': i.athlete.get_full_name(),
            'result': i.result,
            'score': i.score
        } for i in results]

    return JsonResponse({
        'assessment_id': assessment.id,
        'test_items': items_data,
        'selected_test_item': selected.id if selected else None,
        'selected_unit': selected.get_unit_display() if selected else '',
        'queue': queue
    })


# Возвращает все КПИ группы для выпадающего списка на экране
def list_group_periods(group):
    all_assessments = Assessment.objects.filter(group=group).order_by('-date_start', '-id')

    return [{
        'id': a.id,
        'name': a.name,
        'date_start': a.date_start.strftime('%d.%m.%Y'),
        'date_end': a.date_end.strftime('%d.%m.%Y'),
    } for a in all_assessments]


def build_exams_data(group, assessment_id=None):
    data = StudentGroup.objects.filter(group=group)
    students = CustomUser.objects.filter(
        pk__in=data.values('student')
    )

    # Сбор статистики по группе
    assessment = get_group_assessment(group, assessment_id)
    if assessment is None:
        return {
            'periods': [],
            'selected_assessment_id': None,
            'students_count': students.count(),
            'passed': 0,
            'absent': 0,
            'failed': 0,
            'passed_percent': 0,
            'absent_percent': 0,
            'failed_percent': 0,
            'avg_percent': 0,
            'thead': [],
            'table': {},
            'assessment': None,
        }

    test_items = list(TestItem.objects.filter(sport_type=assessment.sport_type, stage=assessment.next_stage).order_by(
        "assessment_type", "id"))
    thead = [{'id': test_item.id, 'name': test_item.name, 'unit': test_item.unit,
              'assessment_type': test_item.assessment_type} for test_item in test_items]

    assessment_result = AssessmentResult.objects.filter(assessment=assessment)
    total = students.count()
    total_test_items = len(test_items)  # Подсчет общего кол-ва испытаний
    results_by_athlete = defaultdict(dict)  # default_dict - дает возможность создать вложенный словарь
    athlete_names = {}

    for item in assessment_result:
        results_by_athlete[item.athlete_id][item.test_item_id] = item

    stats_dict = {
        'passed': 0,
        'failed': 0,
        'absent': 0
    }
    # Подсчет процента сдавших и не сдавших

    table = {}
    # Переменные для подсчета среднего процента по группе
    total_percent_sum = 0
    total_percent_count = 0

    for student in students.order_by('last_name', 'first_name'):
        athlete_id = student.id
        results_by_item = results_by_athlete.get(athlete_id, {})
        statuses = [r.result for r in results_by_item.values()]
        countable = [i for i in statuses if i in ('failed', 'passed')]
        items = total_test_items - statuses.count('exempted')
        total_percent = (
            round(statuses.count('passed') / items * 100)
            if items > 0 and countable
            else None
        )
        if total_percent is not None and total_percent >= KPI_PASS_PERCENT:
            status = "passed"
        elif "failed" in statuses:
            status = "failed"
        elif "absent" in statuses:
            status = "absent"
        else:
            status = None

        if status:
            stats_dict[status] += 1

        if total_percent is not None:
            total_percent_sum += total_percent
            total_percent_count += 1

        tests = []
        for item in test_items:
            result_row = results_by_item.get(item.id)
            if result_row is None:
                tests.append({
                    'name': item.name,
                    'score': '-',
                    'result': 'empty'
                })
            else:
                tests.append({
                    'name': item.name,
                    'score': result_row.score if result_row.score is not None else '-',
                    'result': result_row.result
                })
        table[athlete_id] = {
            'athlete': student.get_full_name(),
            'total_percent': total_percent,
            'tests': tests,
            'status': status
        }

    percents = {
        f'{key}_percent': round(value / total * 100) if total else 0
        for key, value in stats_dict.items()
    }
    avg_percent = (
        round(total_percent_sum / total_percent_count)
        if total_percent_count else 0
    )

    return {
        'students_count': total,
        **stats_dict,
        **percents,
        'avg_percent': avg_percent,
        'pass_percent': KPI_PASS_PERCENT,
        'table': table,
        'thead': thead,
        'periods': list_group_periods(group),
        'selected_assessment_id': assessment.id,
        'assessment': {
            'name': assessment.name,
            'group': str(assessment.group),
            'next_stage': assessment.next_stage,
            'date_start': assessment.date_start.strftime('%d.%m.%Y'),
            'date_end': assessment.date_end.strftime('%d.%m.%Y'),
            'year': assessment.date_start.year,
            'group_stage': assessment.group.stage,
            'coach': assessment.coach.get_short_name(),
        }
    }
