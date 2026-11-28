from django import forms
from administrator.models import Group
from .models import Homework
from datetime import date


class HomeworkForm(forms.ModelForm):
    class Meta:
        model = Homework
        fields = ['group', 'title', 'text', 'deadline']
        labels = {
            'group': 'Группа',
            'title': 'Тема',
            'text': 'Задание',
            'deadline': 'Срок выполнения',
        }
        widgets = {
            'group': forms.Select(attrs={'class': 'form-select'}),
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'text': forms.Textarea(attrs={'class': 'form-control', 'rows': 5}),
            'deadline': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}, format='%Y-%m-%d'),
        }

    def __init__(self, *args, coach=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['group'].queryset = Group.objects.filter(coach=coach)
        self.fields['group'].empty_label = 'Выберите группу'

    def clean(self):
        cleaned = super().clean()
        deadline = cleaned.get('deadline')
        start = self.instance.date if self.instance.pk else date.today()
        if deadline and deadline < start:
            self.add_error('deadline', 'Срок выполнения не может быть раньше даты выдачи')
        return cleaned
