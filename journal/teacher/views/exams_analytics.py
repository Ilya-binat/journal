from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone

from teacher.utils import get_group_assessment
from users.decorators import role_required
from users.models import *

from administrator.models import *


@role_required('Тренер')
def fetch_athlete_dynamics(request):
    """История спортсмена и рейтинг текущего состава его группы по каждому КПИ."""
    from math import isfinite

    try:
        group_id = int(request.GET.get('group', ''))
        athlete_id = int(request.GET.get('athlete', ''))
    except (TypeError, ValueError):
        return JsonResponse({'success': False, 'error': 'Некорректная группа или спортсмен'}, status=400)

    group = get_object_or_404(Group, pk=group_id, coach=request.user)
    students = list(CustomUser.objects.filter(
        pk__in=StudentGroup.objects.filter(group=group).values('student')
    ).order_by('last_name', 'first_name', 'id'))
    athlete = next((student for student in students if student.id == athlete_id), None)
    if athlete is None:
        return JsonResponse({'success': False, 'error': 'Спортсмен не состоит в этой группе'}, status=404)

    assessments = list(Assessment.objects.filter(group=group).order_by('date_start', 'id'))
    period_index = {assessment.id: i for i, assessment in enumerate(assessments)}
    # Каталог нужен и для испытаний, по которым ещё нет ни одной записи.
    items = list(TestItem.objects.filter(
        sport_type_id__in={assessment.sport_type_id for assessment in assessments},
        stage__in={assessment.next_stage for assessment in assessments},
    ).order_by('assessment_type', 'id'))
    programs = {
        assessment.id: {item.id for item in items
                        if item.sport_type_id == assessment.sport_type_id
                        and item.stage == assessment.next_stage}
        for assessment in assessments
    }
    results = list(AssessmentResult.objects.filter(
        assessment__in=assessments, athlete_id__in=[student.id for student in students]
    ).select_related('test_item').order_by('id'))
    items_by_id = {item.id: item for item in items}
    for result in results:
        items_by_id[result.test_item_id] = result.test_item
        programs[result.assessment_id].add(result.test_item_id)

    def finite(value):
        return value if value is not None and isfinite(value) else None

    tests = {}
    for item in items_by_id.values():
        norm = (item.max_cor_male if athlete.gender == 'Мужчина' else
                item.max_cor_female if athlete.gender == 'Женщина' else None)
        tests[item.id] = {
            'id': item.id, 'name': item.name, 'unit': item.get_unit_display(),
            'assessment_type': item.assessment_type,
            'norm': finite(norm), 'norm_male': finite(item.max_cor_male),
            'norm_female': finite(item.max_cor_female),
            'better_direction': item.better_direction,
            'values': [None] * len(assessments),
            'rankings': [[] for _ in assessments],
        }
    # При дубликатах используем последнюю запись, не считаем одного участника дважды.
    unique_results = {(r.assessment_id, r.athlete_id, r.test_item_id): r for r in results}
    names = {student.id: student.get_full_name() for student in students}
    totals = {a.id: {s.id: {'passed': 0, 'filled': 0} for s in students} for a in assessments}
    for result in unique_results.values():
        index = period_index[result.assessment_id]
        test = tests[result.test_item_id]
        score = finite(result.score)
        if result.athlete_id == athlete_id:
            test['values'][index] = {'score': score, 'result': result.result}
        total = totals[result.assessment_id][result.athlete_id]
        if result.result == 'passed':
            total['passed'] += 1
        if score is not None and result.result in ('passed', 'failed'):
            total['filled'] += 1
            test['rankings'][index].append({
                'athlete_id': result.athlete_id, 'name': names[result.athlete_id], 'score': score,
            })

    for test in tests.values():
        for ranking in test['rankings']:
            ranking.sort(key=lambda row: row['score'], reverse=test['better_direction'] != 'lower')
            previous_score, rank = None, 0
            for position, row in enumerate(ranking, 1):
                if row['score'] != previous_score:
                    rank = position
                row['rank'] = rank
                previous_score = row['score']

    periods = []
    for assessment in assessments:
        total = totals[assessment.id][athlete_id]
        eligible = [row for row in totals[assessment.id].values() if row['filled']]
        rank = (1 + sum(row['passed'] > total['passed'] for row in eligible)) if total['filled'] else None
        periods.append({
            'id': assessment.id, 'label': assessment.date_start.strftime('%d.%m.%Y'),
            'name': assessment.name, 'date_start': assessment.date_start.isoformat(),
            'future': assessment.date_start > timezone.localdate(),
            'invalid_dates': assessment.date_end < assessment.date_start,
            'test_ids': sorted(programs[assessment.id]),
            'summary': {**total, 'total': len(programs[assessment.id]), 'rank': rank,
                        'participants': len(eligible),
                        'ties': sum(row['passed'] == total['passed'] for row in eligible) if rank else 0},
        })
    return JsonResponse({
        'success': True, 'periods': periods,
        'tests': sorted(tests.values(), key=lambda test: (test['assessment_type'], test['id'])),
        'athlete_id': athlete_id, 'students_count': len(students),
    })


# Функция аналитики КПИ:по каждому испытанию-кто сдал, кто не ссдал, сколько не хватило до норматива
@role_required('Тренер')
def fetch_exams_analytics(request):
    group = request.GET.get('group')
    assessment_id = request.GET.get('assessment')
    assessment = get_group_assessment(group, assessment_id)

    if assessment is None:
        return JsonResponse({
            "assessment": None,
            "tests": []
        })

    test_items = list(TestItem.objects.filter(
        sport_type=assessment.sport_type, stage=assessment.next_stage
    ).order_by("assessment_type", "id"))
    students = list(
        CustomUser.objects.filter(
            id__in=StudentGroup.objects.filter(group=group).values("student")).order_by("last_name", "first_name")
    )
    results = {
        (r.athlete_id, r.test_item_id): r for r in AssessmentResult.objects.filter(assessment=assessment)
    }

    tests = []

    for item in test_items:
        counts = {
            "passed": 0,
            "failed": 0,
            "absent": 0,
            "empty": 0,
            "exempted": 0
        }

        rows = []

        for student in students:
            res = results.get((student.id, item.id))
            result = res.result if res else "empty"
            score = res.score if res else None

            counts[result] = counts.get(result, 0) + 1
            genders = {
                "Мужчина": 'male',
                "Женщина": 'female'
            }
            gender = genders.get(student.gender)
            norm = item.max_cor_male if gender == 'male' else item.max_cor_female

            gap = None

            if result == 'failed' and score is not None and norm is not None:
                gap = round(score - norm if item.better_direction == 'lower' else norm - score, 2)

                if gap < 0:
                    gap = None

            rows.append({
                "athlete_id": student.id,
                "name": student.get_full_name(),
                "gender": gender,
                "result": result,
                "score": score,
                "norm": norm,
                "gap": gap,
            })

        tests.append({
            "id": item.id,
            "name": item.name,
            "type": item.assessment_type,
            "unit": item.get_unit_display(),
            "better_direction": item.better_direction,
            "counts": counts,
            "rows": rows,
        })

    return JsonResponse({
        "assessment": {
            "name": assessment.name,
            "date_start": assessment.date_start.strftime('%d.%m.%Y'),
            "date_end": assessment.date_end.strftime('%d.%m.%Y'),
        },
        "student_count": len(students),
        "tests": tests,
    })


# Функция сравнения периодов:все экзамены группы, результаты спортсменов по каждому испытанию.
# Один и тот же тест на разных этапах - разные test_item склеиваются по типу и названию. Пары периодов и их рпзницу будет
# считать frontend

@role_required('Тренер')
def fetch_exams_comparison(request):
    group_pk = request.GET.get('group')
    group = get_object_or_404(Group, pk=group_pk, coach=request.user)
    assessments = list(Assessment.objects.filter(group=group).order_by('date_start', 'id'))
    students = list(CustomUser.objects.filter(
        id__in=StudentGroup.objects.filter(group=group).values('student')
    ).order_by('last_name', 'first_name', 'id'))
    results = AssessmentResult.objects.filter(
        assessment__in=assessments, athlete__in=students
    )

    tests = {}

    for res in results:
        item = res.test_item
        key = (item.assessment_type, item.name.strip().lower())
        test = tests.setdefault(key, {
            'key': '%s:%s' % key,
            'name': item.name,
            'type': item.assessment_type,
            'unit': item.get_unit_display(),
            'better_direction': item.better_direction,
            'values': {},
        })

        score = res.score if res.result in ('passed', 'failed') else None
        test['values'].setdefault(res.athlete_id, {})[str(res.assessment_id)] = {
            'score': score,
            'result': res.result,
        }

    out_tests = []

    for test in tests.values():
        rows = [{
            'athlete_id': student.id,
            'name': student.get_full_name(),
            'values': test['values'].get(student.id, {})
        } for student in students]
        out_tests.append(
            {key: value for key, value in test.items() if key != 'values'} | {'rows': rows}
        )

    out_tests.sort(key=lambda t: (t['type'], t['name']))

    return JsonResponse({
        'periods': [{
            'id': a.id,
            'name': a.name,
            'date_start': a.date_start.strftime('%d.%m.%Y'),
            'date_end': a.date_end.strftime('%d.%m.%Y'),
        } for a in assessments],
        'tests': out_tests
    })
