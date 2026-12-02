# Connect

Connect is a small, server-rendered Django dating-app MVP. It focuses on intentional discovery and only opens messaging after both people have liked each other.

## Project structure

```text
config/                  Django project settings and root URLs
accounts/
  models.py              Profiles, photos, intentions, likes/passes, matches, messages
  forms.py               Sign-up, photo, profile, and message validation
  views.py               Discovery ranking and authenticated dating flows
  urls.py                App routes
  templates/accounts/    Server-rendered pages
  static/accounts/       Styles and opt-in browser location handling
  tests.py               Dating, upload, and matching tests
```

## Included in this MVP

- Account registration, login, and logout
- Profile setup with an 18+ date-of-birth check
- Required profile photo uploads, with up to four validated images (5 MB and 40 MP max each), and controls to delete individual photos
- Clickable discovery photos with a Bootstrap carousel gallery
- Gender, relationship-intention, and distance preferences for discovery
- Approximate browser location is opt-in and rounded to about 1 km before saving
- Distance suggestions use a 15 km default radius and require both users to be within each other's radius
- Same-city discovery is used when either user has not shared location
- Shared relationship intentions rank first; other preference-compatible profiles remain available as fallbacks
- Like/pass actions and mutual-like matching
- Private, text-only conversations for matched users
- Conversation and match timestamps display in East Africa Time (`Africa/Nairobi`, UTC+3); timestamps are stored in UTC
- Django admin screens for profiles, interactions, matches, and messages

## Render and Cloudinary

Use a Render PostgreSQL database for persistent production data. Set `DATABASE_URL` in the web service to the database's internal connection URL. When `DATABASE_URL` is unset, local development uses `db.sqlite3`. The Render build script runs Django migrations, but switching from SQLite to PostgreSQL does not copy existing accounts or profile data; export and migrate any data you need to keep before switching.

Profile photos use Cloudinary as Django's default file storage, and the templates render the URL returned by each image field. Set `CLOUD_NAME`, `API_KEY`, and `API_SECRET` in the Render service's environment; these names are read directly by `config/settings.py`. Also set `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=false`, and `DJANGO_ALLOWED_HOSTS`. Do not commit these values or the local `.env` file.

New uploads will be stored in Cloudinary and remain available across Render deploys. Files already stored in a local `media/` directory are not copied automatically; migrate them to Cloudinary or upload them again. Keep the production database persistent as well, since Cloudinary stores the image files while Django stores the profile and image records.

