# urls.py
from django.urls import path
from . import views
urlpatterns = [

# Add this line for the index page
    path('', views.index_view, name='index_url'),

# Logout
    path('logout/', views.logout_view, name='logout_url'),





# Administrator

path('administrator/dashboard/', views.administrator_dashboard_view, name='administrator_dashboard_url'),

# Users
path('administrator/users/', views.administrator_users_view, name='administrator_users_url'),
path('administrator/users/add/', views.administrator_users_add_view, name='administrator_users_add_url'),
path('administrator/users/update/<int:user_id>/', views.administrator_users_update_view, name='administrator_users_update_url'),



path('administrator/budgets/', views.administrator_budgets_view, name='administrator_budgets_url'),
path('administrator/budgets/add/', views.administrator_budgets_add_view, name='administrator_budgets_add_url'),
path('administrator/budgets/update/<int:budget_id>/', views.administrator_budgets_update_view, name='administrator_budgets_update_url'),



path('administrator/proposals/', views.administrator_proposals_view, name='administrator_proposals_url'),
path('administrator/proposals/add/', views.administrator_proposals_add_view, name='administrator_proposals_add_url'),
path('administrator/proposals/update/<int:pk>/', views.administrator_proposals_update_view, name='administrator_proposals_update_url'),



path('projects/', views.administrator_projects_view, name='administrator_projects_url'),
path('projects/add/', views.administrator_projects_add_view, name='administrator_projects_add_url'),
path('projects/update/<int:pk>/', views.administrator_projects_update_view, name='administrator_projects_update_url'),



# Administrator Task Management
path('administrator/tasks/', views.administrator_task_list_view, name='administrator_task_list_url'),
path('administrator/tasks/create/', views.administrator_task_create_view, name='administrator_task_create_url'),
path('administrator/tasks/edit/', views.administrator_task_edit_view, name='administrator_task_edit_url'),



# Administrator Reports
path('administrator/reports/', views.administrator_reports_view, name='administrator_reports_url'),

# Administrator Settings
path('administrator/settings/', views.administrator_settings_view, name='administrator_settings_url'),

path('administrator/change-password/', views.administrator_change_password_view, name='administrator_change_password_url'),





















































]