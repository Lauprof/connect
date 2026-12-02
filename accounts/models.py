from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.core.validators import MaxValueValidator, MinValueValidator
from django.utils import timezone

MAX_PROFILE_PHOTO_SIZE = 5 * 1024 * 1024
MAX_PROFILE_PHOTO_PIXELS = 40_000_000
MAX_PROFILE_PHOTOS = 4
MAX_DISTANCE_KM = 500


class Profile(models.Model):
    class Gender(models.TextChoices):
        WOMAN = "woman", "Woman"
        MAN = "man", "Man"
        NONBINARY = "nonbinary", "Non-binary"
        OTHER = "other", "Other"

    class Interest(models.TextChoices):
        WOMEN = "woman", "Women"
        MEN = "man", "Men"
        NONBINARY = "nonbinary", "Non-binary people"
        OTHER = "other", "Other"
        ANY = "any", "Everyone"

    class LookingFor(models.TextChoices):
        SHORT_TERM = "short_term", "Short-term fun"
        FRIENDSHIP = "friendship", "Friendship"
        LONG_TERM = "long_term", "Long-term relationship"
        NOT_SURE = "not_sure", "Not sure yet"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )
    display_name = models.CharField(max_length=60, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=12, choices=Gender.choices, blank=True)
    interested_in = models.CharField(
        max_length=12, choices=Interest.choices, blank=True
    )
    city = models.CharField(max_length=80, blank=True)
    bio = models.CharField(max_length=500, blank=True)
    looking_for = models.JSONField(default=list)
    max_distance_km = models.PositiveSmallIntegerField(
        default=15,
        validators=[MinValueValidator(1), MaxValueValidator(MAX_DISTANCE_KM)],
    )
    latitude = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    photo_url = models.URLField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def age(self):
        if not self.date_of_birth:
            return None
        today = timezone.localdate()
        return (
            today.year
            - self.date_of_birth.year
            - ((today.month, today.day) < (self.date_of_birth.month, self.date_of_birth.day))
        )

    @property
    def is_complete(self):
        age = self.age
        valid_intentions = {choice for choice, _ in self.LookingFor.choices}
        has_valid_intentions = (
            isinstance(self.looking_for, list)
            and bool(self.looking_for)
            and all(isinstance(intent, str) for intent in self.looking_for)
            and set(self.looking_for).issubset(valid_intentions)
        )
        return (
            all(
                (
                    self.display_name,
                    self.date_of_birth,
                    self.gender,
                    self.interested_in,
                    self.city,
                    self.bio,
                )
            )
            and age is not None
            and age >= 18
            and has_valid_intentions
            and self.photos.exists()
        )

    @property
    def primary_photo_url(self):
        photo = self.photos.first()
        if photo:
            return photo.image.url
        return self.photo_url

    def clean(self):
        super().clean()
        if (self.latitude is None) != (self.longitude is None):
            raise ValidationError("Latitude and longitude must be provided together.")
        if (
            not isinstance(self.looking_for, list)
            or not self.looking_for
            or not all(isinstance(intent, str) for intent in self.looking_for)
        ):
            raise ValidationError({"looking_for": "Choose at least one relationship intention."})
        valid_intentions = {choice for choice, _ in self.LookingFor.choices}
        if not set(self.looking_for).issubset(valid_intentions):
            raise ValidationError({"looking_for": "Choose valid relationship intentions."})
        if self.date_of_birth:
            today = timezone.localdate()
            age = today.year - self.date_of_birth.year - (
                (today.month, today.day)
                < (self.date_of_birth.month, self.date_of_birth.day)
            )
            if self.date_of_birth > today:
                raise ValidationError({"date_of_birth": "Date of birth cannot be in the future."})
            if age < 18:
                raise ValidationError({"date_of_birth": "You must be at least 18 to use Connect."})

    def __str__(self):
        return self.display_name or self.user.username


class ProfilePhoto(models.Model):
    profile = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to="profile_photos/%Y/%m/%d")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "pk")

    def clean(self):
        super().clean()
        if not self.image:
            return
        if self.image.size > MAX_PROFILE_PHOTO_SIZE:
            raise ValidationError({"image": "Each image must be 5 MB or smaller."})
        try:
            width, height = self.image.width, self.image.height
        except (AttributeError, OSError, ValueError) as error:
            raise ValidationError({"image": "Upload a valid image file."}) from error
        if width is None or height is None:
            raise ValidationError({"image": "Upload a valid image file."})
        if width * height > MAX_PROFILE_PHOTO_PIXELS:
            raise ValidationError(
                {"image": "Image dimensions must not exceed 40 megapixels."}
            )

    def __str__(self):
        return f"Photo for {self.profile}"


class Interaction(models.Model):
    class Kind(models.TextChoices):
        LIKE = "like", "Like"
        PASS = "pass", "Pass"

    from_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sent_interactions"
    )
    to_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="received_interactions"
    )
    kind = models.CharField(max_length=4, choices=Kind.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("from_user", "to_user"), name="unique_interaction_per_pair"
            ),
            models.CheckConstraint(
                condition=~Q(from_user=models.F("to_user")), name="interaction_not_self"
            ),
        ]

    def __str__(self):
        return f"{self.from_user} {self.kind} {self.to_user}"


class Match(models.Model):
    user1 = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="matches_as_user1"
    )
    user2 = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="matches_as_user2"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            models.UniqueConstraint(fields=("user1", "user2"), name="unique_match_pair"),
            models.CheckConstraint(condition=Q(user1__lt=models.F("user2")), name="match_users_ordered"),
        ]

    def other_user(self, user):
        if user.pk == self.user1_id:
            return self.user2
        if user.pk == self.user2_id:
            return self.user1
        raise ValueError("User is not part of this match.")

    def __str__(self):
        return f"{self.user1} + {self.user2}"


class Message(models.Model):
    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sent_messages"
    )
    body = models.CharField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at",)

    def __str__(self):
        return f"Message from {self.sender} in match {self.match_id}"
