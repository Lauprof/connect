from math import atan2, cos, radians, sin, sqrt

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import ConnectAuthenticationForm, MessageForm, ProfileForm, SignUpForm
from .models import Interaction, Match, Profile, ProfilePhoto


def distance_in_km(first_profile, second_profile):
    latitude_one = radians(float(first_profile.latitude))
    latitude_two = radians(float(second_profile.latitude))
    latitude_delta = latitude_two - latitude_one
    longitude_delta = radians(float(second_profile.longitude) - float(first_profile.longitude))
    haversine = (
        sin(latitude_delta / 2) ** 2
        + cos(latitude_one)
        * cos(latitude_two)
        * sin(longitude_delta / 2) ** 2
    )
    haversine = min(1, max(0, haversine))
    return 6371 * 2 * atan2(sqrt(haversine), sqrt(1 - haversine))


def home(request):
    if not request.user.is_authenticated:
        return redirect("login")
    profile, _ = Profile.objects.get_or_create(user=request.user)
    if not profile.is_complete:
        return redirect("profile")
    return redirect("discover")


class ConnectLoginView(LoginView):
    template_name = "accounts/login.html"
    form_class = ConnectAuthenticationForm
    redirect_authenticated_user = True


def signup(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = SignUpForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            user = form.save()
            Profile.objects.create(user=user)
        login(request, user)
        return redirect("profile")
    return render(request, "accounts/signup.html", {"form": form})


@login_required
def profile_edit(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    form = ProfileForm(request.POST or None, request.FILES or None, instance=profile)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            profile = form.save()
            for image in form.cleaned_data["photos"]:
                ProfilePhoto.objects.create(profile=profile, image=image)
        messages.success(request, "Your profile is ready.")
        return redirect("discover")
    return render(request, "accounts/profile_form.html", {"form": form, "profile": profile})


@login_required
@require_POST
def delete_profile_photo(request, photo_id):
    photo = get_object_or_404(
        ProfilePhoto, pk=photo_id, profile__user=request.user
    )
    is_last_photo = photo.profile.photos.count() == 1
    photo.image.delete(save=False)
    photo.delete()

    if is_last_photo:
        messages.success(
            request,
            "Photo deleted. Upload at least one photo to complete your profile.",
        )
    else:
        messages.success(request, "Profile photo deleted.")
    return redirect("profile")


@login_required
def discover(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    if not profile.is_complete:
        return redirect("profile")

    candidates = Profile.objects.filter(
        user__is_active=True,
        date_of_birth__isnull=False,
        photos__isnull=False,
    ).exclude(user=request.user)
    candidates = candidates.exclude(
        display_name=""
    ).exclude(gender="").exclude(interested_in="").exclude(city="").exclude(bio="")
    candidates = candidates.filter(
        Q(interested_in=Profile.Interest.ANY) | Q(interested_in=profile.gender)
    )
    if profile.interested_in != Profile.Interest.ANY:
        candidates = candidates.filter(gender=profile.interested_in)

    already_seen = Interaction.objects.filter(from_user=request.user).values("to_user_id")
    candidates = (
        candidates.exclude(user_id__in=already_seen)
        .select_related("user")
        .prefetch_related("photos")
        .distinct()
    )
    suggestions = []
    for candidate in candidates:
        if not candidate.is_complete:
            continue
        if profile.latitude is not None and candidate.latitude is not None:
            distance = distance_in_km(profile, candidate)
            if distance > profile.max_distance_km or distance > candidate.max_distance_km:
                continue
        else:
            same_city = candidate.city.strip().casefold() == profile.city.strip().casefold()
            if not same_city:
                continue
            distance = None

        candidate.distance_km = round(distance) if distance is not None else None
        candidate.shares_intentions = bool(
            set(profile.looking_for).intersection(candidate.looking_for)
        )
        candidate.intent_labels = [
            dict(Profile.LookingFor.choices)[intent]
            for intent in candidate.looking_for
        ]
        suggestions.append(candidate)

    suggestions.sort(
        key=lambda candidate: (
            not candidate.shares_intentions,
            candidate.distance_km is None,
            candidate.distance_km
            if candidate.distance_km is not None
            else float("inf"),
        )
    )
    return render(request, "accounts/discover.html", {"profiles": suggestions})


@login_required
@require_POST
def interact(request, user_id, kind):
    if kind not in (Interaction.Kind.LIKE, Interaction.Kind.PASS):
        messages.error(request, "That action is not available.")
        return redirect("discover")
    profile, _ = Profile.objects.get_or_create(user=request.user)
    if not profile.is_complete:
        return redirect("profile")

    target = get_object_or_404(Profile, user_id=user_id, user__is_active=True)
    if target.user_id == request.user.pk or not target.is_complete:
        messages.error(request, "That profile is not available.")
        return redirect("discover")
    if (
        profile.interested_in != Profile.Interest.ANY
        and target.gender != profile.interested_in
    ) or (
        target.interested_in != Profile.Interest.ANY
        and target.interested_in != profile.gender
    ):
        messages.error(request, "That profile does not match your preferences.")
        return redirect("discover")

    if kind == Interaction.Kind.LIKE:
        with transaction.atomic():
            Interaction.objects.update_or_create(
                from_user=request.user, to_user=target.user, defaults={"kind": kind}
            )
            reciprocal = Interaction.objects.filter(
                from_user=target.user,
                to_user=request.user,
                kind=Interaction.Kind.LIKE,
            ).exists()
            if reciprocal:
                first, second = sorted((request.user, target.user), key=lambda user: user.pk)
                Match.objects.get_or_create(user1=first, user2=second)
                messages.success(request, f"It's a match with {target.display_name}!")
            else:
                messages.success(request, f"You liked {target.display_name}.")
    else:
        Interaction.objects.update_or_create(
            from_user=request.user, to_user=target.user, defaults={"kind": kind}
        )
        messages.info(request, "Profile passed.")
    return redirect("discover")


@login_required
def matches(request):
    records = (
        Match.objects.filter(Q(user1=request.user) | Q(user2=request.user))
        .select_related("user1__profile", "user2__profile")
        .prefetch_related("user1__profile__photos", "user2__profile__photos")
    )
    match_cards = [
        {"match": match, "profile": match.other_user(request.user).profile}
        for match in records
    ]
    return render(request, "accounts/matches.html", {"match_cards": match_cards})


@login_required
def conversation(request, match_id):
    match = get_object_or_404(
        Match.objects.select_related("user1__profile", "user2__profile").prefetch_related(
            "user1__profile__photos", "user2__profile__photos"
        ),
        pk=match_id,
    )
    if request.user.pk not in (match.user1_id, match.user2_id):
        messages.error(request, "You do not have access to that conversation.")
        return redirect("matches")

    form = MessageForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        message = form.save(commit=False)
        message.match = match
        message.sender = request.user
        message.save()
        return redirect("conversation", match_id=match.pk)

    return render(
        request,
        "accounts/conversation.html",
        {
            "match": match,
            "partner": match.other_user(request.user).profile,
            "conversation_messages": match.messages.select_related("sender"),
            "form": form,
        },
    )
