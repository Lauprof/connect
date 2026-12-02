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
- Required profile photo uploads, with up to four validated images (5 MB and 40 MP max each)
- Clickable discovery photos with a Bootstrap carousel gallery
- Gender, relationship-intention, and distance preferences for discovery
- Approximate browser location is opt-in and rounded to about 1 km before saving
- Distance suggestions use a 15 km default radius and require both users to be within each other's radius
- Same-city discovery is used when either user has not shared location
- Shared relationship intentions rank first; other preference-compatible profiles remain available as fallbacks
- Like/pass actions and mutual-like matching
- Private, text-only conversations for matched users
- Django admin screens for profiles, interactions, matches, and messages

