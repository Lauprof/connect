from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .models import (
    MAX_DISTANCE_KM,
    MAX_PROFILE_PHOTO_PIXELS,
    MAX_PROFILE_PHOTOS,
    MAX_PROFILE_PHOTO_SIZE,
    Message,
    Profile,
)

User = get_user_model()


def add_bootstrap_classes(form):
    for field in form.fields.values():
        if isinstance(field.widget, forms.CheckboxSelectMultiple):
            class_name = "form-check-input"
        elif isinstance(field.widget, forms.HiddenInput):
            class_name = ""
        else:
            class_name = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
        current = field.widget.attrs.get("class", "")
        if class_name:
            field.widget.attrs["class"] = f"{current} {class_name}".strip()


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.ImageField):
    widget = MultipleFileInput

    def clean(self, data, initial=None):
        if not data:
            if self.required:
                return super().clean(data, initial)
            return []

        files = data if isinstance(data, (list, tuple)) else [data]
        if len(files) > MAX_PROFILE_PHOTOS:
            raise forms.ValidationError(
                f"You can have up to {MAX_PROFILE_PHOTOS} photos on your profile."
            )
        images = []
        for uploaded_file in files:
            image = super().clean(uploaded_file)
            if image.size > MAX_PROFILE_PHOTO_SIZE:
                raise forms.ValidationError("Each image must be 5 MB or smaller.")
            if image.image.width * image.image.height > MAX_PROFILE_PHOTO_PIXELS:
                raise forms.ValidationError(
                    "Image dimensions must not exceed 40 megapixels."
                )
            images.append(image)
        return images


class ConnectAuthenticationForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        add_bootstrap_classes(self)


class SignUpForm(UserCreationForm):
    email = forms.EmailField()

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        add_bootstrap_classes(self)


class ProfileForm(forms.ModelForm):
    max_distance_km = forms.IntegerField(
        min_value=1,
        max_value=MAX_DISTANCE_KM,
        initial=15,
        label="Maximum distance (km)",
        help_text="Suggestions with known distances must fit within both people's selected radius.",
    )
    looking_for = forms.MultipleChoiceField(
        choices=Profile.LookingFor.choices,
        label="What are you looking for?",
        help_text="Choose all that apply. Shared intentions are prioritized, but other compatible profiles can still appear.",
        widget=forms.CheckboxSelectMultiple,
    )
    latitude = forms.DecimalField(
        required=False,
        min_value=-90,
        max_value=90,
        max_digits=5,
        decimal_places=2,
        widget=forms.HiddenInput,
    )
    longitude = forms.DecimalField(
        required=False,
        min_value=-180,
        max_value=180,
        max_digits=5,
        decimal_places=2,
        widget=forms.HiddenInput,
    )
    photos = MultipleImageField(
        label="Profile photos",
        required=False,
        error_messages={"required": "Upload at least one profile photo."},
        help_text=f"Choose up to {MAX_PROFILE_PHOTOS} images. The first uploaded photo is shown as your main photo.",
        widget=MultipleFileInput(attrs={"accept": "image/*"}),
    )

    class Meta:
        model = Profile
        fields = (
            "display_name",
            "date_of_birth",
            "gender",
            "interested_in",
            "city",
            "bio",
            "looking_for",
            "max_distance_km",
            "latitude",
            "longitude",
        )
        widgets = {
            "date_of_birth": forms.DateInput(attrs={"type": "date"}),
            "bio": forms.Textarea(attrs={"rows": 4, "placeholder": "A little about you..."}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        existing_photos = (
            self.instance.photos.count() if self.instance.pk else 0
        )
        self.fields["photos"].required = existing_photos == 0
        add_bootstrap_classes(self)

    def clean_display_name(self):
        display_name = self.cleaned_data["display_name"].strip()
        if not display_name:
            raise forms.ValidationError("Add a name to show on your profile.")
        return display_name

    def clean_city(self):
        city = self.cleaned_data["city"].strip()
        if not city:
            raise forms.ValidationError("Add your city so people nearby can find you.")
        return city

    def clean_bio(self):
        bio = self.cleaned_data["bio"].strip()
        if not bio:
            raise forms.ValidationError("Add a short bio so people can get to know you.")
        return bio

    def clean(self):
        cleaned_data = super().clean()
        for field, message in (
            ("date_of_birth", "Add your date of birth."),
            ("gender", "Choose the gender that best describes you."),
            ("interested_in", "Choose who you'd like to meet."),
        ):
            if not cleaned_data.get(field):
                self.add_error(field, message)
        if (cleaned_data.get("latitude") is None) != (
            cleaned_data.get("longitude") is None
        ):
            raise forms.ValidationError(
                "Location coordinates must be set together. Use the location button or clear both."
            )

        new_photos = cleaned_data.get("photos", [])
        existing_count = self.instance.photos.count() if self.instance.pk else 0
        if not new_photos and not existing_count and not self.has_error("photos"):
            self.add_error("photos", "Upload at least one profile photo.")
        if existing_count + len(new_photos) > MAX_PROFILE_PHOTOS:
            self.add_error(
                "photos",
                f"You can have up to {MAX_PROFILE_PHOTOS} photos on your profile.",
            )
        return cleaned_data


class MessageForm(forms.ModelForm):
    class Meta:
        model = Message
        fields = ("body",)
        widgets = {
            "body": forms.TextInput(attrs={"placeholder": "Write a message...", "maxlength": 2000})
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        add_bootstrap_classes(self)

    def clean_body(self):
        body = self.cleaned_data["body"].strip()
        if not body:
            raise forms.ValidationError("Write a message before sending.")
        return body
