
import os
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, FileResponse, Http404
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.text import Truncator
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.contrib import messages
from django.db.models import Q

from .forms import (
    SignUpForm, PetForm, PetPhotoForm, PetHealthForm,
    AdoptionApplicationForm, AdminApplicationReviewForm, AdoptionPaymentRecordForm,
    SurrenderRequestForm, RescueReportForm, AdminSurrenderReviewForm, AdminRescueReviewForm,
    VolunteerRegistrationForm, VolunteerStatusUpdateForm, VolunteerActivityForm,
    VolunteerJoinRequestForm, AdminRequestReviewForm,
    DonationForm, SponsorshipForm, AdminDonationUpdateForm, AdminSponsorshipUpdateForm,
    ShelterExpenseForm, PURPOSE_CHOICES, FollowUpScheduleForm, FollowUpUpdateForm,
    UserProfileUpdateForm, validate_health_document_file
)
from .decorators import (
    ROLE_ADMIN,
    ROLE_ADOPTER,
    ROLE_PET_OWNER,
    ROLE_VOLUNTEER,
    NON_ADMIN_USER_ROLES,
    get_role_redirect_url,
    get_user_role,
    is_admin_user,
    login_required_friendly,
    redirect_to_login_with_message,
    role_required,
)
from .models import (
    UserProfile, Pet, PetPhoto, PetHealth, PetHealthDocument, Shelter, AdoptionApplication, AdoptionPayment,
    SurrenderRequest, SurrenderHealthDocument, RescueReport, Volunteer, VolunteerActivity, VolunteerAssignment,
    Donation, Sponsorship, FundraisingCampaign, ShelterExpense, FollowUp, Notification
)
from django.db.models import Sum, Count
from django.contrib.auth.decorators import login_required
import datetime
from django.contrib.auth.models import User


def notify_user(recipient, title, message, notification_type='System', related_ref=None, target_url=None):
    """
    Creates an in-app notification for a given user, preventing immediate duplicates.
    """
    if not recipient or not recipient.is_authenticated:
        return None
    # Deduplication check within the last 5 minutes
    five_min_ago = timezone.now() - datetime.timedelta(minutes=5)
    existing = Notification.objects.filter(
        recipient=recipient,
        title=title,
        message=message,
        created_at__gte=five_min_ago
    ).first()
    if existing:
        return existing

    return Notification.objects.create(
        recipient=recipient,
        title=title,
        message=message,
        notification_type=notification_type,
        related_reference=related_ref,
        target_url=target_url
    )


def notify_admins(title, message, notification_type='Admin', related_ref=None, target_url=None):
    """
    Broadcasts an in-app notification to all users with Admin role or superuser status.
    """
    admin_users = User.objects.filter(Q(profile__role='Admin') | Q(is_superuser=True)).distinct()
    for admin_u in admin_users:
        notify_user(admin_u, title, message, notification_type=notification_type, related_ref=related_ref, target_url=target_url)







def home(request):
    """Display the Pawfect Home homepage."""
    return render(request, 'home.html')


def about_view(request):
    """Display the Pawfect Home About Us page."""
    return render(request, 'about.html')


def contact_view(request):
    """
    Public view: Dedicated Contact Us page.
    Displays verified shelter contact details: phone number, physical address, and email.
    """
    shelter = Shelter.objects.first()
    shelter_info = {
        'name': shelter.name if shelter else "Pawfect Home Animal Shelter",
        'address': shelter.address if shelter else "No. 24, 3rd Cross, Kengeri Satellite Town, Bengaluru, Karnataka – 560060, India",
        'phone': "+91 97782 89714" if (shelter and shelter.contact in ['9778289714', '+91 97782 89714']) else (shelter.contact if shelter else "+91 97782 89714"),
        'phone_raw': "9778289714" if (shelter and shelter.contact in ['9778289714', '+91 97782 89714']) else (shelter.contact if shelter else "9778289714"),
        'email': "contact@pawfecthome.org",
    }

    return render(request, 'contact.html', {
        'shelter_info': shelter_info,
    })


@login_required_friendly("Please log in or create an account to view and manage your profile.")
def user_profile_view(request):
    """
    Common My Profile page accessible to all authenticated users (Admin, Adopter, Pet Owner, Volunteer).
    Allows users to update their personal details and manage their profile photograph.
    Security: Strictly scoped to request.user. Role and username are read-only.
    """
    profile, _ = UserProfile.objects.get_or_create(
        user=request.user,
        defaults={'role': 'Admin' if request.user.is_superuser else 'Adopter'}
    )

    if request.method == 'POST':
        form = UserProfileUpdateForm(request.POST, request.FILES)
        if form.is_valid():
            # Update User fields
            request.user.first_name = form.cleaned_data['first_name']
            request.user.last_name = form.cleaned_data['last_name']
            request.user.email = form.cleaned_data['email']
            request.user.save()

            # Update UserProfile fields
            profile.phone = form.cleaned_data['phone']
            profile.address = form.cleaned_data['address']

            remove_photo = form.cleaned_data.get('remove_photo')
            new_photo = form.cleaned_data.get('profile_photo')

            if remove_photo:
                # Safely delete stored file using Django storage API
                if profile.profile_photo:
                    profile.profile_photo.delete(save=False)
                    profile.profile_photo = None
            elif new_photo:
                # If replacing existing photograph, delete old stored file first
                if profile.profile_photo:
                    profile.profile_photo.delete(save=False)
                profile.profile_photo = new_photo

            profile.save()
            messages.success(request, "Your profile has been updated successfully!")
            return redirect('user_profile')
        else:
            messages.error(request, "Please correct the errors in the profile form below.")
    else:
        initial_data = {
            'first_name': request.user.first_name,
            'last_name': request.user.last_name,
            'email': request.user.email,
            'phone': profile.phone or '',
            'address': profile.address or '',
        }
        form = UserProfileUpdateForm(initial=initial_data)

    return render(request, 'users/profile.html', {
        'profile': profile,
        'form': form,
    })



def coming_soon(request, feature_name="Feature"):
    """Display placeholder pages for features in development."""
    return render(request, 'coming_soon.html', {
        'feature_name': feature_name
    })


def _get_safe_next_url(request):
    """Return a validated same-host `next` URL from POST/GET, or None."""
    next_url = request.POST.get('next') or request.GET.get('next')
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return next_url
    return None


def signup_view(request):
    """Register a new user."""
    next_url = _get_safe_next_url(request)

    if request.method == 'POST':
        form = SignUpForm(request.POST)

        if form.is_valid():
            user = form.save()
            auth_login(request, user)
            messages.success(request, 'Your account has been created successfully!')
            return redirect(next_url or 'home')

    else:
        form = SignUpForm()

    return render(request, 'signup.html', {
        'form': form,
        'next': next_url or '',
    })


def login_view(request):
    """Log in an existing user and honor a safe `next` redirect parameter."""
    next_url = _get_safe_next_url(request)

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None:
            auth_login(request, user)
            messages.success(request, 'Welcome back!')
            return redirect(next_url or 'home')

        messages.error(request, 'Invalid username or password.')

    return render(request, 'login.html', {'next': next_url or ''})


def logout_view(request):
    """Log out the current user."""

    if request.method == 'POST':
        auth_logout(request)
        messages.success(request, 'You have logged out successfully.')

    return redirect('home')


@role_required('Adopter')
def adopter_dashboard(request):
    """
    Dedicated dashboard for logged-in Adopters.
    Displays their own adoption applications, donations, sponsorships, and quick actions.
    """
    applications = AdoptionApplication.objects.filter(
        adopter=request.user
    ).select_related('pet', 'pet__shelter').prefetch_related('pet__photos').order_by('-application_date', '-application_id')

    donations = Donation.objects.filter(
        donor=request.user
    ).order_by('-donation_date', '-donation_id')

    sponsorships = Sponsorship.objects.filter(
        sponsor=request.user
    ).select_related('pet').prefetch_related('pet__photos').order_by('-sponsorship_date', '-sponsorship_id')

    return render(request, 'dashboard/adopter_dashboard.html', {
        'applications': applications,
        'donations': donations,
        'sponsorships': sponsorships,
        'apps_count': applications.count(),
        'apps_active_count': applications.filter(status__in=['Submitted', 'Under review', 'Approved']).count(),
        'donations_count': donations.count(),
        'sponsorships_count': sponsorships.count(),
    })


@role_required('Pet Owner')
def pet_owner_dashboard(request):
    """
    Dedicated dashboard for logged-in Pet Owners.
    Displays their own surrender requests, adoption applications, donations, sponsorships, and quick actions.
    """
    surrenders = SurrenderRequest.objects.filter(
        owner=request.user
    ).order_by('-request_date', '-request_id')

    applications = AdoptionApplication.objects.filter(
        adopter=request.user
    ).select_related('pet', 'pet__shelter').prefetch_related('pet__photos').order_by('-application_date', '-application_id')

    donations = Donation.objects.filter(
        donor=request.user
    ).order_by('-donation_date', '-donation_id')

    sponsorships = Sponsorship.objects.filter(
        sponsor=request.user
    ).select_related('pet').prefetch_related('pet__photos').order_by('-sponsorship_date', '-sponsorship_id')

    return render(request, 'dashboard/pet_owner_dashboard.html', {
        'surrenders': surrenders,
        'applications': applications,
        'donations': donations,
        'sponsorships': sponsorships,
        'surrenders_count': surrenders.count(),
        'apps_count': applications.count(),
        'donations_count': donations.count(),
        'sponsorships_count': sponsorships.count(),
    })


@role_required('Volunteer')
def volunteer_dashboard(request):
    """
    Dedicated dashboard for logged-in Volunteers.
    Workflow & Display Requirements:
    - Displays volunteer profile and preference.
    - Only approved and active volunteers can view opportunities and request to join.
    - Displays matching Available Regular Duties & Available Special Activities based on volunteer's preference.
    - Displays My Participation Requests (Pending).
    - Displays My Confirmed Duties and Activities (Approved / Confirmed).
    - Displays Completed Participation history.
    """
    volunteer_profile = Volunteer.objects.filter(user=request.user).first()

    # Default containers
    available_regular_duties = []
    available_special_activities = []
    pending_requests = []
    confirmed_participations = []
    completed_participations = []

    if volunteer_profile:
        all_my_assignments = volunteer_profile.assignments.select_related('activity').order_by('-assignment_id')

        # Partition volunteer's requests / assignments
        for assign in all_my_assignments:
            if assign.completion_status == 'Pending':
                pending_requests.append(assign)
            elif assign.completion_status in ['Approved', 'Confirmed', 'Assigned']:
                confirmed_participations.append(assign)
            elif assign.completion_status in ['Completed', 'Absent']:
                completed_participations.append(assign)

        # Opportunities can only be requested if volunteer is approved & active
        if volunteer_profile.status == 'Active':
            # Find IDs of activities where user already has an active assignment/request
            excluded_activity_ids = volunteer_profile.assignments.exclude(
                completion_status__in=['Withdrawn', 'Rejected']
            ).values_list('activity_id', flat=True)

            pref = volunteer_profile.preference

            # Query available activities: status Upcoming or In Progress, not full
            opportunities = VolunteerActivity.objects.exclude(
                status__in=['Completed', 'Cancelled']
            ).exclude(
                activity_id__in=excluded_activity_ids
            ).prefetch_related('assignments').order_by('-activity_id')

            for opp in opportunities:
                if not opp.is_full():
                    if opp.category == 'Regular Duty' and pref in ['Regular Duties', 'Both']:
                        available_regular_duties.append(opp)
                    elif opp.category == 'Special Activity' and pref in ['Special Activities', 'Both']:
                        available_special_activities.append(opp)

    return render(request, 'volunteers/volunteer_dashboard.html', {
        'volunteer_profile': volunteer_profile,
        'available_regular_duties': available_regular_duties,
        'available_special_activities': available_special_activities,
        'pending_requests': pending_requests,
        'confirmed_participations': confirmed_participations,
        'completed_participations': completed_participations,
    })


# ==============================================================================
# STAGE 5 - PET MANAGEMENT VIEWS
# ==============================================================================

def get_visible_pets_queryset(user):
    """
    Returns the queryset of pets visible to the specified user.
    Adopted pets (status='Adopted') are strictly restricted:
    - Admin users (and Django superusers) can view all pets (including adopted pets).
    - The specific adopter who completed the adoption for a pet
      (AdoptionApplication status='Completed') can view that adopted pet.
    - All other users (other adopters, volunteers, pet owners, and logged-out visitors)
      CANNOT view adopted pets anywhere across the website (Browse Pets, live search,
      pet detail, recently viewed).
    """
    base_qs = Pet.objects.all()
    if user and user.is_authenticated:
        if is_admin_user(user):
            return base_qs
        # Get pet IDs where this user is the completed adopter
        completed_adopted_pet_ids = list(
            AdoptionApplication.objects.filter(
                adopter=user,
                status='Completed'
            ).values_list('pet_id', flat=True)
        )
        if completed_adopted_pet_ids:
            return base_qs.filter(
                ~Q(status='Adopted') | Q(status='Adopted', pet_id__in=completed_adopted_pet_ids)
            )
    # Logged-out or user without completed adoptions for that pet
    return base_qs.exclude(status='Adopted')


def pet_list_view(request):
    """
    Displays pets currently registered in the shelter.
    - Authenticated users: full browse experience with species/status filters,
      cookie preferences, live search (name, species, breed), and recently viewed pets.
    - Guests (unauthenticated): minimal listing exposing ONLY pet name and thumbnail/photo
      from the backend. No breed, age, description, medical, or adoption status details.
    """
    search_query = request.GET.get('q', '').strip()

    if not request.user.is_authenticated:
        pets_qs = get_visible_pets_queryset(request.user).prefetch_related('photos').order_by('-pet_id')
        if search_query:
            pets_qs = pets_qs.filter(name__icontains=search_query)

        guest_pets = [
            {
                'pet_id': pet.pet_id,
                'name': pet.name,
                'image_url': pet.primary_photo_url,
            }
            for pet in pets_qs
        ]
        return render(request, 'pets/pet_list.html', {
            'pets': guest_pets,
            'search_query': search_query,
            'is_guest_view': True,
        })

    # 1. Check for clear preferences action
    clear_prefs = request.GET.get('clear_preferences')

    # 2. Check GET query parameters
    species_param = request.GET.get('species')
    status_param = request.GET.get('status')

    # Allowed status choices validation
    valid_statuses = [choice[0] for choice in Pet.STATUS_CHOICES]

    # Resolve active filter: GET parameter > Cookie > Default empty
    if clear_prefs:
        species_filter = ''
        status_filter = ''
    else:
        if species_param is not None:
            species_filter = species_param.strip()
        else:
            cookie_species = request.COOKIES.get('pawfect_pref_species', '').strip()
            # Validate cookie value
            known_species = list(Pet.objects.values_list('species', flat=True).distinct())
            species_filter = cookie_species if cookie_species in known_species else ''

        if status_param is not None:
            status_filter = status_param.strip()
        else:
            cookie_status = request.COOKIES.get('pawfect_pref_status', '').strip()
            status_filter = cookie_status if cookie_status in valid_statuses else ''

    # Filter Pets QuerySet using strict visibility control
    pets = get_visible_pets_queryset(request.user).prefetch_related('photos').order_by('-pet_id')
    if search_query:
        pets = pets.filter(
            Q(name__icontains=search_query) |
            Q(species__icontains=search_query) |
            Q(breed__icontains=search_query)
        )
    if species_filter:
        pets = pets.filter(species__iexact=species_filter)
    if status_filter:
        pets = pets.filter(status=status_filter)

    distinct_species = get_visible_pets_queryset(request.user).values_list('species', flat=True).distinct()

    # 3. Retrieve Recently Viewed Pets from Django session (only visible pets)
    recently_viewed_ids = request.session.get('recently_viewed_pets', [])
    recently_viewed_pets = []
    if recently_viewed_ids:
        # Fetch active pets in database preserving order
        rv_dict = {p.pet_id: p for p in get_visible_pets_queryset(request.user).filter(pet_id__in=recently_viewed_ids).prefetch_related('photos')}
        for pid in recently_viewed_ids:
            if pid in rv_dict:
                recently_viewed_pets.append(rv_dict[pid])

    context = {
        'pets': pets,
        'search_query': search_query,
        'species_filter': species_filter,
        'status_filter': status_filter,
        'distinct_species': distinct_species,
        'status_choices': Pet.STATUS_CHOICES,
        'recently_viewed_pets': recently_viewed_pets,
        'has_saved_preferences': bool(request.COOKIES.get('pawfect_pref_species') or request.COOKIES.get('pawfect_pref_status')),
        'is_guest_view': False,
    }
    response = render(request, 'pets/pet_list.html', context)

    # 4. Handle Cookies (Set or Clear)
    if clear_prefs:
        response.delete_cookie('pawfect_pref_species')
        response.delete_cookie('pawfect_pref_status')
    else:
        # If user explicitly filtered, remember choice in 30-day cookie
        max_age = 30 * 24 * 60 * 60 # 30 days
        if species_param is not None:
            if species_filter:
                response.set_cookie('pawfect_pref_species', species_filter, max_age=max_age, httponly=True, samesite='Lax')
            else:
                response.delete_cookie('pawfect_pref_species')

        if status_param is not None:
            if status_filter:
                response.set_cookie('pawfect_pref_status', status_filter, max_age=max_age, httponly=True, samesite='Lax')
            else:
                response.delete_cookie('pawfect_pref_status')

    return response


def pet_live_search_api(request):
    """
    AJAX/Fetch JSON endpoint for live pet search on Browse Pets.
    - Authenticated users: searches by name, species, and breed, honoring
      species/status filters and adopted pet visibility restrictions.
    - Guests: searches by name only and returns ONLY minimal fields
      (pet_id, name, image_url, detail_url) without exposing extended pet details.
    """
    if request.method != 'GET':
        return JsonResponse({'error': 'Method not allowed.'}, status=405)

    q = request.GET.get('q', '').strip()
    pets = get_visible_pets_queryset(request.user).prefetch_related('photos').order_by('-pet_id')

    if not request.user.is_authenticated:
        if q:
            pets = pets.filter(name__icontains=q)

        results = []
        for pet in pets:
            results.append({
                'pet_id': pet.pet_id,
                'name': pet.name,
                'image_url': pet.primary_photo_url,
                'detail_url': reverse('pet_detail', args=[pet.pet_id]),
            })

        return JsonResponse({
            'pets': results,
            'count': len(results),
            'query': q,
            'restricted': True,
        })

    species_filter = request.GET.get('species', '').strip()
    status_filter = request.GET.get('status', '').strip()

    if q:
        pets = pets.filter(
            Q(name__icontains=q) |
            Q(species__icontains=q) |
            Q(breed__icontains=q)
        )
    if species_filter:
        pets = pets.filter(species__iexact=species_filter)
    if status_filter:
        pets = pets.filter(status=status_filter)

    is_admin = is_admin_user(request.user)

    results = []
    for pet in pets:
        image_url = pet.primary_photo_url
        raw_desc = pet.description or "A gentle and loving shelter companion looking for care and affection."
        snippet = Truncator(raw_desc).words(16, truncate=' ...')

        item = {
            'pet_id': pet.pet_id,
            'name': pet.name,
            'species': pet.species,
            'breed': pet.breed or 'Mixed Breed',
            'age': pet.age,
            'gender': pet.gender,
            'status': pet.status,
            'adoption_fee': str(pet.adoption_fee),
            'description': snippet,
            'image_url': image_url,
            'detail_url': reverse('pet_detail', args=[pet.pet_id]),
        }
        if is_admin:
            item['edit_url'] = reverse('pet_edit', args=[pet.pet_id])
            item['delete_url'] = reverse('pet_delete', args=[pet.pet_id])
        results.append(item)

    return JsonResponse({
        'pets': results,
        'count': len(results),
        'query': q,
        'restricted': False,
    })


def clear_recently_viewed_view(request):
    """
    Clears the recently viewed pets session history.
    """
    if 'recently_viewed_pets' in request.session:
        request.session['recently_viewed_pets'] = []
        request.session.modified = True
    messages.info(request, "Recently viewed history cleared.")
    return redirect(request.META.get('HTTP_REFERER', 'pet_list'))


@login_required_friendly("Please log in or create an account to view full pet details.")
def pet_detail_view(request, pet_id):
    """
    Authenticated view: displays full details, health overview, and photo gallery for a single pet.
    Guests are redirected to Login with a friendly message and preserved `next` URL.
    Maintains the latest 5 unique recently viewed pets in the user's Django session.
    Adopted pets are only accessible to Admins and the specific completed adopter.
    """
    pet = get_object_or_404(
        get_visible_pets_queryset(request.user).select_related('shelter', 'surrender_request', 'rescue_report')
                                               .prefetch_related('photos', 'health_records', 'health_documents'),
        pk=pet_id
    )
    photo_form = PetPhotoForm()

    # Session Management: update recently viewed pets (latest 5 unique, most recent first)
    rv_pets = request.session.get('recently_viewed_pets', [])
    if pet.pet_id in rv_pets:
        rv_pets.remove(pet.pet_id)
    rv_pets.insert(0, pet.pet_id)
    # Keep only latest 5
    request.session['recently_viewed_pets'] = rv_pets[:5]
    request.session.modified = True

    vaccination_records = [rec for rec in pet.health_records.all() if rec.record_type == 'Vaccination']

    context = {
        'pet': pet,
        'photo_form': photo_form,
        'vaccination_records': vaccination_records,
        'health_documents': pet.health_documents.all().order_by('-uploaded_at'),
    }
    return render(request, 'pets/pet_detail.html', context)


def _collect_and_validate_health_uploads(request, field_type_map):
    """
    Collect and validate multiple uploaded health certificate files from request.FILES.
    Returns (valid_pairs, errors_list) where valid_pairs is [(doc_type, uploaded_file), ...].
    """
    valid_pairs = []
    errors = []
    for field_name, doc_type in field_type_map.items():
        for uploaded_file in request.FILES.getlist(field_name):
            try:
                validate_health_document_file(uploaded_file)
                valid_pairs.append((doc_type, uploaded_file))
            except Exception as exc:
                msg = getattr(exc, 'message', None) or (exc.messages[0] if hasattr(exc, 'messages') else str(exc))
                errors.append(msg)
    return valid_pairs, errors


@role_required('Admin')
def pet_create_view(request):
    """
    Admin-only view: registers a new pet in shelter custody.
    Enforces physical intake origin business rule (linked to surrender or rescue).
    Also supports uploading an initial pet photograph, vaccination details, and health certificates.
    """
    doc_field_map = {
        'vaccination_certificates': 'Vaccination Certificate',
        'medical_certificates': 'Veterinary Health Certificate',
        'other_health_documents': 'Other Medical Document',
    }

    if request.method == 'POST':
        form = PetForm(request.POST)
        photo_form = PetPhotoForm(request.POST, request.FILES)
        valid_docs, doc_errors = _collect_and_validate_health_uploads(request, doc_field_map)

        if doc_errors:
            for err in doc_errors:
                messages.error(request, err)

        if form.is_valid() and not doc_errors:
            pet = form.save()

            # Handle optional initial photo upload
            if request.FILES.get('image'):
                if photo_form.is_valid():
                    photo = photo_form.save(commit=False)
                    photo.pet = pet
                    photo.save()

            # Handle optional initial vaccination record
            vacc_status = request.POST.get('vaccination_status', '').strip()
            vacc_received = request.POST.get('vaccines_received', '').strip()
            vacc_date_str = request.POST.get('vaccination_date', '').strip()
            next_due_str = request.POST.get('next_checkup_date', '').strip()
            vacc_notes = request.POST.get('vaccination_notes', '').strip()

            created_health = None
            if any([vacc_status, vacc_received, vacc_date_str, vacc_notes]):
                desc_parts = []
                if vacc_status:
                    desc_parts.append(f"Vaccination Status: {vacc_status}")
                if vacc_received:
                    desc_parts.append(f"Vaccines Received: {vacc_received}")
                if vacc_notes:
                    desc_parts.append(f"Notes: {vacc_notes}")

                t_date = datetime.date.today()
                if vacc_date_str:
                    try:
                        t_date = datetime.datetime.strptime(vacc_date_str, "%Y-%m-%d").date()
                    except ValueError:
                        pass

                n_date = None
                if next_due_str:
                    try:
                        n_date = datetime.datetime.strptime(next_due_str, "%Y-%m-%d").date()
                    except ValueError:
                        pass

                created_health = PetHealth.objects.create(
                    pet=pet,
                    record_type='Vaccination',
                    description=" | ".join(desc_parts) or "Initial shelter vaccination record",
                    treatment_date=t_date,
                    next_checkup_date=n_date,
                )

            # Save uploaded health/vaccination certificates
            for doc_type, uploaded_file in valid_docs:
                PetHealthDocument.objects.create(
                    pet=pet,
                    health_record=created_health,
                    document_type=doc_type,
                    title=uploaded_file.name,
                    file=uploaded_file,
                )

            messages.success(request, f"Pet '{pet.name}' was registered successfully in the shelter database!")
            return redirect('pet_detail', pet_id=pet.pet_id)
    else:
        form = PetForm()
        photo_form = PetPhotoForm()

    return render(request, 'pets/pet_form.html', {
        'form': form,
        'photo_form': photo_form,
        'action_title': 'Add New Pet to Shelter',
        'is_edit': False,
    })


@role_required('Admin')
def pet_update_view(request, pet_id):
    """
    Admin-only view: update details for an existing pet.
    """
    pet = get_object_or_404(Pet, pk=pet_id)

    if request.method == 'POST':
        form = PetForm(request.POST, instance=pet)
        if form.is_valid():
            form.save()
            messages.success(request, f"Details for '{pet.name}' updated successfully.")
            return redirect('pet_detail', pet_id=pet.pet_id)
    else:
        form = PetForm(instance=pet)

    return render(request, 'pets/pet_form.html', {
        'form': form,
        'pet': pet,
        'action_title': f"Edit Pet: {pet.name}",
        'is_edit': True,
    })


@role_required('Admin')
def pet_delete_view(request, pet_id):
    """
    Admin-only view: removes a pet record (confirmation required via POST).
    """
    pet = get_object_or_404(Pet, pk=pet_id)

    if request.method == 'POST':
        pet_name = pet.name
        pet.delete()
        messages.success(request, f"Pet '{pet_name}' has been deleted.")
        return redirect('pet_list')

    return render(request, 'pets/pet_confirm_delete.html', {'pet': pet})


@role_required('Admin')
def pet_photo_upload_view(request, pet_id):
    """
    Admin-only view: upload additional photos for an existing pet.
    """
    pet = get_object_or_404(Pet, pk=pet_id)

    if request.method == 'POST':
        form = PetPhotoForm(request.POST, request.FILES)
        if form.is_valid():
            photo = form.save(commit=False)
            photo.pet = pet
            photo.save()
            messages.success(request, "New photo uploaded successfully!")
        else:
            messages.error(request, "Error uploading photo. Please check the file and try again.")

    return redirect('pet_detail', pet_id=pet.pet_id)


@role_required('Admin')
def pet_photo_delete_view(request, photo_id):
    """
    Admin-only view: delete an individual pet photograph.
    """
    photo = get_object_or_404(PetPhoto, pk=photo_id)
    pet_id = photo.pet_id

    if request.method == 'POST':
        photo.delete()
        messages.success(request, "Photo removed successfully.")
    else:
        messages.warning(request, "Invalid request method for photo deletion.")

    return redirect('pet_detail', pet_id=pet_id)


# ==============================================================================
# PET HEALTH MANAGEMENT (ADMIN ONLY)
# ==============================================================================

@role_required('Admin')
def pet_health_create_view(request, pet_id):
    """
    Admin-only view: log a new health / veterinary record for a specific pet.
    """
    pet = get_object_or_404(Pet, pk=pet_id)

    if request.method == 'POST':
        form = PetHealthForm(request.POST)
        if form.is_valid():
            health_record = form.save(commit=False)
            health_record.pet = pet
            health_record.save()
            messages.success(request, f"New {health_record.record_type} record logged for {pet.name}.")
            return redirect('pet_detail', pet_id=pet.pet_id)
    else:
        form = PetHealthForm()

    return render(request, 'pets/pet_health_form.html', {
        'form': form,
        'pet': pet,
        'action_title': f"Add Health Record for {pet.name}",
        'is_edit': False,
    })


@role_required('Admin')
def pet_health_update_view(request, health_id):
    """
    Admin-only view: edit an existing health record.
    """
    health_record = get_object_or_404(PetHealth.objects.select_related('pet'), pk=health_id)
    pet = health_record.pet

    if request.method == 'POST':
        form = PetHealthForm(request.POST, instance=health_record)
        if form.is_valid():
            form.save()
            messages.success(request, f"Updated {health_record.record_type} record for {pet.name}.")
            return redirect('pet_detail', pet_id=pet.pet_id)
    else:
        form = PetHealthForm(instance=health_record)

    return render(request, 'pets/pet_health_form.html', {
        'form': form,
        'pet': pet,
        'health_record': health_record,
        'action_title': f"Edit Health Record: {health_record.record_type} for {pet.name}",
        'is_edit': True,
    })


@role_required('Admin')
def pet_health_delete_view(request, health_id):
    """
    Admin-only view: delete an existing health record.
    """
    health_record = get_object_or_404(PetHealth.objects.select_related('pet'), pk=health_id)
    pet_id = health_record.pet_id
    pet_name = health_record.pet.name

    if request.method == 'POST':
        record_type = health_record.record_type
        health_record.delete()
        messages.success(request, f"{record_type} record for {pet_name} was deleted.")
        return redirect('pet_detail', pet_id=pet_id)

    return render(request, 'pets/pet_health_confirm_delete.html', {
        'health_record': health_record,
        'pet': health_record.pet,
    })


@role_required('Admin')
def pet_document_upload_view(request, pet_id):
    """
    Admin-only view: upload additional health/vaccination certificates to an existing Pet.
    """
    pet = get_object_or_404(Pet, pk=pet_id)
    if request.method == 'POST':
        doc_type = request.POST.get('document_type', 'Vaccination Certificate').strip()
        if doc_type not in dict(PetHealthDocument.DOC_TYPE_CHOICES):
            doc_type = 'Vaccination Certificate'
        files = request.FILES.getlist('certificate_files')
        if not files:
            messages.warning(request, "Please select at least one PDF or image certificate to upload.")
            return redirect('pet_detail', pet_id=pet.pet_id)

        valid_docs = []
        errors = []
        for f in files:
            try:
                validate_health_document_file(f)
                valid_docs.append(f)
            except Exception as exc:
                msg = getattr(exc, 'message', None) or (exc.messages[0] if hasattr(exc, 'messages') else str(exc))
                errors.append(msg)

        if errors:
            for err in errors:
                messages.error(request, err)
            return redirect('pet_detail', pet_id=pet.pet_id)

        for f in valid_docs:
            PetHealthDocument.objects.create(
                pet=pet,
                document_type=doc_type,
                title=f.name,
                file=f,
            )
        messages.success(request, f"Uploaded {len(valid_docs)} certificate(s) for {pet.name}.")
    return redirect('pet_detail', pet_id=pet.pet_id)


@login_required_friendly("Please log in or create an account to view pet health certificates.")
def pet_document_download_view(request, doc_id):
    """
    Protected download/view endpoint for PetHealthDocument.
    Accessible to authenticated users who are allowed to view the associated Pet.
    Guests are redirected to Login.
    """
    doc = get_object_or_404(PetHealthDocument.objects.select_related('pet'), pk=doc_id)
    # Enforce pet visibility rules (e.g., adopted pets restricted to Admin + completed adopter)
    get_object_or_404(get_visible_pets_queryset(request.user), pk=doc.pet_id)

    if not doc.file:
        raise Http404("Document file not found.")

    inline = request.GET.get('view') == '1'
    filename = os.path.basename(doc.file.name)
    return FileResponse(doc.file.open('rb'), as_attachment=not inline, filename=filename)


@role_required('Admin')
def pet_document_delete_view(request, doc_id):
    """
    Admin-only view: delete a PetHealthDocument and its stored file.
    """
    doc = get_object_or_404(PetHealthDocument, pk=doc_id)
    pet_id = doc.pet_id
    if request.method == 'POST':
        if doc.file:
            doc.file.delete(save=False)
        doc.delete()
        messages.success(request, "Health certificate removed successfully.")
    return redirect('pet_detail', pet_id=pet_id)


# ==============================================================================
# STAGE 6 - ADOPTION MANAGEMENT MODULE
# ==============================================================================

@role_required(
    *NON_ADMIN_USER_ROLES,
    login_message="Please log in or create an account to apply for adoption.",
    denied_message="Administrators cannot submit personal adoption applications."
)
def adoption_apply_view(request, pet_id):
    """
    Submit an adoption application for an eligible pet.
    Accessible to authenticated non-admin users (Adopter, Pet Owner, Volunteer).
    Admins/superusers cannot apply.
    """
    pet = get_object_or_404(
        get_visible_pets_queryset(request.user).select_related('shelter').prefetch_related('photos'),
        pk=pet_id
    )

    # Business rule: Only pets marked 'Available for adoption' without an approved/completed
    # adoption application can receive new applications
    if pet.status != 'Available for adoption' or AdoptionApplication.objects.filter(
        pet=pet, status__in=['Approved', 'Completed']
    ).exists():
        messages.error(
            request,
            f"'{pet.name}' is currently {pet.status.lower()} and is not open for new adoption applications."
        )
        return redirect('pet_detail', pet_id=pet.pet_id)

    # Check for existing pending or approved applications
    existing_app = AdoptionApplication.objects.filter(
        adopter=request.user,
        pet=pet,
        status__in=['Submitted', 'Under review', 'Approved']
    ).first()

    if existing_app:
        messages.info(
            request,
            f"You already have an active application (#{existing_app.application_id}) for {pet.name}. Status: {existing_app.status}."
        )
        return redirect('my_applications')

    if request.method == 'POST':
        form = AdoptionApplicationForm(request.POST, user=request.user)
        if form.is_valid():
            app = form.save(commit=False)
            app.adopter = request.user
            app.pet = pet
            app.status = 'Submitted'
            app.save()

            notify_admins(
                title="New Adoption Application",
                message=f"{request.user.get_full_name() or request.user.username} applied to adopt {pet.name}.",
                notification_type='Adoption',
                related_ref=f"APP-{app.application_id}",
                target_url=reverse('admin_adoption_detail', args=[app.application_id]),
            )

            messages.success(
                request,
                f"Your adoption application for {pet.name} has been submitted successfully! "
                "Our shelter review team will review your application shortly."
            )
            return redirect('my_applications')
    else:
        form = AdoptionApplicationForm(user=request.user)

    return render(request, 'adoption/adoption_form.html', {
        'form': form,
        'pet': pet,
    })


@role_required(
    *NON_ADMIN_USER_ROLES,
    login_message="Please log in to view your adoption applications.",
    denied_message="Administrators manage adoptions through Admin Adoption Management."
)
def my_applications_view(request):
    """
    Lists all applications submitted by the logged-in non-admin user (Adopter, Pet Owner, Volunteer).
    Shows pet details, photo, submission date, status, and payment summary if approved.
    Admin users are redirected to Admin Management.
    """
    applications = AdoptionApplication.objects.filter(
        adopter=request.user
    ).select_related('pet', 'pet__shelter').prefetch_related('pet__photos', 'payment').order_by('-application_date', '-application_id')

    return render(request, 'adoption/my_applications.html', {
        'applications': applications,
    })


@role_required(
    *NON_ADMIN_USER_ROLES,
    login_message="Please log in to view your adoption application.",
    denied_message="Administrators inspect adoptions through Admin Adoption Management."
)
def application_detail_view(request, application_id):
    """
    Detailed breakdown of a single application submitted by this user.
    Admin users are redirected; object ownership is enforced.
    """
    app = get_object_or_404(
        AdoptionApplication.objects.select_related('pet', 'pet__shelter', 'adopter')
                                   .prefetch_related('pet__photos', 'payment'),
        pk=application_id,
        adopter=request.user
    )

    return render(request, 'adoption/application_detail.html', {
        'app': app,
        'is_admin': False,
    })


@role_required(
    *NON_ADMIN_USER_ROLES,
    login_message="Please log in to manage your adoption application.",
    denied_message="Administrators cannot cancel applications as an applicant."
)
def application_cancel_view(request, application_id):
    """
    Withdraw or cancel an application that is still Submitted or Under review.
    Enforces applicant ownership; rejects Admin users.
    """
    app = get_object_or_404(
        AdoptionApplication.objects.select_related('pet'),
        pk=application_id,
        adopter=request.user
    )

    if app.status not in ['Submitted', 'Under review']:
        messages.error(request, f"Application #{app.application_id} cannot be cancelled because its status is '{app.status}'.")
        return redirect('my_applications')

    if request.method == 'POST':
        pet_name = app.pet.name
        app.status = 'Rejected'
        app.save()
        messages.success(request, f"Your application for {pet_name} has been withdrawn.")
        return redirect('my_applications')

    return render(request, 'adoption/application_confirm_cancel.html', {
        'app': app,
    })


# ------------------------------------------------------------------------------
# ADMIN ADOPTION VIEWS
# ------------------------------------------------------------------------------

@role_required('Admin')
def admin_adoption_list_view(request):
    """
    Admin view: overview of all adoption applications across all pets.
    Includes search (applicant name, username, email, pet name) and status/date filtering.
    """
    query = request.GET.get('q', '').strip()
    status_filter = request.GET.get('status', '').strip()

    applications = AdoptionApplication.objects.select_related('adopter', 'adopter__profile', 'pet')\
                                              .prefetch_related('payment')\
                                              .order_by('-application_id')

    if query:
        applications = applications.filter(
            Q(pet__name__icontains=query) |
            Q(adopter__username__icontains=query) |
            Q(adopter__first_name__icontains=query) |
            Q(adopter__last_name__icontains=query) |
            Q(adopter__email__icontains=query)
        )

    if status_filter:
        applications = applications.filter(status=status_filter)

    context = {
        'applications': applications,
        'query': query,
        'status_filter': status_filter,
        'status_choices': AdoptionApplication.STATUS_CHOICES,
    }
    return render(request, 'adoption/admin_adoption_list.html', context)


@role_required('Admin')
def admin_adoption_detail_view(request, application_id):
    """
    Admin view: inspect full adoption application details, view/update status,
    record review notes, manage adoption processing, and access payment recording.
    """
    app = get_object_or_404(
        AdoptionApplication.objects.select_related('adopter', 'adopter__profile', 'pet', 'pet__shelter')
                                   .prefetch_related('pet__photos', 'payment'),
        pk=application_id
    )

    payment_record = getattr(app, 'payment', None)
    is_adoption_completed = (app.status == 'Completed' and app.pet.status == 'Adopted')

    if request.method == 'POST':
        action = request.POST.get('action')

        if is_adoption_completed:
            messages.error(
                request,
                "This adoption has already been completed and finalized. Review and handover controls are locked."
            )
            return redirect('admin_adoption_detail', application_id=app.application_id)

        if action == 'review':
            old_status = app.status
            review_form = AdminApplicationReviewForm(request.POST, instance=app)
            if review_form.is_valid():
                new_status = review_form.cleaned_data['status']
                notes = review_form.cleaned_data.get('review_notes')
                sync_pet = review_form.cleaned_data.get('update_pet_status')

                # Rule: Check if another application is already approved for this pet
                if new_status in ['Approved', 'Completed']:
                    other_approved = AdoptionApplication.objects.filter(
                        pet=app.pet,
                        status__in=['Approved', 'Completed']
                    ).exclude(pk=app.application_id).first()

                    if other_approved:
                        messages.error(
                            request,
                            f"Cannot approve: Pet '{app.pet.name}' already has an approved/completed application (#{other_approved.application_id})."
                        )
                        return redirect('admin_adoption_detail', application_id=app.application_id)
                # Save application status
                app = review_form.save()

                # Append review notes to living_environment or internal record
                if notes:
                    timestamp_note = f"\n[Admin Review - {request.user.username}]: {notes}"
                    app.living_environment = (app.living_environment or '') + timestamp_note
                    app.save(update_fields=['living_environment'])

                if app.status != old_status:
                    if app.status == 'Approved':
                        u_title = "Adoption Application Approved"
                        u_msg = f"Your adoption application for {app.pet.name} has been approved."
                    elif app.status == 'Rejected':
                        u_title = "Adoption Application Rejected"
                        u_msg = f"Your adoption application for {app.pet.name} has been rejected."
                    else:
                        u_title = "Adoption Application Status Updated"
                        u_msg = f"Your adoption application for {app.pet.name} is now '{app.status}'."
                    notify_user(
                        recipient=app.adopter,
                        title=u_title,
                        message=u_msg,
                        notification_type='Adoption',
                        related_ref=f"APP-{app.application_id}",
                        target_url=reverse('application_detail', args=[app.application_id]),
                    )

                # Synchronize pet status
                if sync_pet:
                    if new_status == 'Approved' and app.pet.status != 'Adopted':
                        app.pet.status = 'Adoption pending'
                        app.pet.save(update_fields=['status'])
                    elif new_status == 'Completed':
                        app.pet.status = 'Adopted'
                        app.pet.save(update_fields=['status'])
                    elif new_status == 'Rejected' and app.pet.status == 'Adoption pending':
                        # If previously pending and rejected, revert pet to available
                        app.pet.status = 'Available for adoption'
                        app.pet.save(update_fields=['status'])

                messages.success(request, f"Application #{app.application_id} updated to '{app.status}'.")
                return redirect('admin_adoption_detail', application_id=app.application_id)

        elif action == 'finalize_adoption':
            if app.status == 'Completed' or app.pet.status == 'Adopted':
                messages.error(request, "This adoption has already been finalized.")
                return redirect('admin_adoption_detail', application_id=app.application_id)

            other_approved = AdoptionApplication.objects.filter(
                pet=app.pet,
                status__in=['Approved', 'Completed']
            ).exclude(pk=app.application_id).first()
            if other_approved:
                messages.error(
                    request,
                    f"Cannot finalize: Pet '{app.pet.name}' already has another approved/completed application (#{other_approved.application_id})."
                )
                return redirect('admin_adoption_detail', application_id=app.application_id)

            # Finalize: Set application to Completed and Pet to Adopted
            app.status = 'Completed'
            app.save(update_fields=['status'])
            app.pet.status = 'Adopted'
            app.pet.save(update_fields=['status'])
            notify_user(
                recipient=app.adopter,
                title="Adoption Completed",
                message=f"Your adoption application for {app.pet.name} has been completed!",
                notification_type='Adoption',
                related_ref=f"APP-{app.application_id}",
                target_url=reverse('application_detail', args=[app.application_id]),
            )
            messages.success(
                request,
                f"Adoption of '{app.pet.name}' finalized successfully! Pet status set to 'Adopted'."
            )
            return redirect('admin_adoption_detail', application_id=app.application_id)

    review_form = AdminApplicationReviewForm(instance=app)
    payment_form = AdoptionPaymentRecordForm(instance=payment_record) if payment_record else AdoptionPaymentRecordForm(initial={'amount': app.pet.adoption_fee})

    return render(request, 'adoption/admin_adoption_detail.html', {
        'app': app,
        'review_form': review_form,
        'payment_form': payment_form,
        'payment_record': payment_record,
        'is_adoption_completed': is_adoption_completed,
    })


@role_required('Admin')
def admin_record_payment_view(request, application_id):
    """
    Admin view: record or update adoption payment fee for an approved application.
    Locked once the adoption is completed and the pet is adopted.
    """
    app = get_object_or_404(
        AdoptionApplication.objects.select_related('pet'),
        pk=application_id
    )

    if app.status == 'Completed' and app.pet.status == 'Adopted':
        messages.error(
            request,
            "Cannot modify or record duplicate payments for an already completed adoption."
        )
        return redirect('admin_adoption_detail', application_id=app.application_id)

    payment_record = getattr(app, 'payment', None)

    if request.method == 'POST':
        form = AdoptionPaymentRecordForm(request.POST, instance=payment_record)
        if form.is_valid():
            payment = form.save(commit=False)
            payment.application = app
            payment.save()
            messages.success(
                request,
                f"Adoption fee payment of ₹{payment.amount} recorded successfully for Application #{app.application_id}!"
            )
        else:
            messages.error(request, 'Please correct errors in the payment record form.')

    return redirect('admin_adoption_detail', application_id=app.application_id)


# ==============================================================================
# STAGE 7 - RESCUE AND SURRENDER MANAGEMENT MODULE
# ==============================================================================

@role_required(
    ROLE_PET_OWNER,
    login_message="Please log in or create a Pet Owner account to submit a pet surrender request.",
    denied_message="Only registered Pet Owner accounts can submit pet surrender requests."
)
def surrender_create_view(request):
    """
    Pet Owner view: submit a responsible pet surrender request with optional health/vaccination certificates.
    Does NOT create a Pet record immediately.
    """
    doc_field_map = {
        'vaccination_certificates': 'Vaccination Certificate',
        'medical_certificates': 'Veterinary Health Certificate',
        'other_health_documents': 'Other Health Document',
    }

    if request.method == 'POST':
        form = SurrenderRequestForm(request.POST, request.FILES, user=request.user)
        valid_docs, doc_errors = _collect_and_validate_health_uploads(request, doc_field_map)

        if doc_errors:
            for err in doc_errors:
                messages.error(request, err)

        if form.is_valid() and not doc_errors:
            surrender = form.save(commit=False)
            surrender.owner = request.user
            surrender.status = 'Submitted'
            surrender.save()

            for doc_type, uploaded_file in valid_docs:
                SurrenderHealthDocument.objects.create(
                    surrender_request=surrender,
                    document_type=doc_type,
                    file=uploaded_file,
                )

            notify_admins(
                title="New Pet Surrender Request",
                message=f"{request.user.get_full_name() or request.user.username} submitted a surrender request for {surrender.pet_name} ({surrender.species}).",
                notification_type='Surrender',
                related_ref=f"SUR-{surrender.request_id}",
                target_url=reverse('admin_surrender_detail', args=[surrender.request_id]),
            )

            messages.success(
                request,
                f"Surrender Request #{surrender.request_id} for '{surrender.pet_name}' has been submitted successfully! "
                "Our shelter intake administration will review your request and contact you."
            )
            return redirect('my_requests')
    else:
        form = SurrenderRequestForm(user=request.user)

    return render(request, 'intake/surrender_form.html', {'form': form})


@role_required(
    *NON_ADMIN_USER_ROLES,
    login_message="Please log in or create an account to report a stray or injured animal.",
    denied_message="Administrators manage rescue reports through Admin Intake Management."
)
def rescue_report_create_view(request):
    """
    Authenticated non-admin view: report a stray, abandoned, or injured animal.
    Does NOT create a Pet record immediately.
    """
    if request.method == 'POST':
        form = RescueReportForm(request.POST, request.FILES, user=request.user)
        if form.is_valid():
            report = form.save(commit=False)
            report.reported_by = request.user
            report.status = 'Submitted'
            report.save()

            notify_admins(
                title="New Stray Rescue Report",
                message=f"{request.user.get_full_name() or request.user.username} reported a {report.species} at {report.location}.",
                notification_type='Rescue',
                related_ref=f"RES-{report.report_id}",
                target_url=reverse('admin_rescue_detail', args=[report.report_id]),
            )

            messages.success(
                request,
                f"Rescue Report #{report.report_id} has been submitted! Our emergency rescue coordinators have been alerted."
            )
            return redirect('my_requests')
    else:
        form = RescueReportForm(user=request.user)

    return render(request, 'intake/rescue_form.html', {'form': form})


@role_required(
    *NON_ADMIN_USER_ROLES,
    login_message="Please log in to view your requests and rescue reports.",
    denied_message="Administrators manage surrender and rescue intake through Admin Intake Management."
)
def my_requests_view(request):
    """
    User view: lists rescue reports (and surrender requests for Pet Owners) submitted by the logged-in user.
    """
    if get_user_role(request.user) == ROLE_PET_OWNER:
        surrenders = SurrenderRequest.objects.filter(owner=request.user).order_by('-request_id')
    else:
        surrenders = SurrenderRequest.objects.none()
    rescues = RescueReport.objects.filter(reported_by=request.user).order_by('-report_id')

    return render(request, 'intake/my_requests.html', {
        'surrenders': surrenders,
        'rescues': rescues,
    })


@role_required(
    ROLE_PET_OWNER,
    login_message="Please log in with a Pet Owner account to view surrender request details.",
    denied_message="Only registered Pet Owner accounts can view personal surrender requests."
)
def surrender_detail_view(request, request_id):
    """
    User view: details of a surrender request submitted by the logged-in Pet Owner.
    """
    surrender = get_object_or_404(SurrenderRequest, pk=request_id, owner=request.user)
    return render(request, 'intake/surrender_detail.html', {'surrender': surrender})


@login_required_friendly("Please log in to view your rescue report details.")
def rescue_detail_view(request, report_id):
    """
    User view: details of a rescue report submitted by the logged-in user.
    """
    report = get_object_or_404(RescueReport, pk=report_id, reported_by=request.user)
    return render(request, 'intake/rescue_detail.html', {'report': report})


@role_required(
    ROLE_PET_OWNER,
    login_message="Please log in with a Pet Owner account to manage surrender requests.",
    denied_message="Only registered Pet Owner accounts can manage personal surrender requests."
)
def surrender_cancel_view(request, request_id):
    """
    Pet Owner view: cancel or withdraw a pending surrender request.
    """
    surrender = get_object_or_404(SurrenderRequest, pk=request_id, owner=request.user)
    if surrender.status not in ['Submitted', 'Under review']:
        messages.error(request, f"Request #{surrender.request_id} cannot be cancelled as its status is '{surrender.status}'.")
        return redirect('my_requests')

    if request.method == 'POST':
        surrender.status = 'Rejected'
        surrender.save(update_fields=['status'])
        messages.success(request, f"Surrender request for '{surrender.pet_name}' has been withdrawn.")
        return redirect('my_requests')

    return render(request, 'intake/confirm_cancel.html', {
        'item_title': f"Surrender Request #{surrender.request_id} for '{surrender.pet_name}'",
        'cancel_url': 'my_requests',
    })


# ------------------------------------------------------------------------------
# ADMIN INTAKE MANAGEMENT VIEWS
# ------------------------------------------------------------------------------

@role_required('Admin')
def admin_intake_list_view(request):
    """
    Admin view: overview of all surrender requests and rescue reports.
    Supports tab filtering ('surrenders' or 'rescues') and status search.
    """
    tab = request.GET.get('tab', 'surrenders')
    query = request.GET.get('q', '').strip()
    status_filter = request.GET.get('status', '').strip()

    surrenders = SurrenderRequest.objects.select_related('owner', 'owner__profile').order_by('-request_id')
    rescues = RescueReport.objects.select_related('reported_by', 'reported_by__profile').order_by('-report_id')

    if query:
        surrenders = surrenders.filter(
            Q(pet_name__icontains=query) |
            Q(species__icontains=query) |
            Q(owner__username__icontains=query) |
            Q(owner__first_name__icontains=query)
        )
        rescues = rescues.filter(
            Q(species__icontains=query) |
            Q(location__icontains=query) |
            Q(description__icontains=query) |
            Q(reported_by__username__icontains=query)
        )

    if status_filter:
        surrenders = surrenders.filter(status=status_filter)
        rescues = rescues.filter(status=status_filter)

    return render(request, 'intake/admin_intake_list.html', {
        'tab': tab,
        'surrenders': surrenders,
        'rescues': rescues,
        'query': query,
        'status_filter': status_filter,
        'surrender_status_choices': SurrenderRequest.STATUS_CHOICES,
        'rescue_status_choices': RescueReport.STATUS_CHOICES,
    })


@role_required('Admin')
def admin_surrender_detail_view(request, request_id):
    """
    Admin view: review surrender request, update status, and convert to admitted Pet on physical intake.
    """
    surrender = get_object_or_404(
        SurrenderRequest.objects.select_related('owner', 'owner__profile').prefetch_related('health_documents'),
        pk=request_id
    )
    admitted_pet = getattr(surrender, 'admitted_pet', None)

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'review':
            old_status = surrender.status
            review_form = AdminSurrenderReviewForm(request.POST, instance=surrender)
            if review_form.is_valid():
                notes = review_form.cleaned_data.get('review_notes')
                surrender = review_form.save()
                if notes:
                    surrender.reason += f"\n[Admin Review - {request.user.username}]: {notes}"
                    surrender.save(update_fields=['reason'])
                if surrender.status != old_status:
                    if surrender.status == 'Approved':
                        s_title = "Surrender Request Approved"
                        s_msg = f"Your surrender request for {surrender.pet_name} has been approved."
                    elif surrender.status == 'Rejected':
                        s_title = "Surrender Request Rejected"
                        s_msg = f"Your surrender request for {surrender.pet_name} has been rejected."
                    else:
                        s_title = "Surrender Request Status Updated"
                        s_msg = f"Your surrender request for {surrender.pet_name} is now '{surrender.status}'."
                    notify_user(
                        recipient=surrender.owner,
                        title=s_title,
                        message=s_msg,
                        notification_type='Surrender',
                        related_ref=f"SUR-{surrender.request_id}",
                        target_url=reverse('surrender_detail', args=[surrender.request_id]),
                    )
                messages.success(request, f"Surrender Request #{surrender.request_id} updated to '{surrender.status}'.")
                return redirect('admin_surrender_detail', request_id=surrender.request_id)

        elif action == 'create_pet':
            # Admit into shelter: verify no existing pet record
            if admitted_pet:
                messages.error(request, "A Pet record is already admitted for this surrender request.")
                return redirect('admin_surrender_detail', request_id=surrender.request_id)

            shelter = Shelter.objects.first()
            if not shelter:
                messages.error(request, "No Shelter record exists in the database. Please add a Shelter in Admin first.")
                return redirect('admin_surrender_detail', request_id=surrender.request_id)

            # Auto-create Pet record
            pet = Pet.objects.create(
                shelter=shelter,
                surrender_request=surrender,
                name=surrender.pet_name,
                species=surrender.species,
                breed='Mixed / Surrendered',
                age=1.0,
                gender='Unknown',
                description=f"Surrendered by {surrender.owner.username}. Notes: {surrender.reason}",
                intake_source='Surrender',
                intake_date=datetime.date.today(),
                adoption_fee=0.00,
                status='In care'
            )

            # Update surrender status to Intake completed
            surrender.status = 'Intake completed'
            surrender.save(update_fields=['status'])

            notify_user(
                recipient=surrender.owner,
                title="Surrender Intake Completed",
                message=f"Your surrender request for {surrender.pet_name} has been completed and admitted to the shelter.",
                notification_type='Surrender',
                related_ref=f"SUR-{surrender.request_id}",
                target_url=reverse('surrender_detail', args=[surrender.request_id]),
            )

            messages.success(request, f"Physical intake confirmed! Pet record '{pet.name}' created in shelter custody.")
            return redirect('pet_edit', pet_id=pet.pet_id)

    review_form = AdminSurrenderReviewForm(instance=surrender)
    return render(request, 'intake/admin_surrender_detail.html', {
        'surrender': surrender,
        'review_form': review_form,
        'admitted_pet': admitted_pet,
        'health_documents': surrender.health_documents.all().order_by('-uploaded_at'),
    })


@login_required_friendly("Please log in to access surrender health documents.")
def surrender_document_download_view(request, doc_id):
    """
    Protected download/view endpoint for SurrenderHealthDocument.
    Accessible ONLY to Admin or the Pet Owner who submitted the surrender request.
    """
    doc = get_object_or_404(SurrenderHealthDocument.objects.select_related('surrender_request'), pk=doc_id)
    if not is_admin_user(request.user) and doc.surrender_request.owner != request.user:
        messages.warning(request, "You do not have permission to access this surrender document.")
        return redirect(get_role_redirect_url(request.user))

    if not doc.file:
        raise Http404("Document file not found.")

    inline = request.GET.get('view') == '1'
    filename = os.path.basename(doc.file.name)
    return FileResponse(doc.file.open('rb'), as_attachment=not inline, filename=filename)


@role_required('Admin')
def admin_rescue_detail_view(request, report_id):
    """
    Admin view: review rescue report, assign dispatch, and convert to admitted Pet on rescue intake.
    """
    report = get_object_or_404(
        RescueReport.objects.select_related('reported_by', 'reported_by__profile'),
        pk=report_id
    )
    admitted_pet = getattr(report, 'admitted_pet', None)

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'review':
            review_form = AdminRescueReviewForm(request.POST, instance=report)
            if review_form.is_valid():
                notes = review_form.cleaned_data.get('review_notes')
                report = review_form.save()
                if notes:
                    report.description += f"\n[Admin Rescue Dispatch]: {notes}"
                    report.save(update_fields=['description'])
                messages.success(request, f"Rescue Report #{report.report_id} updated to '{report.status}'.")
                return redirect('admin_rescue_detail', report_id=report.report_id)

        elif action == 'create_pet':
            if admitted_pet:
                messages.error(request, "A Pet record is already admitted for this rescue report.")
                return redirect('admin_rescue_detail', report_id=report.report_id)

            shelter = Shelter.objects.first()
            if not shelter:
                messages.error(request, "No Shelter record exists in the database. Please add a Shelter in Admin first.")
                return redirect('admin_rescue_detail', report_id=report.report_id)

            # Auto-create Pet record
            pet = Pet.objects.create(
                shelter=shelter,
                rescue_report=report,
                name=f"Rescued {report.species} #{report.report_id}",
                species=report.species,
                breed='Rescued Mixed',
                age=1.0,
                gender='Unknown',
                description=f"Rescued from {report.location}. {report.description}",
                intake_source='Rescue',
                intake_date=datetime.date.today(),
                adoption_fee=0.00,
                status='In care'
            )

            # Update report status to Rescued
            report.status = 'Rescued'
            report.save(update_fields=['status'])

            messages.success(request, f"Physical rescue intake confirmed! Pet '{pet.name}' registered into shelter.")
            return redirect('pet_edit', pet_id=pet.pet_id)

    review_form = AdminRescueReviewForm(instance=report)
    return render(request, 'intake/admin_rescue_detail.html', {
        'report': report,
        'review_form': review_form,
        'admitted_pet': admitted_pet,
    })


# ==============================================================================
# STAGE 8 - VOLUNTEER MANAGEMENT VIEWS
# ==============================================================================

def volunteer_register_view(request):
    """
    Volunteer registration page.
    - Guests: on GET invites them to login or signup; on POST redirects to login.
    - Admins: redirected to Admin Volunteer Management.
    - Logged-in non-admin users: can register or update their Volunteer profile.
    """
    if not request.user.is_authenticated:
        if request.method == 'POST':
            return redirect_to_login_with_message(
                request,
                "Please log in or create an account to register as a volunteer."
            )
        return render(request, 'volunteers/volunteer_register.html', {
            'is_anonymous': True,
        })

    if is_admin_user(request.user):
        messages.info(request, "Administrators manage volunteer applications through Admin Volunteer Management.")
        return redirect('admin_volunteer_list')

    volunteer = Volunteer.objects.filter(user=request.user).first()

    if request.method == 'POST':
        form = VolunteerRegistrationForm(request.POST, instance=volunteer)
        if form.is_valid():
            vol_obj = form.save(commit=False)
            vol_obj.user = request.user
            if not volunteer:
                vol_obj.status = 'Pending'
                messages.success(request, "Thank you for applying to be a volunteer! Our admin team will review your application soon.")
            else:
                messages.success(request, "Your volunteer profile details have been updated.")
            vol_obj.save()
            if not volunteer:
                notify_admins(
                    title="New Volunteer Registration",
                    message=f"{request.user.get_full_name() or request.user.username} registered as a volunteer ({vol_obj.preference}).",
                    notification_type='Volunteer',
                    related_ref=f"VOL-{vol_obj.volunteer_id}",
                    target_url=reverse('admin_volunteer_detail', args=[vol_obj.volunteer_id]),
                )
            return redirect('volunteer_register')
    else:
        form = VolunteerRegistrationForm(instance=volunteer)

    return render(request, 'volunteers/volunteer_register.html', {
        'form': form,
        'volunteer': volunteer,
        'is_anonymous': False,
    })


@role_required('Volunteer')
def volunteer_join_request_view(request, activity_id):
    """
    Workflow Step 1 & 2:
    Active volunteer views an available opportunity and submits a request to join.
    - Ensures volunteer is Approved & Active.
    - Checks activity capacity and prevents duplicate requests.
    - Records the request as 'Pending' for Admin review.
    """
    volunteer = get_object_or_404(Volunteer, user=request.user)

    if volunteer.status != 'Active':
        messages.error(request, "Only approved and active volunteers can request to join opportunities.")
        return redirect('volunteer_dashboard')

    activity = get_object_or_404(VolunteerActivity, activity_id=activity_id)

    if activity.status in ['Completed', 'Cancelled']:
        messages.error(request, "This opportunity is no longer accepting participation requests.")
        return redirect('volunteer_dashboard')

    # Check existing assignment/request
    existing_assignment = VolunteerAssignment.objects.filter(volunteer=volunteer, activity=activity).first()
    if existing_assignment:
        if existing_assignment.completion_status in ['Pending', 'Approved', 'Confirmed', 'Assigned']:
            messages.warning(request, f"You have already requested or been confirmed for '{activity.title}'.")
            return redirect('volunteer_dashboard')

    if activity.is_full():
        messages.error(request, f"Sorry, '{activity.title}' has already reached its maximum volunteer capacity.")
        return redirect('volunteer_dashboard')

    if request.method == 'POST':
        form = VolunteerJoinRequestForm(request.POST)
        if form.is_valid():
            if existing_assignment:
                # Re-activate previous withdrawn/rejected record
                existing_assignment.completion_status = 'Pending'
                existing_assignment.request_notes = form.cleaned_data.get('request_notes')
                existing_assignment.admin_response_notes = None
                existing_assignment.save()
            else:
                VolunteerAssignment.objects.create(
                    volunteer=volunteer,
                    activity=activity,
                    request_notes=form.cleaned_data.get('request_notes'),
                    completion_status='Pending'
                )
            messages.success(request, f"Your request to join '{activity.title}' has been submitted for Admin review!")
            return redirect('volunteer_dashboard')
    else:
        form = VolunteerJoinRequestForm()

    return render(request, 'volunteers/volunteer_join_request.html', {
        'activity': activity,
        'volunteer': volunteer,
        'form': form,
    })


@role_required('Volunteer')
def volunteer_withdraw_request_view(request, assignment_id):
    """
    Allows a volunteer to withdraw a pending request or an approved/confirmed participation
    before the duty/activity starts.
    """
    assignment = get_object_or_404(VolunteerAssignment, assignment_id=assignment_id)

    if assignment.volunteer.user != request.user:
        messages.error(request, "You are not authorized to withdraw this participation.")
        return redirect('volunteer_dashboard')

    if assignment.completion_status in ['Completed', 'Absent']:
        messages.error(request, "You cannot withdraw from past or completed activities.")
        return redirect('volunteer_dashboard')

    if request.method == 'POST':
        assignment.completion_status = 'Withdrawn'
        assignment.save(update_fields=['completion_status'])
        messages.success(request, f"You have withdrawn from '{assignment.activity.title}'. The slot is now released.")
        return redirect('volunteer_dashboard')

    return render(request, 'volunteers/volunteer_withdraw_confirm.html', {
        'assignment': assignment,
    })



@role_required('Admin')
def admin_volunteer_list_view(request):
    """
    Admin management view: Lists all registered volunteers with status filtering and search.
    Supports quick actions to approve (Active) or set Inactive.
    """
    status_filter = request.GET.get('status', '').strip()
    search_query = request.GET.get('q', '').strip()

    volunteers = Volunteer.objects.select_related('user').order_by('-volunteer_id')

    if status_filter:
        volunteers = volunteers.filter(status=status_filter)
    if search_query:
        volunteers = volunteers.filter(
            Q(user__username__icontains=search_query) |
            Q(user__first_name__icontains=search_query) |
            Q(user__last_name__icontains=search_query) |
            Q(skills__icontains=search_query) |
            Q(availability__icontains=search_query)
        )

    # Quick approval / status change via POST
    if request.method == 'POST':
        vol_id = request.POST.get('volunteer_id')
        new_status = request.POST.get('new_status')
        if vol_id and new_status in ['Pending', 'Active', 'Inactive']:
            target_vol = get_object_or_404(Volunteer, volunteer_id=vol_id)
            old_status = target_vol.status
            target_vol.status = new_status
            target_vol.save(update_fields=['status'])
            if new_status != old_status:
                if new_status == 'Active':
                    v_title = "Volunteer Registration Approved"
                    v_msg = "Your volunteer registration has been approved! You can now join shelter duties and activities."
                elif new_status == 'Inactive':
                    v_title = "Volunteer Status Updated"
                    v_msg = "Your volunteer registration status has been set to Inactive."
                else:
                    v_title = "Volunteer Status Updated"
                    v_msg = f"Your volunteer registration status is now '{new_status}'."
                notify_user(
                    recipient=target_vol.user,
                    title=v_title,
                    message=v_msg,
                    notification_type='Volunteer',
                    related_ref=f"VOL-{target_vol.volunteer_id}",
                    target_url=reverse('volunteer_dashboard'),
                )
            messages.success(request, f"Updated volunteer {target_vol.user.username} status to '{new_status}'.")
            return redirect('admin_volunteer_list')

    status_choices = Volunteer.STATUS_CHOICES
    pending_count = Volunteer.objects.filter(status='Pending').count()
    active_count = Volunteer.objects.filter(status='Active').count()
    inactive_count = Volunteer.objects.filter(status='Inactive').count()

    return render(request, 'volunteers/admin_volunteer_list.html', {
        'volunteers': volunteers,
        'status_filter': status_filter,
        'search_query': search_query,
        'status_choices': status_choices,
        'pending_count': pending_count,
        'active_count': active_count,
        'inactive_count': inactive_count,
    })


@role_required('Admin')
def admin_volunteer_detail_view(request, volunteer_id):
    """
    Admin view to inspect a volunteer's full profile, assigned activities history,
    and update their approval/active status.
    """
    volunteer = get_object_or_404(Volunteer.objects.select_related('user'), volunteer_id=volunteer_id)
    assignments = volunteer.assignments.select_related('activity').order_by('-assignment_id')

    if request.method == 'POST':
        old_status = volunteer.status
        form = VolunteerStatusUpdateForm(request.POST, instance=volunteer)
        if form.is_valid():
            form.save()
            if volunteer.status != old_status:
                if volunteer.status == 'Active':
                    v_title = "Volunteer Registration Approved"
                    v_msg = "Your volunteer registration has been approved! You can now join shelter duties and activities."
                elif volunteer.status == 'Inactive':
                    v_title = "Volunteer Status Updated"
                    v_msg = "Your volunteer registration status has been set to Inactive."
                else:
                    v_title = "Volunteer Status Updated"
                    v_msg = f"Your volunteer registration status is now '{volunteer.status}'."
                notify_user(
                    recipient=volunteer.user,
                    title=v_title,
                    message=v_msg,
                    notification_type='Volunteer',
                    related_ref=f"VOL-{volunteer.volunteer_id}",
                    target_url=reverse('volunteer_dashboard'),
                )
            messages.success(request, f"Volunteer {volunteer.user.username}'s status updated to '{volunteer.status}'.")
            return redirect('admin_volunteer_detail', volunteer_id=volunteer.volunteer_id)
    else:
        form = VolunteerStatusUpdateForm(instance=volunteer)

    return render(request, 'volunteers/admin_volunteer_detail.html', {
        'volunteer': volunteer,
        'assignments': assignments,
        'form': form,
    })


@role_required('Admin')
def admin_activity_list_view(request):
    """
    Admin management view: List all shelter volunteer activities and duties.
    Supports filtering by category (Regular Duty, Special Activity) and status (Upcoming, In Progress, Completed, Cancelled).
    """
    category_filter = request.GET.get('category', '').strip()
    status_filter = request.GET.get('status', '').strip()
    search_query = request.GET.get('q', '').strip()

    activities = VolunteerActivity.objects.prefetch_related('assignments').order_by('-activity_id')

    if category_filter:
        activities = activities.filter(category=category_filter)
    if status_filter:
        activities = activities.filter(status=status_filter)
    if search_query:
        activities = activities.filter(
            Q(title__icontains=search_query) |
            Q(location__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(schedule_details__icontains=search_query)
        )

    category_choices = VolunteerActivity.CATEGORY_CHOICES
    status_choices = VolunteerActivity.STATUS_CHOICES

    regular_duties_count = VolunteerActivity.objects.filter(category='Regular Duty').count()
    special_activities_count = VolunteerActivity.objects.filter(category='Special Activity').count()

    return render(request, 'volunteers/admin_activity_list.html', {
        'activities': activities,
        'category_filter': category_filter,
        'status_filter': status_filter,
        'search_query': search_query,
        'category_choices': category_choices,
        'status_choices': status_choices,
        'regular_duties_count': regular_duties_count,
        'special_activities_count': special_activities_count,
    })


@role_required('Admin')
def admin_activity_create_view(request):
    """
    Admin view to create a new volunteer activity/event.
    """
    if request.method == 'POST':
        form = VolunteerActivityForm(request.POST)
        if form.is_valid():
            activity = form.save()
            messages.success(request, f"Volunteer activity '{activity.title}' created successfully!")
            return redirect('admin_activity_detail', activity_id=activity.activity_id)
    else:
        form = VolunteerActivityForm()

    return render(request, 'volunteers/admin_activity_form.html', {
        'form': form,
        'is_edit': False,
    })


@role_required('Admin')
def admin_activity_edit_view(request, activity_id):
    """
    Admin view to edit an existing volunteer activity/event.
    """
    activity = get_object_or_404(VolunteerActivity, activity_id=activity_id)

    if request.method == 'POST':
        form = VolunteerActivityForm(request.POST, instance=activity)
        if form.is_valid():
            form.save()
            assigned_vols = activity.assignments.filter(
                completion_status__in=['Pending', 'Approved', 'Confirmed', 'Assigned']
            ).select_related('volunteer__user')
            for assign in assigned_vols:
                notify_user(
                    recipient=assign.volunteer.user,
                    title="Volunteer Activity Updated",
                    message=f"The activity '{activity.title}' you are signed up for has been updated.",
                    notification_type='Volunteer',
                    related_ref=f"ACT-{activity.activity_id}",
                    target_url=reverse('volunteer_dashboard'),
                )
            messages.success(request, f"Activity '{activity.title}' updated successfully.")
            return redirect('admin_activity_detail', activity_id=activity.activity_id)
    else:
        form = VolunteerActivityForm(instance=activity)

    return render(request, 'volunteers/admin_activity_form.html', {
        'form': form,
        'activity': activity,
        'is_edit': True,
    })


@role_required('Admin')
def admin_activity_detail_view(request, activity_id):
    """
    Admin view to view activity/duty details, inspect volunteer participation requests,
    approve/reject pending requests, record attendance/completion, or publish/cancel.
    Admin reviews and confirms requests; no forced volunteer assignments.
    """
    activity = get_object_or_404(VolunteerActivity, activity_id=activity_id)
    assignments = activity.assignments.select_related('volunteer__user').order_by('-assigned_date')

    pending_requests = assignments.filter(completion_status='Pending')
    confirmed_volunteers = assignments.filter(completion_status__in=['Approved', 'Confirmed', 'Assigned'])
    completed_or_past = assignments.filter(completion_status__in=['Completed', 'Absent'])
    withdrawn_or_rejected = assignments.filter(completion_status__in=['Withdrawn', 'Rejected'])

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'review_request':
            assignment_id = request.POST.get('assignment_id')
            decision = request.POST.get('decision') # 'Approved' or 'Rejected'
            notes = request.POST.get('admin_response_notes', '').strip()

            target_assignment = get_object_or_404(VolunteerAssignment, assignment_id=assignment_id, activity=activity)

            vol_name = target_assignment.volunteer.user.get_full_name() or target_assignment.volunteer.user.username

            if decision == 'Approved':
                if activity.is_full() and target_assignment.completion_status not in ['Approved', 'Confirmed', 'Assigned']:
                    messages.error(request, "Cannot approve: this opportunity has reached its maximum volunteer capacity!")
                    return redirect('admin_activity_detail', activity_id=activity.activity_id)

                target_assignment.completion_status = 'Approved'
                target_assignment.admin_response_notes = notes
                target_assignment.save()
                notify_user(
                    recipient=target_assignment.volunteer.user,
                    title="Volunteer Activity Request Approved",
                    message=f"Your request to join '{activity.title}' has been approved.",
                    notification_type='Volunteer',
                    related_ref=f"ACT-{activity.activity_id}",
                    target_url=reverse('volunteer_dashboard'),
                )
                messages.success(request, f"Approved request from {vol_name}!")

            elif decision == 'Rejected':
                target_assignment.completion_status = 'Rejected'
                target_assignment.admin_response_notes = notes
                target_assignment.save()
                notify_user(
                    recipient=target_assignment.volunteer.user,
                    title="Volunteer Activity Request Rejected",
                    message=f"Your request to join '{activity.title}' was not approved.",
                    notification_type='Volunteer',
                    related_ref=f"ACT-{activity.activity_id}",
                    target_url=reverse('volunteer_dashboard'),
                )
                messages.warning(request, f"Rejected request from {vol_name}.")

            return redirect('admin_activity_detail', activity_id=activity.activity_id)

        elif action == 'record_attendance':
            assignment_id = request.POST.get('assignment_id')
            attendance_status = request.POST.get('attendance_status') # 'Completed' or 'Absent'
            target_assignment = get_object_or_404(VolunteerAssignment, assignment_id=assignment_id, activity=activity)

            if attendance_status in ['Completed', 'Absent']:
                target_assignment.completion_status = attendance_status
                target_assignment.save(update_fields=['completion_status'])
                notify_user(
                    recipient=target_assignment.volunteer.user,
                    title="Volunteer Attendance Recorded",
                    message=f"Your participation for '{activity.title}' has been marked as {attendance_status}.",
                    notification_type='Volunteer',
                    related_ref=f"ACT-{activity.activity_id}",
                    target_url=reverse('volunteer_dashboard'),
                )
                messages.success(request, f"Recorded attendance as '{attendance_status}' for {target_assignment.volunteer.user.username}.")

            return redirect('admin_activity_detail', activity_id=activity.activity_id)

        elif action == 'update_activity_status':
            new_status = request.POST.get('status')
            if new_status in ['Upcoming', 'In Progress', 'Completed', 'Cancelled']:
                old_act_status = activity.status
                activity.status = new_status
                activity.save(update_fields=['status'])
                if new_status != old_act_status:
                    assigned_vols = activity.assignments.filter(
                        completion_status__in=['Pending', 'Approved', 'Confirmed', 'Assigned']
                    ).select_related('volunteer__user')
                    act_title = "Volunteer Activity Cancelled" if new_status == 'Cancelled' else "Volunteer Activity Status Updated"
                    act_msg = (
                        f"The activity '{activity.title}' has been cancelled."
                        if new_status == 'Cancelled'
                        else f"The activity '{activity.title}' status is now '{new_status}'."
                    )
                    for assign in assigned_vols:
                        notify_user(
                            recipient=assign.volunteer.user,
                            title=act_title,
                            message=act_msg,
                            notification_type='Volunteer',
                            related_ref=f"ACT-{activity.activity_id}",
                            target_url=reverse('volunteer_dashboard'),
                        )
                messages.success(request, f"Opportunity status updated to '{new_status}'.")
                return redirect('admin_activity_detail', activity_id=activity.activity_id)

    return render(request, 'volunteers/admin_activity_detail.html', {
        'activity': activity,
        'pending_requests': pending_requests,
        'confirmed_volunteers': confirmed_volunteers,
        'completed_or_past': completed_or_past,
        'withdrawn_or_rejected': withdrawn_or_rejected,
    })


# ==============================================================================
# STAGE 9 - DONATIONS & ANIMAL SPONSORSHIP MANAGEMENT VIEWS
# ==============================================================================

@role_required(
    *NON_ADMIN_USER_ROLES,
    login_message="Please log in or create an account to make a donation.",
    denied_message="Administrators manage shelter donations through Admin Management and cannot submit personal donations."
)
def donate_view(request):
    """
    Authenticated non-admin user view for making monetary donations
    (Adopter, Pet Owner, Volunteer).
    - Anonymous/guest submissions are blocked.
    - Admins cannot submit personal donations.
    - Associates donation strictly with request.user and sets payment_status='Pending'.
    """
    initial_data = {
        'donor_name': request.user.get_full_name() or request.user.username
    }

    if request.method == 'POST':
        form = DonationForm(request.POST)
        if form.is_valid():
            donation = form.save(commit=False)
            donation.donor = request.user
            donation.payment_status = 'Pending'
            donation.save()

            notify_admins(
                title="New Monetary Donation",
                message=f"{donation.display_donor} submitted a ₹{donation.amount} donation ({donation.donation_reference}).",
                notification_type='Donation',
                related_ref=donation.donation_reference,
                target_url=reverse('admin_donation_edit', args=[donation.donation_id]),
            )

            messages.success(
                request,
                f"Thank you for your generosity! Your donation reference is {donation.donation_reference}. "
                "Your payment record is currently Pending verification by our shelter administration."
            )
            return redirect('donation_detail', donation_id=donation.donation_id)
    else:
        form = DonationForm(initial=initial_data)

    recent_donations = Donation.objects.filter(payment_status='Received').order_by('-donation_id')[:5]

    return render(request, 'donations/donate.html', {
        'form': form,
        'recent_donations': recent_donations,
    })


@role_required(
    *NON_ADMIN_USER_ROLES,
    login_message="Please log in or create an account to sponsor a shelter animal.",
    denied_message="Administrators manage sponsorships through Admin Management and cannot submit personal sponsorships."
)
def sponsor_browse_view(request):
    """
    Authenticated non-admin view to browse shelter animals eligible for sponsorship.
    Eligible animals are shelter pets not marked 'Adopted'.
    """
    species_filter = request.GET.get('species', '').strip()
    search_query = request.GET.get('q', '').strip()

    # Eligible shelter pets
    pets = Pet.objects.exclude(status='Adopted').prefetch_related('photos', 'sponsorships').order_by('pet_id')

    if species_filter:
        pets = pets.filter(species__iexact=species_filter)
    if search_query:
        pets = pets.filter(
            Q(name__icontains=search_query) |
            Q(breed__icontains=search_query) |
            Q(description__icontains=search_query)
        )

    distinct_species = Pet.objects.exclude(status='Adopted').values_list('species', flat=True).distinct()

    return render(request, 'donations/sponsor_browse.html', {
        'pets': pets,
        'species_filter': species_filter,
        'search_query': search_query,
        'distinct_species': distinct_species,
    })


@role_required(
    *NON_ADMIN_USER_ROLES,
    login_message="Please log in or create an account to sponsor a shelter animal.",
    denied_message="Administrators cannot submit pet sponsorships."
)
def sponsor_pet_view(request, pet_id):
    """
    Sponsor a specific shelter animal (Adopter, Pet Owner, Volunteer).
    - Validates pet eligibility (must not be 'Adopted').
    - Pre-populates sponsor name from logged-in user profile.
    - Creates Sponsorship with status='Active' and payment_status='Pending'.
    """
    pet = get_object_or_404(Pet, pet_id=pet_id)

    if pet.status == 'Adopted':
        messages.error(request, f"{pet.name} has already been happily adopted and is no longer in need of shelter sponsorship.")
        return redirect('sponsor_browse')

    initial_data = {
        'sponsor_name': request.user.get_full_name() or request.user.username,
        'amount': 30.00
    }

    if request.method == 'POST':
        form = SponsorshipForm(request.POST)
        if form.is_valid():
            sponsorship = form.save(commit=False)
            sponsorship.sponsor = request.user
            sponsorship.pet = pet
            sponsorship.payment_status = 'Pending'
            sponsorship.status = 'Active'
            sponsorship.save()

            notify_admins(
                title="New Pet Sponsorship",
                message=f"{sponsorship.display_sponsor} sponsored {pet.name} for ₹{sponsorship.amount} ({sponsorship.frequency}).",
                notification_type='Sponsorship',
                related_ref=sponsorship.sponsorship_reference,
                target_url=reverse('admin_sponsorship_edit', args=[sponsorship.sponsorship_id]),
            )

            messages.success(
                request,
                f"Heartfelt thanks! You are now sponsoring {pet.name}. Reference: {sponsorship.sponsorship_reference}. "
                "Your sponsorship payment is recorded as Pending verification."
            )
            return redirect('sponsorship_detail', sponsorship_id=sponsorship.sponsorship_id)
    else:
        form = SponsorshipForm(initial=initial_data)

    return render(request, 'donations/sponsor_form.html', {
        'pet': pet,
        'form': form,
    })


@role_required(
    *NON_ADMIN_USER_ROLES,
    login_message="Please log in to view your donations and sponsorships.",
    denied_message="Administrators manage donations and sponsorships through Admin Management."
)
def my_contributions_view(request):
    """
    Unified dashboard area displaying user's own donations and animal sponsorships.
    Users can only view their own contributions.
    """
    my_donations = Donation.objects.filter(donor=request.user).order_by('-donation_id')
    my_sponsorships = Sponsorship.objects.filter(sponsor=request.user).select_related('pet').prefetch_related('pet__photos').order_by('-sponsorship_id')

    total_donated = my_donations.filter(payment_status='Received').aggregate(total=Sum('amount'))['total'] or 0.00
    total_sponsored = my_sponsorships.filter(payment_status='Received').aggregate(total=Sum('amount'))['total'] or 0.00

    return render(request, 'donations/my_contributions.html', {
        'my_donations': my_donations,
        'my_sponsorships': my_sponsorships,
        'total_donated': total_donated,
        'total_sponsored': total_sponsored,
    })


@login_required_friendly("Please log in to view this donation receipt.")
def donation_detail_view(request, donation_id):
    """
    Receipt and detail page for a single donation.
    Ownership check: non-admin users can ONLY view their own donation.
    """
    donation = get_object_or_404(Donation, donation_id=donation_id)

    # Permission check: owner or admin
    is_admin = is_admin_user(request.user)
    if not is_admin and donation.donor != request.user:
        messages.warning(request, "You do not have permission to view another user's donation receipt.")
        return redirect('my_contributions')

    return render(request, 'donations/donation_receipt.html', {
        'donation': donation,
        'is_admin': is_admin,
    })


@login_required_friendly("Please log in to view this sponsorship record.")
def sponsorship_detail_view(request, sponsorship_id):
    """
    Receipt and detail page for an animal sponsorship.
    Ownership check: non-admin users can ONLY view their own sponsorship.
    """
    sponsorship = get_object_or_404(Sponsorship.objects.select_related('pet', 'sponsor'), sponsorship_id=sponsorship_id)

    is_admin = is_admin_user(request.user)
    if not is_admin and sponsorship.sponsor != request.user:
        messages.warning(request, "You do not have permission to view another user's sponsorship record.")
        return redirect('my_contributions')

    return render(request, 'donations/sponsorship_receipt.html', {
        'sponsorship': sponsorship,
        'is_admin': is_admin,
    })


# ------------------------------------------------------------------------------
# ADMIN CONTRIBUTION MANAGEMENT VIEWS
# ------------------------------------------------------------------------------

@role_required('Admin')
def admin_donation_list_view(request):
    """
    Admin management view: List all monetary donations across the platform.
    Supports filtering by payment status, purpose, and donor search.
    Computes confirmed received total, pending total, and counts.
    """
    status_filter = request.GET.get('status', '').strip()
    purpose_filter = request.GET.get('purpose', '').strip()
    search_query = request.GET.get('q', '').strip()

    donations = Donation.objects.select_related('donor', 'campaign').order_by('-donation_id')

    if status_filter:
        donations = donations.filter(payment_status=status_filter)
    if purpose_filter:
        donations = donations.filter(purpose__icontains=purpose_filter)
    if search_query:
        donations = donations.filter(
            Q(donation_reference__icontains=search_query) |
            Q(donor_name__icontains=search_query) |
            Q(donor__username__icontains=search_query) |
            Q(donor__first_name__icontains=search_query) |
            Q(donor__last_name__icontains=search_query) |
            Q(transaction_reference__icontains=search_query)
        )

    # Aggregates (Only Received payments count toward confirmed received total)
    total_received = Donation.objects.filter(payment_status='Received').aggregate(total=Sum('amount'))['total'] or 0.00
    total_pending = Donation.objects.filter(payment_status='Pending').aggregate(total=Sum('amount'))['total'] or 0.00
    total_failed = Donation.objects.filter(payment_status='Failed').aggregate(total=Sum('amount'))['total'] or 0.00
    total_count = Donation.objects.count()

    status_choices = Donation.PAYMENT_STATUS_CHOICES
    purpose_choices = PURPOSE_CHOICES

    return render(request, 'donations/admin_donation_list.html', {
        'donations': donations,
        'status_filter': status_filter,
        'purpose_filter': purpose_filter,
        'search_query': search_query,
        'total_received': total_received,
        'total_pending': total_pending,
        'total_failed': total_failed,
        'total_count': total_count,
        'status_choices': status_choices,
        'purpose_choices': purpose_choices,
    })


@role_required('Admin')
def admin_donation_edit_view(request, donation_id):
    """
    Admin view to verify and update a donation's payment status, reference and audit notes.
    """
    donation = get_object_or_404(Donation, donation_id=donation_id)

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'delete':
            ref = donation.donation_reference or f"#{donation.donation_id}"
            donation.delete()
            messages.success(request, f"Donation record {ref} was safely deleted.")
            return redirect('admin_donation_list')

        form = AdminDonationUpdateForm(request.POST, instance=donation)
        if form.is_valid():
            form.save()
            messages.success(request, f"Donation {donation.donation_reference} payment status updated to '{donation.payment_status}'.")
            return redirect('admin_donation_list')
    else:
        form = AdminDonationUpdateForm(instance=donation)

    return render(request, 'donations/admin_donation_form.html', {
        'donation': donation,
        'form': form,
    })


@role_required('Admin')
def admin_sponsorship_list_view(request):
    """
    Admin management view: List all animal sponsorships across the platform.
    Supports filtering by payment status, active status, and search.
    Computes confirmed received total and pending total.
    """
    status_filter = request.GET.get('status', '').strip()
    pay_status_filter = request.GET.get('payment_status', '').strip()
    search_query = request.GET.get('q', '').strip()

    sponsorships = Sponsorship.objects.select_related('sponsor', 'pet').prefetch_related('pet__photos').order_by('-sponsorship_id')

    if status_filter:
        sponsorships = sponsorships.filter(status=status_filter)
    if pay_status_filter:
        sponsorships = sponsorships.filter(payment_status=pay_status_filter)
    if search_query:
        sponsorships = sponsorships.filter(
            Q(sponsorship_reference__icontains=search_query) |
            Q(sponsor_name__icontains=search_query) |
            Q(sponsor__username__icontains=search_query) |
            Q(pet__name__icontains=search_query) |
            Q(transaction_reference__icontains=search_query)
        )

    # Aggregates (Only Received payments count towards confirmed total)
    total_received = Sponsorship.objects.filter(payment_status='Received').aggregate(total=Sum('amount'))['total'] or 0.00
    total_pending = Sponsorship.objects.filter(payment_status='Pending').aggregate(total=Sum('amount'))['total'] or 0.00
    total_count = Sponsorship.objects.count()

    status_choices = Sponsorship.STATUS_CHOICES
    pay_status_choices = Sponsorship.PAYMENT_STATUS_CHOICES

    return render(request, 'donations/admin_sponsorship_list.html', {
        'sponsorships': sponsorships,
        'status_filter': status_filter,
        'pay_status_filter': pay_status_filter,
        'search_query': search_query,
        'total_received': total_received,
        'total_pending': total_pending,
        'total_count': total_count,
        'status_choices': status_choices,
        'pay_status_choices': pay_status_choices,
    })


@role_required('Admin')
def admin_sponsorship_edit_view(request, sponsorship_id):
    """
    Admin view to verify and update a sponsorship's payment status, active status, and audit notes.
    """
    sponsorship = get_object_or_404(Sponsorship.objects.select_related('pet', 'sponsor'), sponsorship_id=sponsorship_id)

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'delete':
            ref = sponsorship.sponsorship_reference or f"#{sponsorship.sponsorship_id}"
            sponsorship.delete()
            messages.success(request, f"Sponsorship record {ref} was safely deleted.")
            return redirect('admin_sponsorship_list')

        form = AdminSponsorshipUpdateForm(request.POST, instance=sponsorship)
        if form.is_valid():
            form.save()
            messages.success(request, f"Sponsorship {sponsorship.sponsorship_reference} updated successfully.")
            return redirect('admin_sponsorship_list')
    else:
        form = AdminSponsorshipUpdateForm(instance=sponsorship)

    return render(request, 'donations/admin_sponsorship_form.html', {
        'sponsorship': sponsorship,
        'form': form,
    })


# ==============================================================================
# STAGE 10 - FINANCE & EXPENSE MANAGEMENT MODULE
# ==============================================================================
import csv
from django.http import HttpResponse
from decimal import Decimal
from django.utils import timezone


def _parse_period_dates(period, start_str=None, end_str=None):
    """
    Helper to calculate inclusive start_date and end_date for financial reporting.
    Returns (start_date, end_date, active_period_label, error_message).
    """
    today = datetime.date.today()
    start_date = None
    end_date = None
    label = "All Time"
    error = None

    if period == 'this_month':
        start_date = today.replace(day=1)
        # End of current month
        next_month = (start_date + datetime.timedelta(days=32)).replace(day=1)
        end_date = next_month - datetime.timedelta(days=1)
        label = "This Month"
    elif period == 'previous_month':
        first_of_this_month = today.replace(day=1)
        last_of_prev_month = first_of_this_month - datetime.timedelta(days=1)
        start_date = last_of_prev_month.replace(day=1)
        end_date = last_of_prev_month
        label = "Previous Month"
    elif period == 'this_year':
        start_date = today.replace(month=1, day=1)
        end_date = today.replace(month=12, day=31)
        label = "This Year"
    elif period == 'custom':
        label = "Custom Range"
        if start_str and end_str:
            try:
                start_date = datetime.datetime.strptime(start_str, "%Y-%m-%d").date()
                end_date = datetime.datetime.strptime(end_str, "%Y-%m-%d").date()
                if end_date < start_date:
                    error = "End date cannot be earlier than start date."
            except ValueError:
                error = "Invalid custom date format. Use YYYY-MM-DD."
        elif start_str:
            try:
                start_date = datetime.datetime.strptime(start_str, "%Y-%m-%d").date()
            except ValueError:
                error = "Invalid start date format."
        elif end_str:
            try:
                end_date = datetime.datetime.strptime(end_str, "%Y-%m-%d").date()
            except ValueError:
                error = "Invalid end date format."
    else:
        # Default All Time
        period = 'all'
        label = "All Time"

    return start_date, end_date, period, label, error


def _clean_csv_cell(val):
    """
    Sanitize text value to prevent CSV Formula Injection in spreadsheet software.
    """
    if val is None:
        return ""
    s = str(val)
    if s and s[0] in ('=', '+', '-', '@', '\t', '\r'):
        s = "'" + s
    return s


@role_required('Admin')
def finance_dashboard_view(request):
    """
    Admin-only Finance Dashboard providing overall shelter financial health,
    received income vs expenses, available balance, category distribution, and monthly breakdown.
    """
    period = request.GET.get('period', 'all')
    start_str = request.GET.get('start_date')
    end_str = request.GET.get('end_date')

    start_date, end_date, active_period, period_label, date_error = _parse_period_dates(period, start_str, end_str)

    # Base QuerySets (Only payment_status='Received' counts toward actual received income)
    donations_qs = Donation.objects.filter(payment_status='Received')
    sponsorships_qs = Sponsorship.objects.filter(payment_status='Received')
    adoptions_qs = AdoptionPayment.objects.filter(payment_status='Received')
    expenses_qs = ShelterExpense.objects.all()

    # Filtered QuerySets by selected period
    f_donations = donations_qs
    f_sponsorships = sponsorships_qs
    f_adoptions = adoptions_qs
    f_expenses = expenses_qs

    if start_date:
        f_donations = f_donations.filter(donation_date__gte=start_date)
        f_sponsorships = f_sponsorships.filter(sponsorship_date__gte=start_date)
        f_adoptions = f_adoptions.filter(payment_date__gte=start_date)
        f_expenses = f_expenses.filter(expense_date__gte=start_date)
    if end_date:
        f_donations = f_donations.filter(donation_date__lte=end_date)
        f_sponsorships = f_sponsorships.filter(sponsorship_date__lte=end_date)
        f_adoptions = f_adoptions.filter(payment_date__lte=end_date)
        f_expenses = f_expenses.filter(expense_date__lte=end_date)

    # Aggregates for the active reporting period
    period_donations = Decimal(str(f_donations.aggregate(t=Sum('amount'))['t'] or 0.00))
    period_sponsorships = Decimal(str(f_sponsorships.aggregate(t=Sum('amount'))['t'] or 0.00))
    period_adoptions = Decimal(str(f_adoptions.aggregate(t=Sum('amount'))['t'] or 0.00))
    period_income = period_donations + period_sponsorships + period_adoptions
    period_expenses = Decimal(str(f_expenses.aggregate(t=Sum('amount'))['t'] or 0.00))
    period_balance = period_income - period_expenses

    period_income_count = f_donations.count() + f_sponsorships.count() + f_adoptions.count()
    period_expenses_count = f_expenses.count()

    # All-Time Totals for reference
    all_donations = Decimal(str(donations_qs.aggregate(t=Sum('amount'))['t'] or 0.00))
    all_sponsorships = Decimal(str(sponsorships_qs.aggregate(t=Sum('amount'))['t'] or 0.00))
    all_adoptions = Decimal(str(adoptions_qs.aggregate(t=Sum('amount'))['t'] or 0.00))
    all_time_income = all_donations + all_sponsorships + all_adoptions
    all_time_expenses = Decimal(str(expenses_qs.aggregate(t=Sum('amount'))['t'] or 0.00))
    all_time_balance = all_time_income - all_time_expenses

    # Current month metrics
    today = datetime.date.today()
    cur_m_start = today.replace(day=1)
    cur_m_don = Decimal(str(donations_qs.filter(donation_date__gte=cur_m_start, donation_date__lte=today).aggregate(t=Sum('amount'))['t'] or 0.00))
    cur_m_spon = Decimal(str(sponsorships_qs.filter(sponsorship_date__gte=cur_m_start, sponsorship_date__lte=today).aggregate(t=Sum('amount'))['t'] or 0.00))
    cur_m_adopt = Decimal(str(adoptions_qs.filter(payment_date__gte=cur_m_start, payment_date__lte=today).aggregate(t=Sum('amount'))['t'] or 0.00))
    this_month_income = cur_m_don + cur_m_spon + cur_m_adopt
    this_month_expenses = Decimal(str(expenses_qs.filter(expense_date__gte=cur_m_start, expense_date__lte=today).aggregate(t=Sum('amount'))['t'] or 0.00))
    this_month_balance = this_month_income - this_month_expenses

    # Category breakdown for period
    category_summary = []
    cat_rows = f_expenses.values('category').annotate(
        total_amount=Sum('amount'),
        record_count=Count('expense_id')
    ).order_by('-total_amount')

    for r in cat_rows:
        amt = Decimal(str(r['total_amount'] or 0.00))
        pct = (amt / period_expenses * 100) if period_expenses > 0 else Decimal('0.00')
        category_summary.append({
            'category': r['category'],
            'total_amount': amt,
            'count': r['record_count'],
            'percentage': round(pct, 1)
        })

    # Recent 6 Months Trend (Income vs Expenses)
    months_trend = []
    for i in range(5, -1, -1):
        m_calc_date = (today.replace(day=1) - datetime.timedelta(days=i * 28)).replace(day=1)
        m_start = m_calc_date
        next_m = (m_start + datetime.timedelta(days=32)).replace(day=1)
        m_end = next_m - datetime.timedelta(days=1)
        m_label = m_start.strftime("%b %Y")

        m_inc = Decimal(str(donations_qs.filter(donation_date__gte=m_start, donation_date__lte=m_end).aggregate(t=Sum('amount'))['t'] or 0.00)) + \
                Decimal(str(sponsorships_qs.filter(sponsorship_date__gte=m_start, sponsorship_date__lte=m_end).aggregate(t=Sum('amount'))['t'] or 0.00)) + \
                Decimal(str(adoptions_qs.filter(payment_date__gte=m_start, payment_date__lte=m_end).aggregate(t=Sum('amount'))['t'] or 0.00))
        m_exp = Decimal(str(expenses_qs.filter(expense_date__gte=m_start, expense_date__lte=m_end).aggregate(t=Sum('amount'))['t'] or 0.00))
        m_bal = m_inc - m_exp

        months_trend.append({
            'month': m_label,
            'income': float(m_inc),
            'expenses': float(m_exp),
            'balance': float(m_bal),
        })

    # Recent activity feeds
    recent_expenses = expenses_qs.order_by('-expense_date', '-expense_id')[:5]

    return render(request, 'finance/dashboard.html', {
        'active_period': active_period,
        'period_label': period_label,
        'start_date_str': start_str or (start_date.strftime("%Y-%m-%d") if start_date else ""),
        'end_date_str': end_str or (end_date.strftime("%Y-%m-%d") if end_date else ""),
        'date_error': date_error,

        # Period KPIs
        'period_income': period_income,
        'period_expenses': period_expenses,
        'period_balance': period_balance,
        'period_donations': period_donations,
        'period_sponsorships': period_sponsorships,
        'period_adoptions': period_adoptions,
        'period_income_count': period_income_count,
        'period_expenses_count': period_expenses_count,

        # All-Time Reference
        'all_time_income': all_time_income,
        'all_time_expenses': all_time_expenses,
        'all_time_balance': all_time_balance,

        # This Month KPIs
        'this_month_income': this_month_income,
        'this_month_expenses': this_month_expenses,
        'this_month_balance': this_month_balance,

        'category_summary': category_summary,
        'months_trend': months_trend,
        'recent_expenses': recent_expenses,
    })


@role_required('Admin')
def expense_list_view(request):
    """
    Admin-only Manage Expenses page with search, category filtering, date filtering,
    sorting by date/amount, and summary totals.
    """
    category_filter = request.GET.get('category', '').strip()
    search_query = request.GET.get('q', '').strip()
    sort_by = request.GET.get('sort', '-expense_date')
    start_str = request.GET.get('start_date')
    end_str = request.GET.get('end_date')

    expenses = ShelterExpense.objects.select_related('shelter').all()

    if category_filter:
        expenses = expenses.filter(category=category_filter)

    if search_query:
        expenses = expenses.filter(
            Q(title__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(shelter__name__icontains=search_query)
        )

    if start_str:
        try:
            start_date = datetime.datetime.strptime(start_str, "%Y-%m-%d").date()
            expenses = expenses.filter(expense_date__gte=start_date)
        except ValueError:
            pass

    if end_str:
        try:
            end_date = datetime.datetime.strptime(end_str, "%Y-%m-%d").date()
            expenses = expenses.filter(expense_date__lte=end_date)
        except ValueError:
            pass

    # Sort options
    valid_sorts = {
        'date_desc': '-expense_date',
        'date_asc': 'expense_date',
        'amount_desc': '-amount',
        'amount_asc': 'amount',
    }
    order_field = valid_sorts.get(sort_by, '-expense_date')
    expenses = expenses.order_by(order_field, '-expense_id')

    # Aggregates for matching expenses
    total_amount = Decimal(str(expenses.aggregate(t=Sum('amount'))['t'] or 0.00))
    total_count = expenses.count()

    categories = [c[0] for c in ShelterExpense.CATEGORY_CHOICES[:8]]

    return render(request, 'finance/expense_list.html', {
        'expenses': expenses,
        'total_amount': total_amount,
        'total_count': total_count,
        'category_filter': category_filter,
        'search_query': search_query,
        'sort_by': sort_by,
        'start_date': start_str or '',
        'end_date': end_str or '',
        'categories': categories,
    })


@role_required('Admin')
def expense_create_view(request):
    """
    Admin-only page to record a new shelter operational expense.
    """
    if request.method == 'POST':
        form = ShelterExpenseForm(request.POST, request.FILES)
        if form.is_valid():
            expense = form.save()
            messages.success(request, f"Expense '{expense.title}' of ₹{expense.amount} recorded successfully.")
            return redirect('expense_list')
        else:
            messages.error(request, "Please correct the errors in the expense form.")
    else:
        # Preselect default shelter if one exists
        default_shelter = Shelter.objects.first()
        form = ShelterExpenseForm(initial={'expense_date': datetime.date.today(), 'shelter': default_shelter})

    return render(request, 'finance/expense_form.html', {
        'form': form,
        'is_edit': False,
    })


@role_required('Admin')
def expense_detail_view(request, expense_id):
    """
    Admin-only page to view comprehensive details of an individual recorded expense.
    """
    expense = get_object_or_404(ShelterExpense.objects.select_related('shelter'), expense_id=expense_id)
    return render(request, 'finance/expense_detail.html', {
        'expense': expense,
    })


@role_required('Admin')
def expense_edit_view(request, expense_id):
    """
    Admin-only page to modify an existing expense record.
    """
    expense = get_object_or_404(ShelterExpense, expense_id=expense_id)

    if request.method == 'POST':
        form = ShelterExpenseForm(request.POST, request.FILES, instance=expense)
        if form.is_valid():
            expense = form.save()
            messages.success(request, f"Expense #{expense.expense_id} ('{expense.title}') updated successfully.")
            return redirect('expense_detail', expense_id=expense.expense_id)
        else:
            messages.error(request, "Please correct the errors before saving.")
    else:
        form = ShelterExpenseForm(instance=expense)

    return render(request, 'finance/expense_form.html', {
        'form': form,
        'expense': expense,
        'is_edit': True,
    })


@role_required('Admin')
def expense_delete_view(request, expense_id):
    """
    Admin-only page to safely delete an expense record with confirmation.
    """
    expense = get_object_or_404(ShelterExpense, expense_id=expense_id)

    if request.method == 'POST':
        title = expense.title
        amt = expense.amount
        expense.delete()
        messages.success(request, f"Expense record '{title}' (₹{amt}) was successfully deleted.")
        return redirect('expense_list')

    return render(request, 'finance/expense_confirm_delete.html', {
        'expense': expense,
    })


@role_required('Admin')
def income_list_view(request):
    """
    Admin-only Income Records view integrating transactions across Donations,
    Animal Sponsorships, and Adoption Payments directly from original records.
    """
    source_filter = request.GET.get('source', '').strip()
    status_filter = request.GET.get('status', '').strip()
    search_query = request.GET.get('q', '').strip()
    start_str = request.GET.get('start_date')
    end_str = request.GET.get('end_date')

    # 1. Fetch Donations
    donations = Donation.objects.select_related('donor').all()
    if search_query:
        donations = donations.filter(
            Q(donation_reference__icontains=search_query) |
            Q(donor_name__icontains=search_query) |
            Q(donor__username__icontains=search_query) |
            Q(transaction_reference__icontains=search_query) |
            Q(purpose__icontains=search_query)
        )
    if status_filter:
        donations = donations.filter(payment_status=status_filter)
    if start_str:
        try:
            donations = donations.filter(donation_date__gte=datetime.datetime.strptime(start_str, "%Y-%m-%d").date())
        except ValueError:
            pass
    if end_str:
        try:
            donations = donations.filter(donation_date__lte=datetime.datetime.strptime(end_str, "%Y-%m-%d").date())
        except ValueError:
            pass

    # 2. Fetch Sponsorships
    sponsorships = Sponsorship.objects.select_related('sponsor', 'pet').all()
    if search_query:
        sponsorships = sponsorships.filter(
            Q(sponsorship_reference__icontains=search_query) |
            Q(sponsor_name__icontains=search_query) |
            Q(sponsor__username__icontains=search_query) |
            Q(pet__name__icontains=search_query) |
            Q(transaction_reference__icontains=search_query)
        )
    if status_filter:
        sponsorships = sponsorships.filter(payment_status=status_filter)
    if start_str:
        try:
            sponsorships = sponsorships.filter(sponsorship_date__gte=datetime.datetime.strptime(start_str, "%Y-%m-%d").date())
        except ValueError:
            pass
    if end_str:
        try:
            sponsorships = sponsorships.filter(sponsorship_date__lte=datetime.datetime.strptime(end_str, "%Y-%m-%d").date())
        except ValueError:
            pass

    # 3. Fetch Adoption Payments
    adoptions = AdoptionPayment.objects.select_related('application', 'application__adopter', 'application__pet').all()
    if search_query:
        adoptions = adoptions.filter(
            Q(transaction_reference__icontains=search_query) |
            Q(application__adopter__username__icontains=search_query) |
            Q(application__adopter__first_name__icontains=search_query) |
            Q(application__adopter__last_name__icontains=search_query) |
            Q(application__pet__name__icontains=search_query)
        )
    if status_filter:
        adoptions = adoptions.filter(payment_status=status_filter)
    if start_str:
        try:
            adoptions = adoptions.filter(payment_date__gte=datetime.datetime.strptime(start_str, "%Y-%m-%d").date())
        except ValueError:
            pass
    if end_str:
        try:
            adoptions = adoptions.filter(payment_date__lte=datetime.datetime.strptime(end_str, "%Y-%m-%d").date())
        except ValueError:
            pass

    # Unify records into normalized objects for display
    unified_records = []

    if source_filter in ('', 'Donation'):
        for don in donations:
            unified_records.append({
                'source': 'Donation',
                'reference': don.donation_reference or f"DON-{don.donation_id}",
                'contributor': don.display_donor,
                'related_pet': None,
                'amount': don.amount,
                'payment_method': don.payment_method,
                'payment_status': don.payment_status,
                'date': don.donation_date,
                'tx_ref': don.transaction_reference or '-',
                'view_url': f"/donations/{don.donation_id}/",
                'admin_url': f"/admin-manage/donations/{don.donation_id}/",
            })

    if source_filter in ('', 'Sponsorship'):
        for spon in sponsorships:
            unified_records.append({
                'source': 'Sponsorship',
                'reference': spon.sponsorship_reference or f"SPON-{spon.sponsorship_id}",
                'contributor': spon.display_sponsor,
                'related_pet': spon.pet.name if spon.pet else "General Care",
                'amount': spon.amount,
                'payment_method': spon.payment_method,
                'payment_status': spon.payment_status,
                'date': spon.sponsorship_date,
                'tx_ref': spon.transaction_reference or '-',
                'view_url': f"/sponsorships/{spon.sponsorship_id}/",
                'admin_url': f"/admin-manage/sponsorships/{spon.sponsorship_id}/",
            })

    if source_filter in ('', 'Adoption'):
        for adopt in adoptions:
            adopter_name = adopt.application.adopter.get_full_name() or adopt.application.adopter.username
            unified_records.append({
                'source': 'Adoption',
                'reference': f"ADOPT-PAY-{adopt.payment_id}",
                'contributor': adopter_name,
                'related_pet': adopt.application.pet.name if adopt.application.pet else "Pet",
                'amount': adopt.amount,
                'payment_method': adopt.payment_method,
                'payment_status': adopt.payment_status,
                'date': adopt.payment_date,
                'tx_ref': adopt.transaction_reference or '-',
                'view_url': f"/adoptions/{adopt.application.application_id}/",
                'admin_url': f"/admin-manage/adoptions/{adopt.application.application_id}/",
            })

    # Sort descending by date
    unified_records.sort(key=lambda x: x['date'], reverse=True)

    # Calculated metrics: ONLY 'Received' payments count toward confirmed received income
    confirmed_received = sum(Decimal(str(r['amount'])) for r in unified_records if r['payment_status'] == 'Received')
    pending_total = sum(Decimal(str(r['amount'])) for r in unified_records if r['payment_status'] == 'Pending')
    failed_total = sum(Decimal(str(r['amount'])) for r in unified_records if r['payment_status'] == 'Failed')

    return render(request, 'finance/income_list.html', {
        'records': unified_records,
        'source_filter': source_filter,
        'status_filter': status_filter,
        'search_query': search_query,
        'start_date': start_str or '',
        'end_date': end_str or '',
        'confirmed_received': confirmed_received,
        'pending_total': pending_total,
        'failed_total': failed_total,
        'total_count': len(unified_records),
    })


@role_required('Admin')
def financial_reports_view(request):
    """
    Admin-only comprehensive Financial Reports view with period filtering,
    category distribution, source breakdown, and monthly trends.
    """
    period = request.GET.get('period', 'all')
    start_str = request.GET.get('start_date')
    end_str = request.GET.get('end_date')

    start_date, end_date, active_period, period_label, date_error = _parse_period_dates(period, start_str, end_str)

    # Base querysets
    donations_qs = Donation.objects.filter(payment_status='Received')
    sponsorships_qs = Sponsorship.objects.filter(payment_status='Received')
    adoptions_qs = AdoptionPayment.objects.filter(payment_status='Received')
    expenses_qs = ShelterExpense.objects.all()

    # Apply period filters
    if start_date:
        donations_qs = donations_qs.filter(donation_date__gte=start_date)
        sponsorships_qs = sponsorships_qs.filter(sponsorship_date__gte=start_date)
        adoptions_qs = adoptions_qs.filter(payment_date__gte=start_date)
        expenses_qs = expenses_qs.filter(expense_date__gte=start_date)
    if end_date:
        donations_qs = donations_qs.filter(donation_date__lte=end_date)
        sponsorships_qs = sponsorships_qs.filter(sponsorship_date__lte=end_date)
        adoptions_qs = adoptions_qs.filter(payment_date__lte=end_date)
        expenses_qs = expenses_qs.filter(expense_date__lte=end_date)

    # Income Source Breakdown
    don_total = Decimal(str(donations_qs.aggregate(t=Sum('amount'))['t'] or 0.00))
    spon_total = Decimal(str(sponsorships_qs.aggregate(t=Sum('amount'))['t'] or 0.00))
    adopt_total = Decimal(str(adoptions_qs.aggregate(t=Sum('amount'))['t'] or 0.00))
    total_income = don_total + spon_total + adopt_total

    don_count = donations_qs.count()
    spon_count = sponsorships_qs.count()
    adopt_count = adoptions_qs.count()

    sources_summary = [
        {
            'source': 'Donations',
            'amount': don_total,
            'count': don_count,
            'percentage': round((don_total / total_income * 100) if total_income > 0 else Decimal('0.00'), 1)
        },
        {
            'source': 'Animal Sponsorships',
            'amount': spon_total,
            'count': spon_count,
            'percentage': round((spon_total / total_income * 100) if total_income > 0 else Decimal('0.00'), 1)
        },
        {
            'source': 'Adoption Care Contributions',
            'amount': adopt_total,
            'count': adopt_count,
            'percentage': round((adopt_total / total_income * 100) if total_income > 0 else Decimal('0.00'), 1)
        },
    ]

    # Category-wise Expense Report
    total_expenses = Decimal(str(expenses_qs.aggregate(t=Sum('amount'))['t'] or 0.00))
    expenses_count = expenses_qs.count()
    net_balance = total_income - total_expenses

    categories_summary = []
    cat_rows = expenses_qs.values('category').annotate(
        total_amount=Sum('amount'),
        record_count=Count('expense_id')
    ).order_by('-total_amount')

    for r in cat_rows:
        amt = Decimal(str(r['total_amount'] or 0.00))
        pct = (amt / total_expenses * 100) if total_expenses > 0 else Decimal('0.00')
        categories_summary.append({
            'category': r['category'],
            'amount': amt,
            'count': r['record_count'],
            'percentage': round(pct, 1),
        })

    # Monthly Trends (12 months overview)
    today = datetime.date.today()
    monthly_report = []
    for i in range(11, -1, -1):
        m_calc = (today.replace(day=1) - datetime.timedelta(days=i * 28)).replace(day=1)
        m_start = m_calc
        next_m = (m_start + datetime.timedelta(days=32)).replace(day=1)
        m_end = next_m - datetime.timedelta(days=1)

        m_inc = Decimal(str(Donation.objects.filter(payment_status='Received', donation_date__gte=m_start, donation_date__lte=m_end).aggregate(t=Sum('amount'))['t'] or 0.00)) + \
                Decimal(str(Sponsorship.objects.filter(payment_status='Received', sponsorship_date__gte=m_start, sponsorship_date__lte=m_end).aggregate(t=Sum('amount'))['t'] or 0.00)) + \
                Decimal(str(AdoptionPayment.objects.filter(payment_status='Received', payment_date__gte=m_start, payment_date__lte=m_end).aggregate(t=Sum('amount'))['t'] or 0.00))
        m_exp = Decimal(str(ShelterExpense.objects.filter(expense_date__gte=m_start, expense_date__lte=m_end).aggregate(t=Sum('amount'))['t'] or 0.00))
        m_bal = m_inc - m_exp

        monthly_report.append({
            'month': m_start.strftime("%B %Y"),
            'income': m_inc,
            'expenses': m_exp,
            'balance': m_bal,
        })

    return render(request, 'finance/reports.html', {
        'active_period': active_period,
        'period_label': period_label,
        'start_date_str': start_str or (start_date.strftime("%Y-%m-%d") if start_date else ""),
        'end_date_str': end_str or (end_date.strftime("%Y-%m-%d") if end_date else ""),
        'date_error': date_error,

        'total_income': total_income,
        'total_expenses': total_expenses,
        'net_balance': net_balance,
        'don_total': don_total,
        'spon_total': spon_total,
        'adopt_total': adopt_total,
        'expenses_count': expenses_count,

        'sources_summary': sources_summary,
        'categories_summary': categories_summary,
        'monthly_report': monthly_report,
    })


@role_required('Admin')
def export_expenses_csv(request):
    """
    Admin-only CSV export of shelter expense records with INR monetary columns.
    """
    category_filter = request.GET.get('category', '').strip()
    start_str = request.GET.get('start_date')
    end_str = request.GET.get('end_date')

    expenses = ShelterExpense.objects.select_related('shelter').all()
    if category_filter:
        expenses = expenses.filter(category=category_filter)
    if start_str:
        try:
            expenses = expenses.filter(expense_date__gte=datetime.datetime.strptime(start_str, "%Y-%m-%d").date())
        except ValueError:
            pass
    if end_str:
        try:
            expenses = expenses.filter(expense_date__lte=datetime.datetime.strptime(end_str, "%Y-%m-%d").date())
        except ValueError:
            pass

    expenses = expenses.order_by('-expense_date', '-expense_id')

    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="pawfect_home_expenses_{datetime.date.today()}.csv"'

    writer = csv.writer(response)
    writer.writerow(['Expense ID', 'Expense Title', 'Category', 'Amount (INR / ₹)', 'Expense Date', 'Shelter Facility', 'Description', 'Has Receipt Document'])

    for exp in expenses:
        writer.writerow([
            exp.expense_id,
            _clean_csv_cell(exp.title),
            _clean_csv_cell(exp.category),
            f"{exp.amount:.2f}",
            exp.expense_date.strftime("%Y-%m-%d"),
            _clean_csv_cell(exp.shelter.name),
            _clean_csv_cell(exp.description),
            "Yes" if exp.receipt_document else "No",
        ])

    return response


@role_required('Admin')
def export_income_csv(request):
    """
    Admin-only CSV export of unified income transaction records.
    """
    source_filter = request.GET.get('source', '').strip()
    status_filter = request.GET.get('status', '').strip()
    start_str = request.GET.get('start_date')
    end_str = request.GET.get('end_date')

    unified_records = []

    # Donations
    if source_filter in ('', 'Donation'):
        qs = Donation.objects.all()
        if status_filter:
            qs = qs.filter(payment_status=status_filter)
        if start_str:
            try:
                qs = qs.filter(donation_date__gte=datetime.datetime.strptime(start_str, "%Y-%m-%d").date())
            except ValueError:
                pass
        if end_str:
            try:
                qs = qs.filter(donation_date__lte=datetime.datetime.strptime(end_str, "%Y-%m-%d").date())
            except ValueError:
                pass
        for don in qs:
            unified_records.append({
                'source': 'Donation',
                'reference': don.donation_reference or f"DON-{don.donation_id}",
                'contributor': don.display_donor,
                'related_entity': don.purpose or "General Support",
                'amount': don.amount,
                'method': don.payment_method,
                'status': don.payment_status,
                'date': don.donation_date,
                'tx_ref': don.transaction_reference or "N/A",
            })

    # Sponsorships
    if source_filter in ('', 'Sponsorship'):
        qs = Sponsorship.objects.select_related('pet').all()
        if status_filter:
            qs = qs.filter(payment_status=status_filter)
        if start_str:
            try:
                qs = qs.filter(sponsorship_date__gte=datetime.datetime.strptime(start_str, "%Y-%m-%d").date())
            except ValueError:
                pass
        if end_str:
            try:
                qs = qs.filter(sponsorship_date__lte=datetime.datetime.strptime(end_str, "%Y-%m-%d").date())
            except ValueError:
                pass
        for spon in qs:
            unified_records.append({
                'source': 'Sponsorship',
                'reference': spon.sponsorship_reference or f"SPON-{spon.sponsorship_id}",
                'contributor': spon.display_sponsor,
                'related_entity': spon.pet.name if spon.pet else "General Care",
                'amount': spon.amount,
                'method': spon.payment_method,
                'status': spon.payment_status,
                'date': spon.sponsorship_date,
                'tx_ref': spon.transaction_reference or "N/A",
            })

    # Adoptions
    if source_filter in ('', 'Adoption'):
        qs = AdoptionPayment.objects.select_related('application', 'application__adopter', 'application__pet').all()
        if status_filter:
            qs = qs.filter(payment_status=status_filter)
        if start_str:
            try:
                qs = qs.filter(payment_date__gte=datetime.datetime.strptime(start_str, "%Y-%m-%d").date())
            except ValueError:
                pass
        if end_str:
            try:
                qs = qs.filter(payment_date__lte=datetime.datetime.strptime(end_str, "%Y-%m-%d").date())
            except ValueError:
                pass
        for adopt in qs:
            name = adopt.application.adopter.get_full_name() or adopt.application.adopter.username
            unified_records.append({
                'source': 'Adoption',
                'reference': f"ADOPT-PAY-{adopt.payment_id}",
                'contributor': name,
                'related_entity': adopt.application.pet.name if adopt.application.pet else "Pet Handover",
                'amount': adopt.amount,
                'method': adopt.payment_method,
                'status': adopt.payment_status,
                'date': adopt.payment_date,
                'tx_ref': adopt.transaction_reference or "N/A",
            })

    unified_records.sort(key=lambda x: x['date'], reverse=True)

    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="pawfect_home_income_{datetime.date.today()}.csv"'

    writer = csv.writer(response)
    writer.writerow(['Reference Code', 'Income Source', 'Contributor / Adopter', 'Purpose / Related Pet', 'Amount (INR / ₹)', 'Payment Method', 'Payment Status', 'Transaction Date', 'Payment Reference'])

    for r in unified_records:
        writer.writerow([
            r['reference'],
            r['source'],
            _clean_csv_cell(r['contributor']),
            _clean_csv_cell(r['related_entity']),
            f"{r['amount']:.2f}",
            r['method'],
            r['status'],
            r['date'].strftime("%Y-%m-%d"),
            _clean_csv_cell(r['tx_ref']),
        ])

    return response


@role_required('Admin')
def export_summary_csv(request):
    """
    Admin-only CSV export of Financial Summary Report.
    """
    period = request.GET.get('period', 'all')
    start_str = request.GET.get('start_date')
    end_str = request.GET.get('end_date')

    start_date, end_date, active_period, period_label, _ = _parse_period_dates(period, start_str, end_str)

    don_qs = Donation.objects.filter(payment_status='Received')
    spon_qs = Sponsorship.objects.filter(payment_status='Received')
    adopt_qs = AdoptionPayment.objects.filter(payment_status='Received')
    exp_qs = ShelterExpense.objects.all()

    if start_date:
        don_qs = don_qs.filter(donation_date__gte=start_date)
        spon_qs = spon_qs.filter(sponsorship_date__gte=start_date)
        adopt_qs = adopt_qs.filter(payment_date__gte=start_date)
        exp_qs = exp_qs.filter(expense_date__gte=start_date)
    if end_date:
        don_qs = don_qs.filter(donation_date__lte=end_date)
        spon_qs = spon_qs.filter(sponsorship_date__lte=end_date)
        adopt_qs = adopt_qs.filter(payment_date__lte=end_date)
        exp_qs = exp_qs.filter(expense_date__lte=end_date)

    don_total = Decimal(str(don_qs.aggregate(t=Sum('amount'))['t'] or 0.00))
    spon_total = Decimal(str(spon_qs.aggregate(t=Sum('amount'))['t'] or 0.00))
    adopt_total = Decimal(str(adopt_qs.aggregate(t=Sum('amount'))['t'] or 0.00))
    total_income = don_total + spon_total + adopt_total
    total_expenses = Decimal(str(exp_qs.aggregate(t=Sum('amount'))['t'] or 0.00))
    net_balance = total_income - total_expenses

    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="pawfect_home_financial_summary_{datetime.date.today()}.csv"'

    writer = csv.writer(response)
    writer.writerow(['Pawfect Home - Financial Summary Report'])
    writer.writerow(['Reporting Period', period_label])
    writer.writerow(['Generated On', datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")])
    writer.writerow([])
    writer.writerow(['Financial Metric', 'Amount (INR / ₹)'])
    writer.writerow(['Total Received Income', f"{total_income:.2f}"])
    writer.writerow(['  - Donations Received', f"{don_total:.2f}"])
    writer.writerow(['  - Sponsorship Payments Received', f"{spon_total:.2f}"])
    writer.writerow(['  - Adoption Payments Received', f"{adopt_total:.2f}"])
    writer.writerow(['Total Operational Expenses', f"{total_expenses:.2f}"])
    writer.writerow(['Net Available Balance', f"{net_balance:.2f}"])
    writer.writerow([])
    writer.writerow(['Category-wise Expenses (INR / ₹)'])
    writer.writerow(['Category', 'Amount (INR / ₹)', 'Transaction Count'])

    cat_rows = exp_qs.values('category').annotate(
        total_amount=Sum('amount'),
        cnt=Count('expense_id')
    ).order_by('-total_amount')

    for r in cat_rows:
        writer.writerow([
            _clean_csv_cell(r['category']),
            f"{Decimal(str(r['total_amount'] or 0.00)):.2f}",
            r['cnt']
        ])

    return response


# ==============================================================================
# STAGE 11 & 12 - ADOPTION FOLLOW-UP VIEWS
# ==============================================================================

@role_required('Admin')
def follow_up_list_view(request):
    """
    Admin-only Follow-up Management: lists all post-adoption follow-ups,
    supports status/date filtering, and displays upcoming/overdue metrics.
    """
    status_filter = request.GET.get('status', '').strip()
    search_query = request.GET.get('q', '').strip()
    date_filter = request.GET.get('date_filter', '').strip()

    follow_ups = FollowUp.objects.select_related('application', 'application__adopter', 'pet').all()

    today = datetime.date.today()

    if status_filter == 'Overdue':
        follow_ups = follow_ups.filter(status='Scheduled', followup_date__lt=today)
    elif status_filter:
        follow_ups = follow_ups.filter(status=status_filter)

    if date_filter == 'today':
        follow_ups = follow_ups.filter(followup_date=today)
    elif date_filter == 'upcoming':
        follow_ups = follow_ups.filter(followup_date__gte=today, status='Scheduled')

    if search_query:
        follow_ups = follow_ups.filter(
            Q(pet__name__icontains=search_query) |
            Q(application__adopter__username__icontains=search_query) |
            Q(application__adopter__first_name__icontains=search_query) |
            Q(application__adopter__last_name__icontains=search_query) |
            Q(notes__icontains=search_query)
        )

    follow_ups = follow_ups.order_by('followup_date', '-followup_id')

    # Summary metrics across all records
    all_followups = FollowUp.objects.all()
    total_count = all_followups.count()
    upcoming_count = all_followups.filter(status='Scheduled', followup_date__gte=today).count()
    due_today_count = all_followups.filter(status='Scheduled', followup_date=today).count()
    overdue_count = all_followups.filter(status='Scheduled', followup_date__lt=today).count()
    completed_count = all_followups.filter(status='Completed').count()

    return render(request, 'followups/follow_up_list.html', {
        'follow_ups': follow_ups,
        'total_count': total_count,
        'upcoming_count': upcoming_count,
        'due_today_count': due_today_count,
        'overdue_count': overdue_count,
        'completed_count': completed_count,
        'status_filter': status_filter,
        'search_query': search_query,
        'date_filter': date_filter,
    })


@role_required('Admin')
def follow_up_create_view(request):
    """
    Admin-only: schedule a post-adoption follow-up check for an approved/completed adoption.
    """
    initial_app_id = request.GET.get('application_id')
    initial_app = None
    if initial_app_id:
        initial_app = AdoptionApplication.objects.filter(pk=initial_app_id).first()

    if request.method == 'POST':
        form = FollowUpScheduleForm(request.POST)
        if form.is_valid():
            follow_up = form.save(commit=False)
            follow_up.pet = follow_up.application.pet
            follow_up.status = 'Scheduled'
            follow_up.save()

            # Trigger in-app notification to the adopter
            notify_user(
                recipient=follow_up.application.adopter,
                title="Post-Adoption Follow-up Scheduled",
                message=f"A follow-up check for {follow_up.pet.name} has been scheduled on {follow_up.followup_date.strftime('%b %d, %Y')}.",
                notification_type='FollowUp',
                related_ref=f"APP-{follow_up.application.application_id}",
                target_url="/my-followups/"
            )

            messages.success(request, f"Follow-up for {follow_up.pet.name} scheduled for {follow_up.followup_date.strftime('%b %d, %Y')}.")
            return redirect('admin_follow_up_list')
        else:
            messages.error(request, "Please correct the errors in the schedule form.")
    else:
        initial_data = {'followup_date': datetime.date.today() + datetime.timedelta(days=14)}
        if initial_app:
            initial_data['application'] = initial_app
        form = FollowUpScheduleForm(initial=initial_data)

    return render(request, 'followups/follow_up_form.html', {
        'form': form,
        'is_edit': False,
    })


@role_required('Admin')
def follow_up_detail_view(request, followup_id):
    """
    Admin-only: view details and update outcome/completion status of a follow-up.
    """
    follow_up = get_object_or_404(
        FollowUp.objects.select_related('application', 'application__adopter', 'pet'),
        followup_id=followup_id
    )

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'mark_completed':
            follow_up.status = 'Completed'
            follow_up.outcome = request.POST.get('outcome', follow_up.outcome or 'Successfully verified pet adjustment.')
            follow_up.save()

            # Notify adopter of completion
            notify_user(
                recipient=follow_up.application.adopter,
                title="Follow-up Completed",
                message=f"The post-adoption check for {follow_up.pet.name} has been officially marked as Completed.",
                notification_type='FollowUp',
                related_ref=f"APP-{follow_up.application.application_id}",
                target_url="/my-followups/"
            )

            messages.success(request, f"Follow-up #{follow_up.followup_id} marked as Completed.")
            return redirect('admin_follow_up_detail', followup_id=follow_up.followup_id)

        elif action == 'mark_cancelled':
            follow_up.status = 'Cancelled'
            follow_up.save()
            messages.info(request, f"Follow-up #{follow_up.followup_id} cancelled.")
            return redirect('admin_follow_up_list')

        form = FollowUpUpdateForm(request.POST, instance=follow_up)
        if form.is_valid():
            updated_f = form.save()

            # If rescheduled or updated, notify adopter
            notify_user(
                recipient=updated_f.application.adopter,
                title="Follow-up Status Updated",
                message=f"Post-adoption follow-up for {updated_f.pet.name} is now {updated_f.status} on {updated_f.followup_date.strftime('%b %d, %Y')}.",
                notification_type='FollowUp',
                related_ref=f"APP-{updated_f.application.application_id}",
                target_url="/my-followups/"
            )

            messages.success(request, "Follow-up record updated successfully.")
            return redirect('admin_follow_up_detail', followup_id=updated_f.followup_id)
    else:
        form = FollowUpUpdateForm(instance=follow_up)

    return render(request, 'followups/follow_up_detail.html', {
        'follow_up': follow_up,
        'form': form,
    })


@role_required(
    *NON_ADMIN_USER_ROLES,
    login_message="Please log in to view your post-adoption follow-ups.",
    denied_message="Administrators manage follow-ups through Admin Follow-up Management."
)
def adopter_follow_up_view(request):
    """
    Adopter / Pet Parent view: displays only follow-ups linked to their own adopted pets.
    Strictly IDOR protected by filtering application__adopter=request.user.
    """
    my_followups = FollowUp.objects.filter(
        application__adopter=request.user
    ).select_related('pet', 'application').order_by('followup_date', '-followup_id')

    return render(request, 'followups/adopter_follow_ups.html', {
        'my_followups': my_followups,
    })


# ==============================================================================
# STAGE 11 & 12 - IN-APP NOTIFICATION VIEWS
# ==============================================================================

@login_required_friendly("Please log in to view your notifications.")
def notification_center_view(request):
    """
    User-facing Notification Centre: view personal notifications, filter read/unread,
    mark individual or all notifications as read.
    """
    filter_status = request.GET.get('status', 'all')
    user_notifications = Notification.objects.filter(recipient=request.user)

    if filter_status == 'unread':
        notifications = user_notifications.filter(is_read=False)
    else:
        notifications = user_notifications

    unread_count = user_notifications.filter(is_read=False).count()

    return render(request, 'notifications/notification_list.html', {
        'notifications': notifications,
        'unread_count': unread_count,
        'filter_status': filter_status,
    })


@login_required_friendly("Please log in to manage your notifications.")
def notification_mark_read_view(request, notification_id):
    """
    Marks a single notification as read and optionally redirects to its destination URL.
    """
    notification = get_object_or_404(Notification, notification_id=notification_id, recipient=request.user)
    notification.is_read = True
    notification.save()

    if request.method == 'POST' or request.GET.get('redirect') != 'target':
        return redirect('notification_center')

    # If clicked with redirect intent, send user to destination route safely
    if notification.target_url and notification.target_url.startswith('/'):
        return redirect(notification.target_url)
    return redirect('notification_center')


@login_required_friendly("Please log in to manage your notifications.")
def notification_mark_all_read_view(request):
    """
    Marks all notifications for the current user as read.
    """
    if request.method == 'POST':
        Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
        messages.success(request, "All notifications marked as read.")
    return redirect('notification_center')


# ==============================================================================
# STAGE 12 - COMPLETE ADMIN DASHBOARD & ADVANCED REPORTING
# ==============================================================================

@role_required('Admin')
def admin_dashboard(request):
    """
    Comprehensive Admin Operational & Financial Dashboard.
    Integrates Pet Management, Rescue/Surrender Intake, Adoptions, Volunteers,
    Stage 9 Contributions, Stage 10 Finance, and Stage 11 Follow-ups.
    """
    today = datetime.date.today()

    # A. Pet Statistics
    pet_total = Pet.objects.count()
    pet_in_care = Pet.objects.filter(status='In care').count()
    pet_available = Pet.objects.filter(status='Available for adoption').count()
    pet_pending = Pet.objects.filter(status='Adoption pending').count()
    pet_adopted = Pet.objects.filter(status='Adopted').count()
    pet_treatment = Pet.objects.filter(status='Under treatment').count()

    # B. Intake Statistics
    surrender_total = SurrenderRequest.objects.count()
    surrender_pending = SurrenderRequest.objects.filter(status='Submitted').count()
    surrender_approved = SurrenderRequest.objects.filter(status='Approved').count()
    surrender_admitted = Pet.objects.filter(intake_source='Surrender').count()

    rescue_total = RescueReport.objects.count()
    rescue_pending = RescueReport.objects.filter(status__in=['Submitted', 'Under review']).count()
    rescue_rescued = RescueReport.objects.filter(status='Rescued').count()
    rescue_admitted = Pet.objects.filter(intake_source='Rescue').count()
    rescue_awaiting_intake = rescue_rescued - rescue_admitted if rescue_rescued > rescue_admitted else 0

    # C. Adoption Statistics
    adopt_total = AdoptionApplication.objects.count()
    adopt_submitted = AdoptionApplication.objects.filter(status='Submitted').count()
    adopt_under_review = AdoptionApplication.objects.filter(status='Under review').count()
    adopt_approved = AdoptionApplication.objects.filter(status='Approved').count()
    adopt_rejected = AdoptionApplication.objects.filter(status='Rejected').count()
    adopt_completed = AdoptionApplication.objects.filter(status='Completed').count()

    # D. Volunteer Statistics
    vol_total = Volunteer.objects.count()
    vol_active = Volunteer.objects.filter(status='Active').count()
    vol_pending = Volunteer.objects.filter(status='Pending').count()
    activity_total = VolunteerActivity.objects.count()
    activity_upcoming = VolunteerActivity.objects.filter(status='Upcoming').count()
    activity_completed = VolunteerActivity.objects.filter(status='Completed').count()
    participation_pending = VolunteerAssignment.objects.filter(completion_status='Pending').count()

    # E. Donations & Sponsorship Statistics
    don_received_total = Decimal(str(Donation.objects.filter(payment_status='Received').aggregate(t=Sum('amount'))['t'] or 0.00))
    don_pending_total = Decimal(str(Donation.objects.filter(payment_status='Pending').aggregate(t=Sum('amount'))['t'] or 0.00))
    spon_received_total = Decimal(str(Sponsorship.objects.filter(payment_status='Received').aggregate(t=Sum('amount'))['t'] or 0.00))
    spon_pending_total = Decimal(str(Sponsorship.objects.filter(payment_status='Pending').aggregate(t=Sum('amount'))['t'] or 0.00))
    spon_active_count = Sponsorship.objects.filter(status='Active', payment_status='Received').count()

    # F. Financial Summary (INR / ₹) - strictly using Stage 10 rules
    adopt_fee_received = Decimal(str(AdoptionPayment.objects.filter(payment_status='Received').aggregate(t=Sum('amount'))['t'] or 0.00))
    total_received_income = don_received_total + spon_received_total + adopt_fee_received
    total_expenses = Decimal(str(ShelterExpense.objects.aggregate(t=Sum('amount'))['t'] or 0.00))
    available_balance = total_received_income - total_expenses

    # G. Follow-up Statistics
    all_followups = FollowUp.objects.all()
    followup_total = all_followups.count()
    followup_upcoming = all_followups.filter(status='Scheduled', followup_date__gte=today).count()
    followup_due_today = all_followups.filter(status='Scheduled', followup_date=today).count()
    followup_overdue = all_followups.filter(status='Scheduled', followup_date__lt=today).count()
    followup_completed = all_followups.filter(status='Completed').count()

    # H. Pending Administrative Action Items Checklist
    pending_actions = []
    if adopt_submitted > 0:
        pending_actions.append({'title': f"{adopt_submitted} New Adoption Application(s) awaiting review", 'url': '/admin-manage/adoptions/?status=Submitted', 'type': 'alert'})
    if surrender_pending > 0:
        pending_actions.append({'title': f"{surrender_pending} Pet Surrender Request(s) awaiting review", 'url': '/admin-manage/intake/', 'type': 'warning'})
    if rescue_pending > 0:
        pending_actions.append({'title': f"{rescue_pending} Rescue Report(s) require dispatch action", 'url': '/admin-manage/intake/', 'type': 'danger'})
    if vol_pending > 0:
        pending_actions.append({'title': f"{vol_pending} Volunteer Registration(s) pending approval", 'url': '/admin-manage/volunteers/?status=Pending', 'type': 'info'})
    if participation_pending > 0:
        pending_actions.append({'title': f"{participation_pending} Volunteer Activity Join Request(s) awaiting decision", 'url': '/admin-manage/activities/', 'type': 'info'})
    if followup_overdue > 0:
        pending_actions.append({'title': f"{followup_overdue} Post-Adoption Follow-Up(s) Overdue!", 'url': '/admin-manage/follow-ups/?status=Overdue', 'type': 'danger'})
    elif followup_due_today > 0:
        pending_actions.append({'title': f"{followup_due_today} Follow-Up(s) due today", 'url': '/admin-manage/follow-ups/?date_filter=today', 'type': 'warning'})
    pending_don_cnt = Donation.objects.filter(payment_status='Pending').count()
    if pending_don_cnt > 0:
        pending_actions.append({'title': f"{pending_don_cnt} Donation payment(s) awaiting verification", 'url': '/admin-manage/donations/?status=Pending', 'type': 'info'})

    # I. Recent Activity Feeds
    recent_pets = Pet.objects.order_by('-pet_id')[:5]
    recent_applications = AdoptionApplication.objects.select_related('adopter', 'pet').order_by('-application_id')[:5]
    recent_rescues = RescueReport.objects.order_by('-report_id')[:5]
    recent_surrenders = SurrenderRequest.objects.order_by('-request_id')[:5]
    recent_followups = FollowUp.objects.select_related('pet', 'application__adopter').order_by('-followup_id')[:5]

    return render(request, 'dashboard/admin_dashboard.html', {
        # A. Pets
        'pet_total': pet_total,
        'pet_in_care': pet_in_care,
        'pet_available': pet_available,
        'pet_pending': pet_pending,
        'pet_adopted': pet_adopted,
        'pet_treatment': pet_treatment,

        # B. Intake
        'surrender_total': surrender_total,
        'surrender_pending': surrender_pending,
        'surrender_approved': surrender_approved,
        'surrender_admitted': surrender_admitted,
        'rescue_total': rescue_total,
        'rescue_pending': rescue_pending,
        'rescue_rescued': rescue_rescued,
        'rescue_awaiting_intake': rescue_awaiting_intake,

        # C. Adoptions
        'adopt_total': adopt_total,
        'adopt_submitted': adopt_submitted,
        'adopt_under_review': adopt_under_review,
        'adopt_approved': adopt_approved,
        'adopt_rejected': adopt_rejected,
        'adopt_completed': adopt_completed,

        # D. Volunteers
        'vol_total': vol_total,
        'vol_active': vol_active,
        'vol_pending': vol_pending,
        'activity_total': activity_total,
        'activity_upcoming': activity_upcoming,
        'activity_completed': activity_completed,
        'participation_pending': participation_pending,

        # E. Contributions
        'don_received_total': don_received_total,
        'don_pending_total': don_pending_total,
        'spon_received_total': spon_received_total,
        'spon_pending_total': spon_pending_total,
        'spon_active_count': spon_active_count,

        # F. Financials (₹ / INR)
        'total_received_income': total_received_income,
        'total_expenses': total_expenses,
        'available_balance': available_balance,
        'adopt_fee_received': adopt_fee_received,

        # G. Follow-ups
        'followup_total': followup_total,
        'followup_upcoming': followup_upcoming,
        'followup_due_today': followup_due_today,
        'followup_overdue': followup_overdue,
        'followup_completed': followup_completed,

        # H & I. Actions & Feeds
        'pending_actions': pending_actions,
        'recent_pets': recent_pets,
        'recent_applications': recent_applications,
        'recent_rescues': recent_rescues,
        'recent_surrenders': recent_surrenders,
        'recent_followups': recent_followups,
    })


@role_required('Admin')
def admin_reports_analytics_view(request):
    """
    Centralized Admin Reports & Visual Analytics hub providing breakdown
    across Pets, Adoptions, Rescue/Surrender, Volunteers, Follow-ups, and Financials.
    """
    period = request.GET.get('period', 'all')
    start_str = request.GET.get('start_date')
    end_str = request.GET.get('end_date')

    start_date, end_date, active_period, period_label, date_error = _parse_period_dates(period, start_str, end_str)

    # 1. Pets distribution
    pets_qs = Pet.objects.all()
    if start_date:
        pets_qs = pets_qs.filter(intake_date__gte=start_date)
    if end_date:
        pets_qs = pets_qs.filter(intake_date__lte=end_date)

    species_breakdown = list(pets_qs.values('species').annotate(count=Count('pet_id')).order_by('-count'))
    status_breakdown = list(pets_qs.values('status').annotate(count=Count('pet_id')).order_by('-count'))

    # 2. Adoption applications
    apps_qs = AdoptionApplication.objects.all()
    if start_date:
        apps_qs = apps_qs.filter(application_date__gte=start_date)
    if end_date:
        apps_qs = apps_qs.filter(application_date__lte=end_date)
    adoption_status_breakdown = list(apps_qs.values('status').annotate(count=Count('application_id')).order_by('-count'))

    # 3. Rescue & Surrender
    rescues_qs = RescueReport.objects.all()
    surrenders_qs = SurrenderRequest.objects.all()
    if start_date:
        rescues_qs = rescues_qs.filter(report_date__gte=start_date)
        surrenders_qs = surrenders_qs.filter(request_date__gte=start_date)
    if end_date:
        rescues_qs = rescues_qs.filter(report_date__lte=end_date)
        surrenders_qs = surrenders_qs.filter(request_date__lte=end_date)

    rescue_status_breakdown = list(rescues_qs.values('status').annotate(count=Count('report_id')).order_by('-count'))
    surrender_status_breakdown = list(surrenders_qs.values('status').annotate(count=Count('request_id')).order_by('-count'))

    # 4. Volunteer Metrics
    vol_status_breakdown = list(Volunteer.objects.values('status').annotate(count=Count('volunteer_id')).order_by('-count'))

    # 5. Follow-up completion rates
    followups_qs = FollowUp.objects.all()
    if start_date:
        followups_qs = followups_qs.filter(followup_date__gte=start_date)
    if end_date:
        followups_qs = followups_qs.filter(followup_date__lte=end_date)
    followup_status_breakdown = list(followups_qs.values('status').annotate(count=Count('followup_id')).order_by('-count'))

    # 6. Financial Overview (INR)
    don_rec = Decimal(str(Donation.objects.filter(payment_status='Received').aggregate(t=Sum('amount'))['t'] or 0.00))
    spon_rec = Decimal(str(Sponsorship.objects.filter(payment_status='Received').aggregate(t=Sum('amount'))['t'] or 0.00))
    adopt_rec = Decimal(str(AdoptionPayment.objects.filter(payment_status='Received').aggregate(t=Sum('amount'))['t'] or 0.00))
    total_inc = don_rec + spon_rec + adopt_rec
    total_exp = Decimal(str(ShelterExpense.objects.aggregate(t=Sum('amount'))['t'] or 0.00))
    net_bal = total_inc - total_exp

    return render(request, 'reports/admin_reports.html', {
        'active_period': active_period,
        'period_label': period_label,
        'start_date_str': start_str or '',
        'end_date_str': end_str or '',
        'date_error': date_error,

        'species_breakdown': species_breakdown,
        'status_breakdown': status_breakdown,
        'adoption_status_breakdown': adoption_status_breakdown,
        'rescue_status_breakdown': rescue_status_breakdown,
        'surrender_status_breakdown': surrender_status_breakdown,
        'vol_status_breakdown': vol_status_breakdown,
        'followup_status_breakdown': followup_status_breakdown,

        'total_income': total_inc,
        'total_expenses': total_exp,
        'net_balance': net_bal,
        'don_received': don_rec,
        'spon_received': spon_rec,
        'adopt_received': adopt_rec,
    })


