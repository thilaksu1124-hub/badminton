import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'BCB.settings')
django.setup()

from booking.models import Court

# Create courts if they don't exist
courts = [
    {'court_number': 1, 'court_type': 'wooden', 'hourly_rate': 500},
    {'court_number': 2, 'court_type': 'synthetic', 'hourly_rate': 600},
    {'court_number': 3, 'court_type': 'wooden', 'hourly_rate': 500},
]

for court_data in courts:
    court, created = Court.objects.get_or_create(
        court_number=court_data['court_number'],
        defaults={
            'court_type': court_data['court_type'],
            'hourly_rate': court_data['hourly_rate'],
            'is_available': True
        }
    )
    if created:
        print(f"Created Court {court_data['court_number']}")
    else:
        print(f"Court {court_data['court_number']} already exists")

print("Courts setup complete!")
