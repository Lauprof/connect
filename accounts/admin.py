from django.contrib import admin

from .models import (
    MAX_PROFILE_PHOTOS,
    Interaction,
    Match,
    Message,
    Profile,
    ProfilePhoto,
)


class ProfilePhotoInline(admin.TabularInline):
    model = ProfilePhoto
    extra = 0
    max_num = MAX_PROFILE_PHOTOS
    validate_max = True


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("display_name", "user", "city", "gender", "date_of_birth")
    search_fields = ("display_name", "user__username", "city")
    list_filter = ("gender", "interested_in")
    inlines = (ProfilePhotoInline,)


@admin.register(Interaction)
class InteractionAdmin(admin.ModelAdmin):
    list_display = ("from_user", "to_user", "kind", "created_at")
    list_filter = ("kind",)


@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    list_display = ("user1", "user2", "created_at")


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("sender", "match", "created_at")
    search_fields = ("body", "sender__username")
