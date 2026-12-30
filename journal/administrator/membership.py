from django.utils import timezone
from .models import GroupMembership

DEFAULT_LEFT_REASON = 'Выбыл из группы'


# Приводит истоию в соответствие с текущим составом после создания или перевода
def sync_membership(student_group):
    today = timezone.localdate()
    opened = GroupMembership.objects.filter(student_id=student_group.student_id, left_at__isnull=True)

    # Если уже состоит в этой группе то ничего не меняем
    if opened.filter(group_id=student_group.group_id).exists():
        return

    opened.update(
        left_at=today,
        left_reason=f'Переведен в группу - {student_group.group.group_name}'
    )
    GroupMembership.objects.create(
        student_id=student_group.student_id,
        group_id=student_group.group_id,
        joined_at=today
    )


# Фиксирует выбывание из группы
def close_membership(student_id, group_id, reason):
    GroupMembership.objects.filter(
        student_id=student_id,
        group_id=group_id,
        left_at__isnull=True
    ).update(left_at=timezone.localdate(), left_reason=reason or DEFAULT_LEFT_REASON)




