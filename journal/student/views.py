from django.shortcuts import render

from teacher.models import Homework


def schedule(request):
    return render(request, 'schedule.html')


def visible_homeworks(user):
    return Homework.objects.filter(
        group__group_students__student=user,
        status__in=[Homework.ACTIVE, Homework.CLOSED]
    )


def homework_list(request):
    pass


def homework_detail(request, pk):
    pass

# Create your views here.
