from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from .membership import *
from .models import StudentGroup


@receiver(post_save, sender=StudentGroup)
def student_group_saved(sender, instance, **kwargs):
    sync_membership(instance)


@receiver(post_delete, sender=StudentGroup)
def student_group_deleted(sender, instance, **kwargs):
    close_membership(instance.student_id, instance.group_id, getattr(instance, '_left_reason', ''))
