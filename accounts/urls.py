from django.urls import path
from . import views

urlpatterns = [
    # Web URLs
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('dashboard/', views.dashboard_view, name='dashboard'),
    path('superadmin-dashboard/', views.superadmin_dashboard, name='superadmin_dashboard'),
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('user-dashboard/', views.user_dashboard, name='user_dashboard'),
    path('manage-users/', views.manage_users, name='manage_users'),
    path('create-user/', views.create_user, name='create_user'),
    path('edit-user/<int:user_id>/', views.edit_user, name='edit_user'),
    
    path('', views.login_view, name='home'),
    
    path('api/register/', views.UserRegistrationAPI.as_view(), name='api_register'),
    path('api/login/', views.UserLoginAPI.as_view(), name='api_login'),
    path('api/logout/', views.UserLogoutAPI.as_view(), name='api_logout'),
]


