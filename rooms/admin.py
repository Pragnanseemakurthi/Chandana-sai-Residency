from django.contrib import admin
from .models import Room


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):

    list_display = (
        'room_number',
        'room_type',
        'price_per_night',
        'status',
        'is_active',
    )

    list_filter = (
        'room_type',
        'status',
        'is_active',
    )

    search_fields = ('room_number',)