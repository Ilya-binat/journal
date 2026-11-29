from.views import *
from django.urls import path

urlpatterns = [
        path('schedule/', schedule, name ='schedule'),
        path('homework/', homework_list, name ='homework_list'),
        path('homework/<int:pk>', homework_detail, name ='homework_detail'),

]