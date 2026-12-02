from functools import wraps
from urllib.parse import urlencode

from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse

ROLE_ADMIN = 'Admin'
ROLE_ADOPTER = 'Adopter'
ROLE_PET_OWNER = 'Pet Owner'
ROLE_VOLUNTEER = 'Volunteer'
NON_ADMIN_USER_ROLES = (ROLE_ADOPTER, ROLE_PET_OWNER, ROLE_VOLUNTEER)


def get_user_role(user):
    """
    Resolve the effective application role for a user.
    Django superusers and users with UserProfile.role == 'Admin' are
    always treated as 'Admin', even if profile data is missing or inconsistent.
    Returns None for unauthenticated (Guest) visitors.
    """
    if not user or not user.is_authenticated:
        return None
    if user.is_superuser:
        return ROLE_ADMIN
    try:
        profile = user.profile
    except Exception:
        profile = None
    if profile and profile.role:
        return profile.role
    return None


def is_admin_user(user):
    """Return True if the user is an authenticated Admin or Django superuser."""
    return get_user_role(user) == ROLE_ADMIN


def is_non_admin_user(user):
    """Return True if the user is authenticated with a non-Admin role."""
    return get_user_role(user) in NON_ADMIN_USER_ROLES


def get_role_redirect_url(user):
    """
    Determine a safe fallback landing URL based on the authenticated user's role.
    """
    role = get_user_role(user)
    if role == ROLE_ADMIN:
        return reverse('admin_dashboard')
    if role == ROLE_VOLUNTEER:
        return reverse('volunteer_dashboard')
    return reverse('home')


def redirect_to_login_with_message(request, message="Please log in or create an account to continue."):
    """
    Redirect a Guest user to the Login page with a friendly message and a safe `next` URL.
    """
    if message:
        messages.info(request, message)
    login_url = reverse('login')
    next_path = request.get_full_path()
    if next_path:
        return redirect(f"{login_url}?{urlencode({'next': next_path})}")
    return redirect(login_url)


def login_required_friendly(message="Please log in or create an account to continue."):
    """
    Require authentication, redirecting Guests to Login with a friendly message and `next` parameter.
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login_with_message(request, message)
            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator


def role_required(*allowed_roles, login_message=None, denied_message=None):
    """
    Allow access only to authenticated users whose effective role matches `allowed_roles`.
    - Guests are redirected to the Login page with a friendly message and `next` parameter.
    - Authenticated users with an ineligible role are redirected to their role's dashboard
      or homepage with a friendly warning message (avoiding technical 403 pages while
      strictly blocking view execution and POST mutations in the backend).
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                msg = login_message or "Please log in or create an account to access this page."
                return redirect_to_login_with_message(request, msg)

            user_role = get_user_role(request.user)
            if user_role not in allowed_roles:
                msg = denied_message or (
                    "This action is not available for your current account role."
                )
                messages.warning(request, msg)
                return redirect(get_role_redirect_url(request.user))

            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator
