from django.urls import path
from . import views

urlpatterns = [
    # Web URLs
    path('', views.task_list, name='task_list'),
    path('create/', views.create_task, name='create_task'),
    path('<int:task_id>/', views.task_detail, name='task_detail'),
    path('<int:task_id>/update/', views.update_task, name='update_task'),
    path('<int:task_id>/delete/', views.delete_task, name='delete_task'),
    path('reports/', views.task_reports, name='task_reports'),
    path('reports/<int:task_id>/', views.view_report, name='view_report'),
    
    # API URLs
    path('api/tasks/', views.TaskListAPI.as_view(), name='api_task_list'),
    path('api/tasks/<int:task_id>/', views.TaskUpdateAPI.as_view(), name='api_update_task'),
    path('api/tasks/<int:task_id>/report/', views.TaskReportAPI.as_view(), name='api_task_report'),
]



