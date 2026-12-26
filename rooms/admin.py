from django import forms
from django.contrib import admin
from django.db import models

from .models import Room


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    formfield_overrides = {
        models.DecimalField: {
            "widget": forms.NumberInput(attrs={
                "min": "0",
                "step": "1",
                "inputmode": "numeric",
            }),
        },
    }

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