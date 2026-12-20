from django.urls import path
from .import views

urlpatterns = [
    path('schedule/', views.teacher_schedule, name='schedule'),
    path('mark_attendance/<int:slot_id>', views.mark_attendance, name='mark_attendance'),
    path('save_slot_notes/<int:slot_id>', views.save_slot_notes, name="save_slot_notes"),
    path('save_attendance/<int:slot_id>', views.save_all_attendance, name='save_all_attendance'),
    path('attendance_report/', views.attendance_report, name = 'attendance_report'),
    path('attendance/data/', views.attendance_report_data, name='attendance_report_data'),
    path('exams/', views.exams, name='exams'),
    path('fetch_exams_data/', views.fetch_exams_data, name='fetch_exams_data'),
    path('add_exam_result/', views.add_exam_result, name='add_exam_result'),
    path('fetch_station_data/', views.fetch_station_data, name='fetch_station_data'),
    path('fetch_athlete_dynamics/', views.fetch_athlete_dynamics, name='fetch_athlete_dynamics'),
    path('export_exams_excel/', views.export_exams_excel, name='export_exams_excel'),
    path('fetch_exams_analytics/', views.fetch_exams_analytics, name='fetch_exams_analytics'),
    path('fetch_exams_comparison/', views.fetch_exams_comparison, name='fetch_exams_comparison'),
    path('homework/', views.homework_list, name='homework_list'),
    path('homework/create', views.homework_create, name='homework_create'),
    path('homework/<int:pk>/edit', views.homework_edit, name='homework_edit'),
    path('homework_status/<int:pk>', views.homework_status, name='homework_status'),
    path('homework/<int:pk>/delete', views.homework_delete, name='homework_delete'),
    path('homework/<int:pk>/', views.homework_detail, name='homework_detail'),
    path('homework/<int:pk>/review/<int:sub_pk>', views.homework_review, name='homework_review'),
]
