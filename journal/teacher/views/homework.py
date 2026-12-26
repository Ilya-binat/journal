from datetime import date, timedelta

from django.contrib import messages
from django.db.models import Count, Q, F
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from teacher.forms import HomeworkForm
from teacher.homework_files import validate_files, ACCEPT
from teacher.models import Homework, HomeworkSubmission
from users.decorators import role_required
from users.models import *
from administrator.models import *

from teacher.models import *




@role_required('Тренер')
def homework_list(request):
    today = date.today()
    base = Homework.objects.filter(group__coach=request.user).select_related('group').prefetch_related('files')

    tab = request.GET.get('tab', 'all')
    group_id = request.GET.get('group', '')
    query = request.GET.get('q', '').strip()
    sort = request.GET.get('sort', 'new')
    # Не проверенные домашние задания
    pending_answers = HomeworkSubmission.objects.filter(
        homework__group__coach=request.user, status=HomeworkSubmission.PENDING
    )
    pending_homework_ids = pending_answers.values('homework_id')
    items = base
    if tab == 'review':
        items = items.filter(pk__in=pending_homework_ids)

    if tab in (Homework.DRAFT, Homework.CLOSED, Homework.ACTIVE):
        items = items.filter(status=tab)
    else:
        tab = 'all'

    if group_id.isdigit():
        items = items.filter(group_id=group_id)

    if query:
        items = items.filter(title__icontains=query)

    if sort == 'deadline':
        # сортируем по дате deadline в порядке возрастания
        items = items.order_by(F('deadline').asc(nulls_last=True), '-id')
    else:
        sort = 'new'
        items = items.order_by('-date', '-id')
    # Для каждого задания считается сколько ответов всего, сколько принято и сколько на проверке
    items = list(items.annotate(
        answers=Count('submissions'),
        pending=Count('submissions', filter=Q(submissions__status=HomeworkSubmission.PENDING)),
        accepted=Count('submissions', filter=Q(submissions__status=HomeworkSubmission.ACCEPTED)),
    ))

    group_sizes = dict(
        StudentGroup.objects.filter(group__coach=request.user)
            .values_list('group_id').annotate(n=Count('id'))
    )

    for hw in items:
        hw.group_size = group_sizes.get(hw.group_id, 0)
        hw.accepted_pct = hw.accepted * 100 // hw.group_size if hw.group_size else 0
        hw.pending_pct = hw.pending * 100 // hw.group_size if hw.group_size else 0
        hw.days_left = (hw.deadline - today).days if hw.deadline else None
        hw.overdue = hw.status == Homework.ACTIVE and hw.days_left is not None and hw.days_left < 0

    counts = base.aggregate(
        all=Count('id'),
        active=Count('id', filter=Q(status=Homework.ACTIVE)),
        closed=Count('id', filter=Q(status=Homework.CLOSED)),
        draft=Count('id', filter=Q(status=Homework.DRAFT))
    )
    counts['review'] = base.filter(pk__in=pending_homework_ids).count()

    active_qs = base.filter(status=Homework.ACTIVE)  # Активные дз
    overdue_qs = active_qs.filter(deadline__lt=today)  # Активные но просроченные
    soon_qs = active_qs.filter(deadline__gte=today,
                               deadline__lte=today + timedelta(days=3))  # Активные но с наступающим сроком сдачи
    return render(request, 'homework_list.html', {
        'items': items,
        'counts': counts,
        'pending_total': pending_answers.count(),
        'overdue_count': overdue_qs.count(),
        'soon_count': soon_qs.count(),
        'attention': overdue_qs.order_by('deadline')[:5],
        'upcoming': active_qs.filter(deadline__gte=today).order_by('deadline')[:5],
        'groups': Group.objects.filter(coach=request.user),
        'selected_group': group_id,
        'query': query,
        'sort': sort,
        'current_tab': tab,
    })


# Сохраняет загруженные файлы и удаляет те что тренер отметил галочкой
def save_homework_files(homework, files, remove_ids):
    for hw_file in homework.files.filter(pk__in=remove_ids):
        hw_file.file.delete(save=False)
        hw_file.delete()

    for uploaded in files:
        HomeworkFile.objects.create(homework=homework, file=uploaded)


@role_required('Тренер')
def homework_create(request):
    form = HomeworkForm(request.POST or None, coach=request.user)
    files = request.FILES.getlist('files')
    file_errors = []
    action = request.POST.get('action')

    if request.method == 'POST':
        file_errors = validate_files(files)
        if form.is_valid() and not file_errors:
            homework = form.save(commit=False)
            homework.author = request.user
            homework.status = Homework.DRAFT if action == 'draft' else Homework.ACTIVE
            homework.save()
            save_homework_files(homework, files, [])
            messages.success(request, 'Черновик сохранен' if action == 'draft' else 'Задание добавлено')
            return redirect('teacher:homework_list')
    return render(request,
                  'homework_create.html',
                  {'form': form, 'title': 'Новое задание',
                   'homework': None, 'file_errors': file_errors, 'file_accept': ACCEPT,
                   })


@role_required('Тренер')
def homework_edit(request, pk):
    homework = get_object_or_404(Homework, pk=pk, group__coach=request.user)
    form = HomeworkForm(request.POST or None, instance=homework, coach=request.user)
    files = request.FILES.getlist('files')
    file_errors = []

    if request.method == 'POST':
        remove_ids = [int(i) for i in request.POST.getlist('remove_files') if i.isdigit()]
        kept = [f for f in homework.files.all() if f.pk not in remove_ids]
        file_errors = validate_files(files, len(kept), sum(f.size for f in kept))

        if form.is_valid() and not file_errors:
            homework = form.save(commit=False)
            action = request.POST.get('action')

            if action == Homework.DRAFT:
                homework.status = Homework.DRAFT
            elif action == 'publish' and homework.status == Homework.DRAFT:
                homework.status = Homework.ACTIVE

            homework.save()
            save_homework_files(homework, files, remove_ids)

            messages.success(request, 'Задание обновлено')
            return redirect('teacher:homework_list')

    return render(request, 'homework_create.html',
                  {'form': form, 'homework': homework, 'title': 'Редактирование задания',
                   'file_errors': file_errors, 'file_accept': ACCEPT})


@role_required('Тренер')
@require_POST
def homework_delete(request, pk):
    homework = get_object_or_404(Homework, pk=pk, group__coach=request.user)
    title = homework.title

    # Удаляем файлы с диска: новые вложения (HomeworkFile) и старое поле file, если оно ещё есть
    for attachment in homework.files.all():
        attachment.file.delete(save=False)
    if getattr(homework, 'file', None):
        homework.file.delete(save=False)

    homework.delete()
    messages.success(request, f'Задание «{title}» удалено')

    # Возвращаемся на ту же вкладку и с теми же фильтрами, с которых удаляли
    next_url = request.POST.get('next')
    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect('teacher:homework_list')


@role_required('Тренер')
@require_POST
def homework_status(request, pk):
    homework = get_object_or_404(Homework, pk=pk, group__coach=request.user)
    new_status = request.POST.get('status')

    if new_status in dict(Homework.STATUS_CHOICES):
        homework.status = new_status
        homework.save(update_fields=['status'])
        messages.success(request, 'Статус задания обнавлен')
    return redirect('teacher:homework_list')


# Страница задания для тренера, ответы всех спортсменов группы
@role_required('Тренер')
def homework_detail(request, pk):
    homework = get_object_or_404(
        Homework.objects.select_related('group').prefetch_related('files'),
        pk=pk, group__coach=request.user
    )
    submissions = {
        s.student_id: s
        for s in homework.submissions.select_related('student').prefetch_related('files')
    }

    students = [
        sg.student for sg in StudentGroup.objects
            .filter(group=homework.group)
            .select_related('student')
            .order_by('student__last_name', 'student__first_name')
    ]
    order = {'pending': 0, 'returned': 1, 'none': 2, 'accepted': 3}
    rows = []

    for student in students:
        submission = submissions.get(student.pk)
        rows.append({'student': student, 'sub': submission, 'state': submission.status if submission else 'none'})
    rows.sort(key=lambda r: order[r['state']])

    stats = {
        'total': len(rows),
        'pending': sum(1 for r in rows if r['state'] == 'pending'),
        'accepted': sum(1 for r in rows if r['state'] == 'accepted'),
        'returned': sum(1 for r in rows if r['state'] == 'returned'),
        'none': sum(1 for r in rows if r['state'] == 'none'),
    }

    return render(request, 'homework_detail.html',
                  {'homework': homework, 'stats': stats, 'rows': rows})


@role_required('Тренер')
def homework_review(request, pk, sub_pk):
    submission = get_object_or_404(HomeworkSubmission, pk=sub_pk, homework_id=pk, homework__group__coach=request.user)
    action = request.POST.get('action')
    comment = request.POST.get('comment', '').strip()

    if action == 'return' and not comment:
        messages.error(request, 'Что бы вернуть работу напишите комментарий')
    elif action in ('accept', 'return'):
        submission.status = HomeworkSubmission.ACCEPTED if action == 'accept' else HomeworkSubmission.RETURNED
        submission.coach_comment = comment
        submission.reviewed_at = timezone.now()
        submission.save()
        messages.success(request, 'Работа принята' if action == 'accept' else 'Работа возвращена на доработку')

    return redirect(f'{reverse("teacher:homework_detail", args=[pk])}#answer-{sub_pk}')




