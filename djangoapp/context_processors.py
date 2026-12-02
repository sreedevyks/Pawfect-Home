from .decorators import (
    ROLE_ADMIN,
    ROLE_PET_OWNER,
    get_user_role,
    is_admin_user,
    is_non_admin_user,
)
from .models import Notification


def notification_context(request):
    """
    Context processor to provide unread notification count and resolved RBAC flags
    consistently across all templates.
    """
    unread_count = 0
    if request.user.is_authenticated:
        unread_count = Notification.objects.filter(
            recipient=request.user, is_read=False
        ).count()

    role = get_user_role(request.user)
    admin_flag = is_admin_user(request.user)
    non_admin_flag = is_non_admin_user(request.user)

    return {
        'unread_notifications_count': unread_count,
        'user_role': role,
        'is_admin_user': admin_flag,
        'is_non_admin_user': non_admin_flag,
        'can_surrender': role == ROLE_PET_OWNER,
        'can_adopt': non_admin_flag,
        'can_sponsor': non_admin_flag,
        'can_donate': non_admin_flag,
    }
