from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),

    path('login/', views.login_view, name='login'),
    path('signup/', views.signup_view, name='signup'),
    path('forget-password/', views.forget_password, name='forget_password'),

    path('court-booking/', views.court_booking, name='court_booking'),
    path('book-court/<int:court_id>/', views.book_court, name='book_court'),
    path('booking-confirmation/<int:booking_id>/', views.booking_confirmation, name='booking_confirmation'),
    path('my-bookings/', views.my_bookings, name='my_bookings'),
    path('booking/delete/<int:booking_id>/', views.delete_booking, name='delete_booking'),
    path('booking/download-pdf/<int:booking_id>/', views.download_booking_pdf, name='download_booking_pdf'),

    path('players/', views.player_list, name='player_list'),
    path('players/add/', views.add_player, name='add_player'),
    path('players/edit/<int:player_id>/', views.edit_player, name='edit_player'),
    path('players/delete/<int:player_id>/', views.delete_player, name='delete_player'),
]
