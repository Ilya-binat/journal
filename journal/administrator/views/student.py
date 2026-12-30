from django.shortcuts import render, get_object_or_404
from ..forms import *
from django.http import JsonResponse
import json
from ..models import *
from users.decorators import role_required


#  Выводим список спортсменов в зависимости от роли 'Если АДМИН, то все иначе только ПРЕПОДАВАТЕЛЬ'
@role_required('Администратор', 'Тренер')
def students(request):
    if request.user.role == 'Администратор':
        student_list = CustomUser.objects.filter(role='Спортсмен')
    else:
        student_list = (
            CustomUser.objects.filter(
                role='Спортсмен',
                current_groups__group__coach=request.user
            )
                .distinct()
        )

    return render(request, "students.html", {"students": student_list})


# Отвечает за открытие модального окна и вывода информации и показ группы к которой студент прикреплен
@role_required('Администратор')
def student(request, pk):
    student_data = get_object_or_404(CustomUser, pk=pk)

    student_group = student_data.current_groups.first()

    if student_group:
        current_group = [
            {
                "id": student_group.group.id,
                "group_name": student_group.group.group_name
            }
        ]
    else:
        current_group = []

    all_groups = list(
        Group.objects.values("id", "group_name")
    )

    return JsonResponse({
        "student_id": student_data.id,
        "current_group": current_group,
        "all_groups": all_groups,
    })


@role_required('Администратор')
def save_student_group(request, pk):
    student = get_object_or_404(CustomUser, pk=pk)
    data = json.loads(request.body)
    groups = data.get("group", [])

    if not groups:
        return JsonResponse(
            {"error": "Группа не выбрана"},
            status=400
        )

    group = get_object_or_404(Group, pk=groups[0])
    student_groups = list(StudentGroup.objects.filter(student=student))

    if not student_groups:
        StudentGroup.objects.create(student=student, group=group)
    for student_group in student_groups:
        if student_group.group_id != group.id:
            student_group.group = group
            student_group.save(update_fields=['group'])

    return JsonResponse({"status": "ok"})


@role_required('Администратор')
def delete_student_group(request, pk):
    student_group = get_object_or_404(StudentGroup, pk=pk)

    if request.method == "POST":
        student_group._left_reason = request.POST.get('reason', '').strip()[:255]
        student_group.delete()

    return JsonResponse({"status": "ok"})


@role_required('Администратор')
def get_students_list(request, pk):
    group = get_object_or_404(Group, pk=pk)

    student_list = StudentGroup.objects.filter(
        group=group
    ).select_related("student")

    response = []

    for student_group in student_list:
        response.append(
            {
                "id": student_group.student.id,
                "full_name": student_group.student.get_full_name(),
            }
        )

    response = sorted(
        response, key=lambda x: x["full_name"]
    )

    return JsonResponse({"students": response, "group_name": group.group_name})
