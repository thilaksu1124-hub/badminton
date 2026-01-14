from django.db import models
from django.contrib.auth.models import User

class Player(models.Model):
    name = models.CharField(max_length=100)
    phone = models.CharField(max_length=15)
    email = models.EmailField()

    def __str__(self):
        return self.name


class Court(models.Model):
    COURT_TYPE_CHOICES = [
        ('wooden', 'Wooden Court'),
        ('synthetic', 'Synthetic Court'),
    ]
    
    court_number = models.IntegerField(unique=True)
    court_type = models.CharField(max_length=20, choices=COURT_TYPE_CHOICES)
    hourly_rate = models.DecimalField(max_digits=10, decimal_places=2, default=500.00)
    is_available = models.BooleanField(default=True)
    
    class Meta:
        ordering = ['court_number']
    
    def __str__(self):
        return f"Court {self.court_number} ({self.get_court_type_display()})"


class CourtBooking(models.Model):
    BOOKING_STATUS = [
        ('pending', 'Pending'),
        ('confirmed', 'Confirmed'),
        ('cancelled', 'Cancelled'),
    ]
    
    player = models.ForeignKey(Player, on_delete=models.CASCADE)
    court = models.ForeignKey(Court, on_delete=models.CASCADE)
    booking_date = models.DateField()
    booking_time = models.TimeField()
    duration_hours = models.IntegerField(default=1)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=BOOKING_STATUS, default='confirmed')
    payment_status = models.CharField(
        max_length=20,
        choices=[('pending', 'Pending'), ('paid', 'Paid')],
        default='pending'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    
    def __str__(self):
        return f"{self.player.name} - {self.court} on {self.booking_date} at {self.booking_time}"
    
    class Meta:
        ordering = ['-created_at']
