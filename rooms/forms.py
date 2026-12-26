from django import forms
from .models import Room


class RoomForm(forms.ModelForm):

    class Meta:
        model = Room
        fields = [
            "room_number",
            "room_type",
            "price_per_night",
        ]

        widgets = {
            "room_number": forms.TextInput(attrs={
                "placeholder": "Example: 209",
                "class": "form-control",
            }),
            "room_type": forms.Select(attrs={
                "class": "form-control",
            }),
            "price_per_night": forms.NumberInput(attrs={
                "min": "1",
                "step": "1",
                "inputmode": "numeric",
                "placeholder": "Price per night",
                "class": "form-control",
            }),
        }

    def clean_room_number(self):
        room_number = self.cleaned_data["room_number"].strip()

        existing = Room.objects.filter(room_number__iexact=room_number)

        if self.instance.pk:
            existing = existing.exclude(pk=self.instance.pk)

        if existing.exists():
            raise forms.ValidationError(
                "A room with this room number already exists."
            )

        return room_number

    def clean_price_per_night(self):
        price = self.cleaned_data["price_per_night"]

        if price <= 0:
            raise forms.ValidationError(
                "Room price must be greater than zero."
            )

        return price