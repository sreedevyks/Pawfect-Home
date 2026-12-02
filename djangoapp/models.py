from django.db import models
from django.db.models import Q, CheckConstraint
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.core.exceptions import ValidationError
from django.utils import timezone
import datetime

# ==============================================================================
# PAWFECT HOME - CORE DATABASE MODELS (PART 1)
# Models: UserProfile, Shelter, SurrenderRequest, RescueReport, Pet, PetPhoto, PetHealth
# ==============================================================================


class UserProfile(models.Model):

    ROLE_CHOICES = [
        ('Admin', 'Admin'),
        ('Adopter', 'Adopter'),
        ('Pet Owner', 'Pet Owner'),
        ('Volunteer', 'Volunteer'),
    ]

    profile_id = models.AutoField(primary_key=True)
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profile'
    )
    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='Adopter'
    )
    phone = models.CharField(max_length=20, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    profile_photo = models.ImageField(
        upload_to='profiles/',
        blank=True,
        null=True
    )

    def __str__(self):
        return f"{self.user.username}'s Profile"



class Shelter(models.Model):
    """
    Stores details of the shelter facility (name, address, contact, and animal capacity).
    """
    shelter_id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=150)
    address = models.TextField()
    contact = models.CharField(max_length=50)
    capacity = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text="Maximum number of animals the shelter can house."
    )

    class Meta:
        constraints = [
            CheckConstraint(
                condition=Q(capacity__gte=1),
                name='shelter_capacity_gte_1'
            )
        ]

    def __str__(self):
        return self.name


class SurrenderRequest(models.Model):
    """
    Stores requests submitted by pet owners who can no longer care for their pets.
    Admin reviews the request. If accepted, intake is confirmed and a Pet record is created.
    """
    STATUS_CHOICES = [
        ('Submitted', 'Submitted'),
        ('Under review', 'Under review'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
        ('Intake completed', 'Intake completed'),
    ]

    request_id = models.AutoField(primary_key=True)
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='surrender_requests')
    pet_name = models.CharField(max_length=100)
    species = models.CharField(max_length=50, help_text="e.g. Dog, Cat, Rabbit")
    reason = models.TextField(help_text="Reason for surrendering the pet")
    medical_details = models.TextField(blank=True, null=True, help_text="Known medical history, vaccinations, etc.")
    request_date = models.DateField(auto_now_add=True)
    status = models.CharField(max_length=25, choices=STATUS_CHOICES, default='Submitted')

    def __str__(self):
        return f"Surrender #{self.request_id} - {self.pet_name} ({self.status})"


class SurrenderHealthDocument(models.Model):
    """
    Stores vaccination certificates, veterinary health certificates, and other
    health documents uploaded by a Pet Owner when submitting a SurrenderRequest.
    Kept separate from official PetHealthDocument records until Admin reviews and admits the pet.
    """
    DOC_TYPE_CHOICES = [
        ('Vaccination Certificate', 'Vaccination Certificate'),
        ('Veterinary Health Certificate', 'Veterinary Health Certificate'),
        ('Other Health Document', 'Other Health Document'),
    ]

    document_id = models.AutoField(primary_key=True)
    surrender_request = models.ForeignKey(
        SurrenderRequest,
        on_delete=models.CASCADE,
        related_name='health_documents'
    )
    document_type = models.CharField(max_length=50, choices=DOC_TYPE_CHOICES, default='Vaccination Certificate')
    file = models.FileField(upload_to='surrenders/certificates/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.document_type} for Surrender #{self.surrender_request_id}"


class RescueReport(models.Model):
    """
    Stores reports about stray, abandoned, or injured animals reported by users or the public.
    """
    STATUS_CHOICES = [
        ('Submitted', 'Submitted'),
        ('Under review', 'Under review'),
        ('Rescue arranged', 'Rescue arranged'),
        ('Rescued', 'Rescued'),
        ('Closed', 'Closed'),
    ]

    report_id = models.AutoField(primary_key=True)
    reported_by = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='rescue_reports',
        help_text="User who submitted the report (optional for guest reports)"
    )
    species = models.CharField(max_length=50, help_text="e.g. Dog, Cat, Bird")
    description = models.TextField(help_text="Animal condition, visible injuries, behavior, etc.")
    location = models.CharField(max_length=255, help_text="Location where animal was spotted")
    report_date = models.DateField(auto_now_add=True)
    status = models.CharField(max_length=25, choices=STATUS_CHOICES, default='Submitted')

    def __str__(self):
        return f"Rescue #{self.report_id} - {self.species} at {self.location[:20]} ({self.status})"


class Pet(models.Model):
    """
    Represents an animal officially in the custody of the shelter.
    IMPORTANT BUSINESS RULE:
    A Pet record is created ONLY AFTER physical intake is confirmed by the shelter.
    Each pet originates from either a SurrenderRequest OR a RescueReport.
    """
    STATUS_CHOICES = [
        ('In care', 'In care'),
        ('Under treatment', 'Under treatment'),
        ('Available for adoption', 'Available for adoption'),
        ('Adoption pending', 'Adoption pending'),
        ('Adopted', 'Adopted'),
    ]

    INTAKE_SOURCE_CHOICES = [
        ('Surrender', 'Surrender'),
        ('Rescue', 'Rescue'),
    ]

    GENDER_CHOICES = [
        ('Male', 'Male'),
        ('Female', 'Female'),
        ('Unknown', 'Unknown'),
    ]

    pet_id = models.AutoField(primary_key=True)
    shelter = models.ForeignKey(Shelter, on_delete=models.PROTECT, related_name='pets')
    surrender_request = models.OneToOneField(
        SurrenderRequest,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='admitted_pet',
        help_text="Linked surrender request if intake source was Surrender"
    )
    rescue_report = models.OneToOneField(
        RescueReport,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='admitted_pet',
        help_text="Linked rescue report if intake source was Rescue"
    )
    name = models.CharField(max_length=100)
    species = models.CharField(max_length=50)
    breed = models.CharField(max_length=100, blank=True, null=True, default='Mixed / Unknown')
    age = models.DecimalField(
        max_digits=4, 
        decimal_places=1, 
        validators=[MinValueValidator(0.0)],
        help_text="Age in years (e.g. 0.5 for 6 months, 2.0 for 2 years)"
    )
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, default='Unknown')
    description = models.TextField(blank=True, null=True)
    intake_source = models.CharField(max_length=20, choices=INTAKE_SOURCE_CHOICES)
    intake_date = models.DateField(help_text="Date officially admitted into shelter custody")
    adoption_fee = models.DecimalField(
        max_digits=8, 
        decimal_places=2, 
        default=0.00,
        validators=[MinValueValidator(0.00)],
        help_text="Adoption/care contribution fee based on care costs"
    )
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='In care')

    class Meta:
        constraints = [
            CheckConstraint(
                condition=Q(age__gte=0),
                name='pet_age_gte_0'
            ),
            CheckConstraint(
                condition=Q(adoption_fee__gte=0),
                name='pet_adoption_fee_gte_0'
            ),
            CheckConstraint(
                condition=(
                    (Q(intake_source='Surrender') & Q(surrender_request__isnull=False) & Q(rescue_report__isnull=True)) |
                    (Q(intake_source='Rescue') & Q(rescue_report__isnull=False) & Q(surrender_request__isnull=True))
                ),
                name='pet_intake_source_exact_match'
            ),
        ]

    @property
    def primary_photo(self):
        """Returns the primary (first) PetPhoto instance, or None if no photos uploaded."""
        return self.photos.first()

    @property
    def primary_photo_url(self):
        """Returns the URL of the primary PetPhoto image if it exists and has an image, else None."""
        first_photo = self.photos.first()
        if first_photo and first_photo.image:
            return first_photo.image.url
        return None

    def __str__(self):
        return f"{self.name} ({self.species}, {self.status})"


class PetPhoto(models.Model):
    """
    Stores photographs for a pet. One pet can have multiple photos.
    """
    photo_id = models.AutoField(primary_key=True)
    pet = models.ForeignKey(Pet, on_delete=models.CASCADE, related_name='photos')
    image = models.ImageField(upload_to='pets/')
    caption = models.CharField(max_length=255, blank=True, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Photo #{self.photo_id} of {self.pet.name}"


class PetHealth(models.Model):
    """
    Maintains medical and healthcare history for an animal (vaccinations, treatments, surgeries, check-ups).
    One pet can have many health records.
    """
    RECORD_TYPE_CHOICES = [
        ('Vaccination', 'Vaccination'),
        ('Treatment', 'Treatment'),
        ('Check-up', 'Check-up'),
        ('Surgery', 'Surgery'),
        ('Deworming', 'Deworming'),
        ('Other', 'Other'),
    ]

    health_id = models.AutoField(primary_key=True)
    pet = models.ForeignKey(Pet, on_delete=models.CASCADE, related_name='health_records')
    record_type = models.CharField(max_length=30, choices=RECORD_TYPE_CHOICES)
    description = models.TextField(help_text="Details of diagnosis, medication, vaccine administered, etc.")
    treatment_date = models.DateField()
    next_checkup_date = models.DateField(blank=True, null=True, help_text="Scheduled follow-up or booster date")

    def __str__(self):
        return f"{self.record_type} for {self.pet.name} on {self.treatment_date}"


class PetHealthDocument(models.Model):
    """
    Stores verified vaccination certificates, veterinary health certificates, and other
    medical documents attached to an official Pet record by Admin.
    """
    DOC_TYPE_CHOICES = [
        ('Vaccination Certificate', 'Vaccination Certificate'),
        ('Veterinary Health Certificate', 'Veterinary Health Certificate'),
        ('Other Medical Document', 'Other Medical Document'),
    ]

    document_id = models.AutoField(primary_key=True)
    pet = models.ForeignKey(
        Pet,
        on_delete=models.CASCADE,
        related_name='health_documents'
    )
    health_record = models.ForeignKey(
        PetHealth,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='documents'
    )
    document_type = models.CharField(max_length=50, choices=DOC_TYPE_CHOICES, default='Vaccination Certificate')
    title = models.CharField(max_length=150, blank=True, null=True)
    file = models.FileField(upload_to='pets/certificates/')
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.document_type} for {self.pet.name}"


# ==============================================================================
# PAWFECT HOME - DATABASE MODELS (PART 2)
# Models: AdoptionApplication, Favourite, Volunteer, VolunteerActivity,
#         VolunteerAssignment, Donation, Sponsorship, AdoptionPayment,
#         ShelterExpense, FollowUp, FundraisingCampaign
# ==============================================================================

class AdoptionApplication(models.Model):
    """
    Stores adoption applications submitted by potential adopters (Django User) for a specific Pet.
    """
    STATUS_CHOICES = [
        ('Submitted', 'Submitted'),
        ('Under review', 'Under review'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
        ('Completed', 'Completed'),
    ]

    application_id = models.AutoField(primary_key=True)
    adopter = models.ForeignKey(User, on_delete=models.CASCADE, related_name='adoption_applications')
    pet = models.ForeignKey(Pet, on_delete=models.PROTECT, related_name='adoption_applications')
    application_date = models.DateField(auto_now_add=True)
    reason = models.TextField(help_text="Why the user wants to adopt this pet")
    living_environment = models.TextField(blank=True, null=True, help_text="Details of home, family, other pets, yard, etc.")
    status = models.CharField(max_length=25, choices=STATUS_CHOICES, default='Submitted')

    def __str__(self):
        return f"App #{self.application_id}: {self.adopter.username} for {self.pet.name} ({self.status})"


class Favourite(models.Model):
    """
    Allows registered users to save pets they are interested in.
    Unique constraint ensures a user cannot favourite the same pet more than once.
    """
    favourite_id = models.AutoField(primary_key=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='favourites')
    pet = models.ForeignKey(Pet, on_delete=models.CASCADE, related_name='favourited_by')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'pet'], name='unique_user_pet_favourite')
        ]

    def __str__(self):
        return f"{self.user.username} ❤️ {self.pet.name}"


class Volunteer(models.Model):
    """
    Stores volunteer registration information linked to a Django User.
    Supports preference selection for work type:
    - Regular Volunteer Duties
    - Special Volunteer Activities
    - Both
    """
    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Active', 'Active'),
        ('Inactive', 'Inactive'),
    ]

    PREFERENCE_CHOICES = [
        ('Regular Duties', 'Regular Volunteer Duties'),
        ('Special Activities', 'Special Volunteer Activities'),
        ('Both', 'Both (Regular Duties & Special Activities)'),
    ]

    volunteer_id = models.AutoField(primary_key=True)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='volunteer_profile')
    preference = models.CharField(
        max_length=40,
        choices=PREFERENCE_CHOICES,
        default='Both',
        help_text="Type of volunteering preferred: Regular Duties, Special Activities, or Both"
    )
    skills = models.TextField(help_text="Skills or experience e.g. dog walking, grooming, medical aid, social media")
    availability = models.CharField(max_length=150, help_text="Available days/hours e.g. Weekends, Monday mornings")
    contact = models.CharField(max_length=50, blank=True, null=True, help_text="Alternate contact number")
    registration_date = models.DateField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Pending')

    def __str__(self):
        return f"Volunteer: {self.user.username} ({self.status} - {self.preference})"



class VolunteerActivity(models.Model):
    """
    Activities or duties organised by the shelter for volunteers.
    Supports two distinct categories:
    1. Regular Volunteer Duties (e.g. daily feeding, cage cleaning, dog walking, grooming) - recurring schedules.
    2. Special Volunteer Activities (e.g. adoption drives, vaccination camps, fundraising) - specific dates and duration.
    """
    CATEGORY_CHOICES = [
        ('Regular Duty', 'Regular Volunteer Duty'),
        ('Special Activity', 'Special Volunteer Activity'),
    ]

    STATUS_CHOICES = [
        ('Upcoming', 'Upcoming'),
        ('In Progress', 'In Progress'),
        ('Completed', 'Completed'),
        ('Cancelled', 'Cancelled'),
    ]

    RECURRENCE_CHOICES = [
        ('None', 'None (One-time event)'),
        ('Daily', 'Daily'),
        ('Weekly', 'Weekly'),
        ('Weekdays', 'Weekdays (Monday to Friday)'),
        ('Weekends', 'Weekends (Saturday & Sunday)'),
        ('Custom', 'Custom Days'),
    ]

    activity_id = models.AutoField(primary_key=True)
    category = models.CharField(
        max_length=30,
        choices=CATEGORY_CHOICES,
        default='Special Activity',
        help_text="Category: Regular Duty (ongoing/recurring) or Special Activity (scheduled event)"
    )
    title = models.CharField(max_length=150)
    description = models.TextField()

    # Special Activity scheduling
    activity_date = models.DateField(
        blank=True,
        null=True,
        help_text="Required for Special Activities: specific date of the event. Optional start date for Regular Duties."
    )
    start_time = models.TimeField(
        blank=True,
        null=True,
        help_text="Start time (e.g. 10:00 AM) for events or shift start."
    )
    end_time = models.TimeField(
        blank=True,
        null=True,
        help_text="End time (e.g. 2:00 PM) for events or shift end."
    )

    # Regular Duty scheduling
    recurring_schedule = models.CharField(
        max_length=30,
        choices=RECURRENCE_CHOICES,
        default='None',
        help_text="Recurrence pattern for regular duties (Daily, Weekly, Weekdays, Weekends, Custom)."
    )
    schedule_details = models.CharField(
        max_length=150,
        blank=True,
        null=True,
        help_text="Custom days description or shift timing details, e.g. 'Monday & Thursday mornings 9:00 - 11:30 AM'"
    )
    capacity = models.PositiveIntegerField(
        default=5,
        help_text="Maximum number of volunteers needed for this duty/activity"
    )
    location = models.CharField(max_length=200, default='Shelter Premises')
    status = models.CharField(max_length=25, choices=STATUS_CHOICES, default='Upcoming')

    def confirmed_count(self):
        """Returns the number of approved/confirmed volunteers."""
        return self.assignments.filter(completion_status__in=['Approved', 'Confirmed', 'Completed']).count()

    def pending_requests_count(self):
        """Returns the number of pending join requests."""
        return self.assignments.filter(completion_status='Pending').count()

    def is_full(self):
        """Checks if the opportunity capacity has been reached."""
        return self.confirmed_count() >= self.capacity

    def available_slots(self):
        """Returns remaining slots available."""
        return max(0, self.capacity - self.confirmed_count())

    def __str__(self):
        cat_badge = "[Regular Duty]" if self.category == 'Regular Duty' else "[Special Event]"
        return f"{cat_badge} {self.title} ({self.status})"




class VolunteerAssignment(models.Model):
    """
    Connects a Volunteer with a requested or assigned VolunteerActivity.
    Implements a volunteer-driven, admin-reviewed participation lifecycle:
    1. Volunteer submits request -> 'Pending'
    2. Admin approves -> 'Approved' (or 'Confirmed') or rejects -> 'Rejected'
    3. Volunteer can withdraw before event -> 'Withdrawn'
    4. Post-activity tracking -> 'Completed' or 'Absent'
    Unique constraint prevents duplicate participation requests by the same volunteer for the same activity.
    """
    PARTICIPATION_STATUS_CHOICES = [
        ('Pending', 'Pending Admin Review'),
        ('Approved', 'Approved / Confirmed'),
        ('Rejected', 'Rejected'),
        ('Withdrawn', 'Withdrawn by Volunteer'),
        ('Completed', 'Completed'),
        ('Absent', 'Absent'),
        # Backward compatibility aliases
        ('Assigned', 'Assigned'),
        ('Confirmed', 'Confirmed'),
    ]

    assignment_id = models.AutoField(primary_key=True)
    volunteer = models.ForeignKey(Volunteer, on_delete=models.CASCADE, related_name='assignments')
    activity = models.ForeignKey(VolunteerActivity, on_delete=models.CASCADE, related_name='assignments')
    assigned_date = models.DateField(auto_now_add=True)
    request_notes = models.TextField(
        blank=True,
        null=True,
        help_text="Optional note or comment provided by volunteer when requesting to join"
    )
    admin_response_notes = models.TextField(
        blank=True,
        null=True,
        help_text="Optional notes from Admin on approval, rejection, or attendance"
    )
    completion_status = models.CharField(
        max_length=25,
        choices=PARTICIPATION_STATUS_CHOICES,
        default='Pending'
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['volunteer', 'activity'], name='unique_volunteer_activity_assignment')
        ]

    def __str__(self):
        return f"{self.volunteer.user.username} -> {self.activity.title} ({self.completion_status})"



class FundraisingCampaign(models.Model):
    """
    Fundraising campaigns organised by the shelter (e.g. Winter Shelter Warmth, Emergency Vet Fund).
    """
    STATUS_CHOICES = [
        ('Active', 'Active'),
        ('Completed', 'Completed'),
        ('Cancelled', 'Cancelled'),
    ]

    campaign_id = models.AutoField(primary_key=True)
    title = models.CharField(max_length=150)
    description = models.TextField()
    target_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(1.00)],
        help_text="Target fundraising goal"
    )
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Active')

    class Meta:
        constraints = [
            CheckConstraint(
                condition=Q(target_amount__gt=0),
                name='campaign_target_amount_gt_0'
            ),
            CheckConstraint(
                condition=Q(end_date__gte=models.F('start_date')),
                name='campaign_end_date_gte_start_date'
            ),
        ]

    def __str__(self):
        return f"Campaign: {self.title} ({self.status})"


class Donation(models.Model):
    """
    Stores monetary donations received by the shelter from registered or anonymous donors.
    Optionally linked to a specific fundraising campaign.
    """
    PAYMENT_METHOD_CHOICES = [
        ('Cash', 'Cash'),
        ('Bank Transfer', 'Bank Transfer'),
        ('Card', 'Card'),
        ('UPI', 'UPI'),
        ('Other', 'Other'),
    ]

    PAYMENT_STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Received', 'Received'),
        ('Failed', 'Failed'),
    ]

    donation_id = models.AutoField(primary_key=True)
    donation_reference = models.CharField(
        max_length=40,
        unique=True,
        blank=True,
        null=True,
        help_text="Unique tracking reference (e.g. DON-2026-0001)"
    )
    donor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='donations',
        help_text="Optional link if donor is a registered user"
    )
    campaign = models.ForeignKey(
        FundraisingCampaign,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='donations',
        help_text="Optional link to a specific campaign"
    )
    donor_name = models.CharField(max_length=150, blank=True, null=True, help_text="Name if anonymous/guest or custom")
    is_anonymous = models.BooleanField(
        default=False,
        help_text="True if donor wishes to remain anonymous on public receipts/acknowledgments"
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0.01)],
        help_text="Donation amount in currency"
    )
    purpose = models.CharField(max_length=200, blank=True, null=True, help_text="e.g. Medical Care, Food Supplies")
    payment_method = models.CharField(max_length=30, choices=PAYMENT_METHOD_CHOICES, default='Bank Transfer')
    transaction_reference = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        help_text="Bank reference, cheque number, or UPI transaction ID"
    )
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='Pending')
    admin_verification_notes = models.TextField(
        blank=True,
        null=True,
        help_text="Internal notes recorded by admin during payment verification"
    )
    message = models.TextField(blank=True, null=True, help_text="Warm message or blessing from the donor")
    donation_date = models.DateField(auto_now_add=True)

    class Meta:
        constraints = [
            CheckConstraint(
                condition=Q(amount__gt=0),
                name='donation_amount_gt_0'
            )
        ]

    def save(self, *args, **kwargs):
        is_new = not self.pk
        super().save(*args, **kwargs)
        if is_new and not self.donation_reference:
            self.donation_reference = f"DON-{self.donation_date.year}-{self.pk:04d}"
            Donation.objects.filter(pk=self.pk).update(donation_reference=self.donation_reference)

    @property
    def display_donor(self):
        if self.is_anonymous:
            return "Anonymous Supporter"
        if self.donor:
            return self.donor.get_full_name() or self.donor.username
        return self.donor_name or "Generous Donor"

    def __str__(self):
        ref = self.donation_reference or f"#{self.donation_id}"
        return f"Donation {ref}: ₹{self.amount} from {self.display_donor} ({self.payment_status})"


class Sponsorship(models.Model):
    """
    Stores sponsorship commitments by sponsors (registered users) to fund
    either a specific pet's care or general shelter welfare.
    """
    FREQUENCY_CHOICES = [
        ('One-time', 'One-time'),
        ('Monthly', 'Monthly'),
        ('Yearly', 'Yearly'),
    ]

    PAYMENT_METHOD_CHOICES = [
        ('Cash', 'Cash'),
        ('Bank Transfer', 'Bank Transfer'),
        ('Card', 'Card'),
        ('UPI', 'UPI'),
        ('Other', 'Other'),
    ]

    PAYMENT_STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Received', 'Received'),
        ('Failed', 'Failed'),
    ]

    STATUS_CHOICES = [
        ('Active', 'Active'),
        ('Paused', 'Paused'),
        ('Completed', 'Completed'),
        ('Cancelled', 'Cancelled'),
    ]

    sponsorship_id = models.AutoField(primary_key=True)
    sponsorship_reference = models.CharField(
        max_length=40,
        unique=True,
        blank=True,
        null=True,
        help_text="Unique tracking reference (e.g. SPON-2026-0001)"
    )
    sponsor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sponsorships',
        help_text="Registered user providing the sponsorship"
    )
    sponsor_name = models.CharField(max_length=150, blank=True, null=True, help_text="Sponsor display name")
    is_anonymous = models.BooleanField(
        default=False,
        help_text="True if sponsor wishes to remain anonymous on public pet sponsor boards"
    )
    pet = models.ForeignKey(
        Pet,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='sponsorships',
        help_text="Selected shelter pet being sponsored"
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0.01)],
        help_text="Contribution amount"
    )
    frequency = models.CharField(max_length=20, choices=FREQUENCY_CHOICES, default='Monthly')
    payment_method = models.CharField(max_length=30, choices=PAYMENT_METHOD_CHOICES, default='Bank Transfer')
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='Pending')
    transaction_reference = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        help_text="Receipt, transfer, or UPI reference ID"
    )
    message = models.TextField(blank=True, null=True, help_text="Personal encouragement or dedication message")
    admin_verification_notes = models.TextField(
        blank=True,
        null=True,
        help_text="Internal notes recorded by admin during payment verification"
    )
    sponsorship_date = models.DateField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Active')

    class Meta:
        constraints = [
            CheckConstraint(
                condition=Q(amount__gt=0),
                name='sponsorship_amount_gt_0'
            )
        ]

    def save(self, *args, **kwargs):
        is_new = not self.pk
        super().save(*args, **kwargs)
        if is_new and not self.sponsorship_reference:
            self.sponsorship_reference = f"SPON-{self.sponsorship_date.year}-{self.pk:04d}"
            Sponsorship.objects.filter(pk=self.pk).update(sponsorship_reference=self.sponsorship_reference)

    @property
    def display_sponsor(self):
        if self.is_anonymous:
            return "Anonymous Sponsor"
        if self.sponsor:
            return self.sponsor.get_full_name() or self.sponsor.username
        return self.sponsor_name or "Animal Friend"

    def __str__(self):
        ref = self.sponsorship_reference or f"#{self.sponsorship_id}"
        target = self.pet.name if self.pet else "Shelter Care"
        return f"Sponsorship {ref}: ₹{self.amount} for {target} by {self.display_sponsor} ({self.payment_status})"



class AdoptionPayment(models.Model):
    """
    Stores adoption fee payment records. Each approved application can have at most one payment record.
    Acts as an administrative record of adoption fee contribution (no real gateway integrated).
    """
    PAYMENT_METHOD_CHOICES = [
        ('Cash', 'Cash'),
        ('Bank Transfer', 'Bank Transfer'),
        ('Card', 'Card'),
        ('UPI', 'UPI'),
        ('Other', 'Other'),
    ]

    PAYMENT_STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Received', 'Received'),
        ('Failed', 'Failed'),
    ]

    payment_id = models.AutoField(primary_key=True)
    application = models.OneToOneField(
        AdoptionApplication,
        on_delete=models.CASCADE,
        related_name='payment',
        help_text="The adoption application associated with this fee payment"
    )
    amount = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(0.00)],
        help_text="Actual adoption care contribution received"
    )
    payment_date = models.DateField(auto_now_add=True)
    payment_method = models.CharField(max_length=30, choices=PAYMENT_METHOD_CHOICES, default='Bank Transfer')
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='Pending')
    transaction_reference = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        help_text="Receipt, check, or bank reference number"
    )

    class Meta:
        constraints = [
            CheckConstraint(
                condition=Q(amount__gte=0),
                name='adoption_payment_amount_gte_0'
            )
        ]

    def __str__(self):
        return f"Payment #{self.payment_id}: ₹{self.amount} for App #{self.application.application_id} ({self.payment_status})"


class ShelterExpense(models.Model):
    """
    Stores day-to-day operational expenses incurred by the shelter.
    """
    CATEGORY_CHOICES = [
        ('Food and Nutrition', 'Food and Nutrition'),
        ('Veterinary and Medical Care', 'Veterinary and Medical Care'),
        ('Medicines and Vaccinations', 'Medicines and Vaccinations'),
        ('Shelter Maintenance', 'Shelter Maintenance'),
        ('Utilities', 'Utilities'),
        ('Transportation', 'Transportation'),
        ('Cleaning and Hygiene', 'Cleaning and Hygiene'),
        ('Other', 'Other'),
        # Keep legacy compatibility with previous abbreviations if any exist
        ('Food', 'Food and Nutrition'),
        ('Medical', 'Veterinary and Medical Care'),
        ('Maintenance', 'Shelter Maintenance'),
        ('Staff', 'Staff & Caregivers'),
        ('Cleaning', 'Cleaning and Hygiene'),
        ('Emergency', 'Emergency Rescue/Treatment'),
    ]

    expense_id = models.AutoField(primary_key=True)
    title = models.CharField(
        max_length=200,
        default="Operational Expense",
        help_text="Short title or payee (e.g. Dog Food Supply, Vet Vaccine Stock)"
    )
    shelter = models.ForeignKey(
        Shelter,
        on_delete=models.PROTECT,
        related_name='expenses',
        help_text="Shelter facility incurring this expense"
    )
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES)
    description = models.TextField(help_text="Details of expense (e.g. 50kg dog kibble, vaccine stock)")
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0.01)],
        help_text="Expense amount"
    )
    expense_date = models.DateField(help_text="Date expense occurred")
    receipt_document = models.FileField(
        upload_to='expenses/receipts/',
        blank=True,
        null=True,
        help_text="Invoice, bill, or receipt scan (PDF, PNG, JPG)"
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            CheckConstraint(
                condition=Q(amount__gt=0),
                name='shelter_expense_amount_gt_0'
            )
        ]

    def __str__(self):
        return f"Expense #{self.expense_id}: {self.title} - ₹{self.amount} ({self.category}) on {self.expense_date}"


class FollowUp(models.Model):
    """
    Maintains post-adoption follow-up records to track the animal's adjustment, health, and care in their new home.
    """
    HEALTH_STATUS_CHOICES = [
        ('Healthy', 'Healthy & Thriving'),
        ('Minor Issue', 'Minor Health Issue / In Treatment'),
        ('Critical', 'Critical / Veterinary Attention Required'),
    ]

    STATUS_CHOICES = [
        ('Scheduled', 'Scheduled'),
        ('Completed', 'Completed'),
        ('Cancelled', 'Cancelled'),
        ('Missed', 'Missed'),
    ]

    followup_id = models.AutoField(primary_key=True)
    application = models.ForeignKey(
        AdoptionApplication,
        on_delete=models.CASCADE,
        related_name='follow_ups'
    )
    pet = models.ForeignKey(
        Pet,
        on_delete=models.CASCADE,
        related_name='follow_ups'
    )
    followup_date = models.DateField(help_text="Date follow-up conducted or scheduled")
    health_status = models.CharField(max_length=30, choices=HEALTH_STATUS_CHOICES, default='Healthy')
    notes = models.TextField(help_text="Notes on pet adjustment, diet, behavior, and environment")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Scheduled')
    outcome = models.TextField(blank=True, null=True, help_text="Summary outcome of completed follow-up")
    created_at = models.DateTimeField(default=timezone.now)

    @property
    def is_overdue(self):
        """A follow-up is overdue when its scheduled date has passed and it is not completed or cancelled."""
        if self.status == 'Scheduled' and self.followup_date < datetime.date.today():
            return True
        return False

    def clean(self):
        super().clean()
        if hasattr(self, 'application') and self.application and hasattr(self, 'pet') and self.pet:
            if self.application.pet_id != self.pet_id:
                raise ValidationError({
                    'pet': f"Selected pet '{self.pet.name}' does not match the pet '{self.application.pet.name}' associated with Adoption Application #{self.application.application_id}."
                })

    def __str__(self):
        return f"FollowUp #{self.followup_id} for {self.pet.name} on {self.followup_date} ({self.status})"


# ==============================================================================
# STAGE 11 & 12 - IN-APP NOTIFICATION MODEL
# ==============================================================================

class Notification(models.Model):
    """
    Stores in-app notifications for users and administrators.
    """
    NOTIFICATION_TYPE_CHOICES = [
        ('Adoption', 'Adoption Updates'),
        ('Surrender', 'Surrender Requests'),
        ('Rescue', 'Rescue Dispatches'),
        ('Volunteer', 'Volunteer Duties & Activities'),
        ('Donation', 'Donations & Contributions'),
        ('Sponsorship', 'Animal Sponsorships'),
        ('FollowUp', 'Post-Adoption Follow-ups'),
        ('Admin', 'Administrative Alerts'),
        ('System', 'System Notices'),
    ]

    notification_id = models.AutoField(primary_key=True)
    recipient = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='notifications',
        help_text="User receiving the notification"
    )
    title = models.CharField(max_length=200, help_text="Short notification headline")
    message = models.TextField(help_text="Detailed notification content")
    notification_type = models.CharField(max_length=30, choices=NOTIFICATION_TYPE_CHOICES, default='System')
    related_reference = models.CharField(max_length=100, blank=True, null=True, help_text="Optional ID/Reference, e.g. DON-2026-0001")
    target_url = models.CharField(max_length=255, blank=True, null=True, help_text="Safe internal route for user action")
    is_read= models.BooleanField(
        default=False,
        db_default=False)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Notification to {self.recipient.username}: {self.title} ({'Read' if self.is_read else 'Unread'})"


