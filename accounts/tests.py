from decimal import Decimal
from io import BytesIO
from pathlib import Path
import tempfile
from datetime import datetime, timedelta, timezone as datetime_timezone

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .forms import ProfileForm
from .models import Interaction, Match, Message, Profile, ProfilePhoto

User = get_user_model()


def make_test_image(name="profile.png"):
    image_data = BytesIO()
    Image.new("RGB", (4, 4), color="purple").save(image_data, format="PNG")
    return SimpleUploadedFile(name, image_data.getvalue(), content_type="image/png")


def create_profile(username, **profile_fields):
    user = User.objects.create_user(username=username, password="A-secure-test-password-123")
    defaults = {
        "display_name": username.title(),
        "date_of_birth": timezone.localdate() - timedelta(days=365 * 25),
        "gender": Profile.Gender.WOMAN,
        "interested_in": Profile.Interest.ANY,
        "city": "Portland",
        "bio": "I like good coffee and long walks.",
        "looking_for": [Profile.LookingFor.FRIENDSHIP],
    }
    defaults.update(profile_fields)
    profile = Profile.objects.create(user=user, **defaults)
    ProfilePhoto.objects.create(profile=profile, image=make_test_image(f"{username}.png"))
    return profile


class DatingFlowTests(TestCase):
    def setUp(self):
        self.media_directory = tempfile.TemporaryDirectory()
        self.media_settings = override_settings(
            MEDIA_ROOT=self.media_directory.name,
            STORAGES={
                "default": {
                    "BACKEND": "django.core.files.storage.FileSystemStorage"
                },
                "staticfiles": {
                    "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
                },
            },
        )
        self.media_settings.enable()
        self.alex = create_profile("alex")
        self.jamie = create_profile("jamie", gender=Profile.Gender.MAN)
        self.client.force_login(self.alex.user)

    def tearDown(self):
        self.media_settings.disable()
        self.media_directory.cleanup()
        super().tearDown()

    def test_auth_pages_render_and_signup_creates_a_profile(self):
        self.client.logout()
        signup_page = self.client.get(reverse("signup"))
        login_page = self.client.get(reverse("login"))
        self.assertEqual(signup_page.status_code, 200)
        self.assertEqual(login_page.status_code, 200)
        self.assertContains(login_page, 'class="form-control"')
        self.assertContains(login_page, "data-page-loading-form")
        self.assertContains(signup_page, "data-page-loading-form")
        self.assertContains(login_page, "data-page-loading")
        self.assertContains(login_page, "accounts/form-loading.js")
        self.assertContains(login_page, "Signing you in...")
        self.assertContains(signup_page, "Creating your account...")
        self.assertContains(signup_page, "bootstrap@5.3.3")
        self.assertContains(login_page, "data-password-toggle", count=1)
        self.assertContains(signup_page, "data-password-toggle", count=2)
        self.assertContains(login_page, "data-eye-open", count=1)
        self.assertContains(signup_page, "data-eye-open", count=2)
        self.assertContains(login_page, 'class="bi bi-eye"')
        self.assertContains(login_page, "bootstrap-icons@1.11.3")
        self.assertContains(signup_page, "accounts/password-toggle.js")

        response = self.client.post(
            reverse("signup"),
            {
                "username": "newmember",
                "email": "newmember@example.com",
                "password1": "Strong-Connect-Password-794!",
                "password2": "Strong-Connect-Password-794!",
            },
        )

        self.assertRedirects(response, reverse("profile"))
        member = User.objects.get(username="newmember")
        self.assertTrue(Profile.objects.filter(user=member).exists())
        self.assertIn("_auth_user_id", self.client.session)

    def test_mutual_likes_create_one_match_and_allow_chat(self):
        self.client.post(
            reverse("interact", args=(self.jamie.user_id, Interaction.Kind.LIKE))
        )
        self.assertFalse(Match.objects.exists())

        Interaction.objects.create(
            from_user=self.jamie.user,
            to_user=self.alex.user,
            kind=Interaction.Kind.LIKE,
        )
        response = self.client.post(
            reverse("interact", args=(self.jamie.user_id, Interaction.Kind.LIKE))
        )

        match = Match.objects.get()
        self.assertRedirects(response, reverse("discover"))
        self.assertEqual(match.other_user(self.alex.user), self.jamie.user)

        self.assertEqual(self.client.get(reverse("matches")).status_code, 200)
        self.assertContains(
            self.client.get(reverse("conversation", args=(match.pk,))),
            'class="form-control"',
        )
        response = self.client.post(
            reverse("conversation", args=(match.pk,)), {"body": "Hello there"}
        )
        self.assertRedirects(response, reverse("conversation", args=(match.pk,)))
        self.assertEqual(Message.objects.get().body, "Hello there")

    def test_discovery_applies_preferences_and_hides_seen_profiles(self):
        taylor = create_profile(
            "taylor",
            gender=Profile.Gender.MAN,
            interested_in=Profile.Interest.WOMEN,
        )
        ProfilePhoto.objects.create(
            profile=taylor,
            image=make_test_image("taylor-second.png"),
        )
        create_profile(
            "casey",
            gender=Profile.Gender.MAN,
            interested_in=Profile.Interest.MEN,
        )
        response = self.client.get(reverse("discover"))

        self.assertContains(response, "Taylor")
        self.assertContains(response, "Update preferences")
        self.assertContains(response, 'class="row g-4 justify-content-center"')
        self.assertContains(response, 'data-bs-toggle="modal"')
        self.assertContains(response, 'data-gallery-index="1"')
        self.assertContains(response, "carousel-control-next")
        self.assertContains(response, 'alt="Photo 2 of Taylor"')
        self.assertContains(response, "bootstrap.bundle.min.js")
        self.assertContains(response, "accounts/photo-gallery.js")
        self.assertNotContains(response, "Casey")
        self.client.post(
            reverse("interact", args=(self.jamie.user_id, Interaction.Kind.PASS))
        )
        response = self.client.get(reverse("discover"))
        self.assertNotContains(response, "Jamie")

    def test_discovery_ranks_shared_intentions_and_applies_mutual_distance(self):
        self.alex.latitude = Decimal("45.52")
        self.alex.longitude = Decimal("-122.68")
        self.alex.looking_for = [Profile.LookingFor.FRIENDSHIP]
        self.alex.save(update_fields=("latitude", "longitude", "looking_for"))

        create_profile(
            "nearbyfriend",
            gender=Profile.Gender.MAN,
            latitude=Decimal("45.60"),
            longitude=Decimal("-122.68"),
        )
        create_profile(
            "samecityfriend",
            gender=Profile.Gender.MAN,
            city="portland",
        )
        create_profile(
            "nearbycasual",
            gender=Profile.Gender.MAN,
            looking_for=[Profile.LookingFor.SHORT_TERM],
            latitude=Decimal("45.53"),
            longitude=Decimal("-122.68"),
        )
        create_profile(
            "outside",
            gender=Profile.Gender.MAN,
            latitude=Decimal("46.00"),
            longitude=Decimal("-122.68"),
        )
        create_profile(
            "short_radius",
            gender=Profile.Gender.MAN,
            latitude=Decimal("45.53"),
            longitude=Decimal("-122.68"),
            max_distance_km=1,
        )
        create_profile("othercity", gender=Profile.Gender.MAN, city="Seattle")

        response = self.client.get(reverse("discover"))
        rendered = response.content.decode()

        self.assertLess(rendered.index("Nearbyfriend"), rendered.index("Nearbycasual"))
        self.assertContains(response, "Samecityfriend")
        self.assertContains(response, "Distance unavailable · Same city")
        self.assertNotContains(response, "Outside")
        self.assertNotContains(response, "Short_radius")
        self.assertNotContains(response, "Othercity")
        self.assertNotContains(response, "45.52")
        self.assertContains(response, "About 9 km away")

    def test_profile_form_rejects_underage_users(self):
        form = ProfileForm(
            data={
                "display_name": "Young person",
                "date_of_birth": (timezone.localdate() - timedelta(days=365 * 17)).isoformat(),
                "gender": Profile.Gender.WOMAN,
                "interested_in": Profile.Interest.ANY,
                "city": "Portland",
                "bio": "Hello!",
                "looking_for": [Profile.LookingFor.LONG_TERM],
                "max_distance_km": 15,
            },
            instance=self.alex,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("date_of_birth", form.errors)

    def test_profile_requires_a_photo_and_accepts_multiple_uploads(self):
        user = User.objects.create_user(
            username="newprofile", password="A-secure-test-password-123"
        )
        profile = Profile.objects.create(user=user)
        self.client.force_login(user)

        profile_page = self.client.get(reverse("profile"))
        self.assertContains(profile_page, 'name="photos"')
        self.assertContains(profile_page, "multiple")
        self.assertContains(profile_page, "required")
        self.assertContains(profile_page, 'enctype="multipart/form-data"')
        self.assertContains(profile_page, "Use my approximate location")
        self.assertContains(profile_page, "accounts/location.js")

        profile_data = {
            "display_name": "New Profile",
            "date_of_birth": (timezone.localdate() - timedelta(days=365 * 25)).isoformat(),
            "gender": Profile.Gender.WOMAN,
            "interested_in": Profile.Interest.ANY,
            "city": "Portland",
            "bio": "Hello there.",
            "looking_for": [Profile.LookingFor.FRIENDSHIP],
            "max_distance_km": 15,
        }
        response = self.client.post(reverse("profile"), data=profile_data)
        self.assertContains(response, "Upload at least one profile photo.")

        profile_data["photos"] = [
            make_test_image("first.png"),
            make_test_image("second.png"),
        ]
        response = self.client.post(reverse("profile"), data=profile_data)

        self.assertRedirects(response, reverse("discover"))
        profile.refresh_from_db()
        self.assertEqual(profile.photos.count(), 2)
        self.assertTrue(profile.is_complete)

    def test_owner_can_delete_photos_and_last_photo_requires_reupload(self):
        extra_photo = ProfilePhoto.objects.create(
            profile=self.alex,
            image=make_test_image("alex-second.png"),
        )
        first_photo = self.alex.photos.first()
        first_photo_path = Path(first_photo.image.path)
        extra_photo_path = Path(extra_photo.image.path)

        profile_page = self.client.get(reverse("profile"))
        self.assertContains(
            profile_page,
            f'form="delete-profile-photo-{first_photo.pk}"',
        )
        self.assertTrue(first_photo_path.exists())
        self.assertEqual(
            self.client.get(
                reverse("delete_profile_photo", args=(first_photo.pk,))
            ).status_code,
            405,
        )

        response = self.client.post(
            reverse("delete_profile_photo", args=(first_photo.pk,))
        )

        self.assertRedirects(response, reverse("profile"))
        self.assertFalse(first_photo_path.exists())
        self.assertFalse(ProfilePhoto.objects.filter(pk=first_photo.pk).exists())
        self.alex.refresh_from_db()
        self.assertTrue(self.alex.is_complete)

        response = self.client.post(
            reverse("delete_profile_photo", args=(extra_photo.pk,))
        )

        self.assertRedirects(response, reverse("profile"))
        self.assertFalse(extra_photo_path.exists())
        self.alex.refresh_from_db()
        self.assertFalse(self.alex.is_complete)
        profile_page = self.client.get(reverse("profile"))
        self.assertContains(profile_page, 'name="photos"')
        self.assertContains(profile_page, "required")
        response = self.client.post(
            reverse("profile"),
            {
                "display_name": self.alex.display_name,
                "date_of_birth": self.alex.date_of_birth.isoformat(),
                "gender": self.alex.gender,
                "interested_in": self.alex.interested_in,
                "city": self.alex.city,
                "bio": self.alex.bio,
                "looking_for": self.alex.looking_for,
                "max_distance_km": self.alex.max_distance_km,
            },
        )
        self.assertContains(response, "Upload at least one profile photo.")

    def test_user_cannot_delete_another_profiles_photo(self):
        photo = self.jamie.photos.first()
        photo_path = Path(photo.image.path)

        response = self.client.post(
            reverse("delete_profile_photo", args=(photo.pk,))
        )

        self.assertEqual(response.status_code, 404)
        self.assertTrue(ProfilePhoto.objects.filter(pk=photo.pk).exists())
        self.assertTrue(photo_path.exists())

    def test_profile_photo_upload_limit_is_four(self):
        user = User.objects.create_user(
            username="manyphotos", password="A-secure-test-password-123"
        )
        profile = Profile.objects.create(user=user)
        form = ProfileForm(
            data={
                "display_name": "Photo Collector",
                "date_of_birth": (timezone.localdate() - timedelta(days=365 * 25)).isoformat(),
                "gender": Profile.Gender.WOMAN,
                "interested_in": Profile.Interest.ANY,
                "city": "Portland",
                "bio": "Hello there.",
                "looking_for": [Profile.LookingFor.FRIENDSHIP],
                "max_distance_km": 15,
            },
            files={"photos": [make_test_image(f"photo-{index}.png") for index in range(5)]},
            instance=profile,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("up to 4 photos", form.errors["photos"][0])

    def test_profile_photo_upload_rejects_non_image_content(self):
        user = User.objects.create_user(
            username="notanimage", password="A-secure-test-password-123"
        )
        profile = Profile.objects.create(user=user)
        form = ProfileForm(
            data={
                "display_name": "Not An Image",
                "date_of_birth": (timezone.localdate() - timedelta(days=365 * 25)).isoformat(),
                "gender": Profile.Gender.WOMAN,
                "interested_in": Profile.Interest.ANY,
                "city": "Portland",
                "bio": "Hello there.",
                "looking_for": [Profile.LookingFor.FRIENDSHIP],
                "max_distance_km": 15,
            },
            files={
                "photos": [
                    SimpleUploadedFile(
                        "payload.png",
                        b"<script>alert('not an image')</script>",
                        content_type="image/png",
                    )
                ]
            },
            instance=profile,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("photos", form.errors)

    def test_interaction_rejects_a_profile_outside_mutual_preferences(self):
        self.jamie.interested_in = Profile.Interest.MEN
        self.jamie.save(update_fields=("interested_in",))

        response = self.client.post(
            reverse("interact", args=(self.jamie.user_id, Interaction.Kind.LIKE))
        )

        self.assertRedirects(response, reverse("discover"))
        self.assertFalse(Interaction.objects.filter(from_user=self.alex.user).exists())
        self.assertFalse(Match.objects.exists())

    def test_profile_form_requires_discovery_fields(self):
        self.assertEqual(self.client.get(reverse("profile")).status_code, 200)
        form = ProfileForm(
            data={
                "display_name": " ",
                "date_of_birth": "",
                "gender": "",
                "interested_in": "",
                "city": " ",
                "bio": " ",
            },
            instance=self.alex,
        )

        self.assertFalse(form.is_valid())
        for field in (
            "display_name",
            "date_of_birth",
            "gender",
            "interested_in",
            "city",
            "bio",
            "looking_for",
            "max_distance_km",
        ):
            self.assertIn(field, form.errors)

    def test_conversation_is_private_to_matched_users(self):
        outsider = create_profile("outsider")
        match = Match.objects.create(
            user1=min(self.alex.user, self.jamie.user, key=lambda user: user.pk),
            user2=max(self.alex.user, self.jamie.user, key=lambda user: user.pk),
        )
        self.client.force_login(outsider.user)

        response = self.client.get(reverse("conversation", args=(match.pk,)))

        self.assertRedirects(response, reverse("matches"))

    def test_conversation_timestamps_use_east_africa_time(self):
        match = Match.objects.create(
            user1=min(self.alex.user, self.jamie.user, key=lambda user: user.pk),
            user2=max(self.alex.user, self.jamie.user, key=lambda user: user.pk),
        )
        message = Message.objects.create(
            match=match,
            sender=self.alex.user,
            body="Timezone test",
        )
        Message.objects.filter(pk=message.pk).update(
            created_at=datetime(
                2025, 1, 15, 18, 30, tzinfo=datetime_timezone.utc
            )
        )

        response = self.client.get(reverse("conversation", args=(match.pk,)))

        self.assertContains(response, "Jan 15, 9:30 p.m.")
