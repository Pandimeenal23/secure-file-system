from django.urls import path
from . import views

urlpatterns = [
    path('', views.login_step1, name='home'),
    path('login/', views.login_step1, name='login_step1'),
    path('login/step2/', views.login_step2, name='login_step2'),
    path('login/step3/', views.login_step3, name='login_step3'),
    path('login/step4/', views.login_step4, name='login_step4'),
    path('register/', views.register, name='register'),
    path('setup-totp/<int:user_id>/', views.setup_totp, name='setup_totp'),
    path('fake-dashboard/', views.fake_dashboard, name='fake_dashboard'),
    path('logout/', views.logout_view, name='logout'),
    path('password-update/<int:user_id>/', views.password_update, name='password_update'),
    path('fake-dashboard/', views.fake_dashboard, name='fake_dashboard'),
    ]