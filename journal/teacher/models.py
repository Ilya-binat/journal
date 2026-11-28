import os.path
from django.db import models
from datetime import date
# Модель Д.З
from .homework_files import file_kind


class Homework(models.Model):
    DRAFT = 'draft'
    ACTIVE = 'active'
    CLOSED = 'closed'

    STATUS_CHOICES = [
        (DRAFT, 'Черновик'),
        (ACTIVE, 'Активно'),
        (CLOSED, 'Закрыто'),
    ]
    group = models.ForeignKey(
        'administrator.Group',
        on_delete=models.CASCADE,
        related_name='homeworks'
    )
    author = models.ForeignKey(
        'users.CustomUser',
        on_delete=models.SET_NULL,
        null=True,
        related_name='homeworks'
    )
    title = models.CharField(max_length=255)
    text = models.TextField()
    date = models.DateField(auto_now_add=True)
    deadline = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=ACTIVE)

    class Meta:
        ordering = ['-date', '-id']

    def __str__(self):
        return f'{self.group}:{self.title}'



class HomeworkFile(models.Model):
    homework = models.ForeignKey(Homework, on_delete=models.CASCADE, related_name='files')
    file = models.FileField(upload_to='homework/%Y/%m/%d')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return self.name

    @property
    def name(self):
        return os.path.basename(self.file.name)

    @property
    def kind(self):
        return file_kind(self.file.name) or 'doc'

    @property
    def size(self):
        try:
            return self.file.size
        except OSError:
            return 0
