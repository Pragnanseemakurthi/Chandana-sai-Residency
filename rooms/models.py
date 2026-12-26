from django.db import models

from config.validators import validate_whole_rupees


class Room(models.Model):

    ROOM_TYPES = [
        ('DELUXE', 'Deluxe'),
        ('SUITE', 'Suite'),
    ]

    STATUS_CHOICES = [
        ('AVAILABLE', 'Available'),
        ('OCCUPIED', 'Occupied'),
        ('MAINTENANCE', 'Maintenance'),
    ]

    room_number = models.CharField(
        max_length=10,
        unique=True
    )

    room_type = models.CharField(
        max_length=20,
        choices=ROOM_TYPES
    )

    price_per_night = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[validate_whole_rupees],
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='AVAILABLE'
    )

    is_active = models.BooleanField(default=True)

    class Meta:
        indexes = [
            models.Index(fields=["is_active", "status", "room_number"]),
        ]

    def __str__(self):
        return f"Room {self.room_number}"