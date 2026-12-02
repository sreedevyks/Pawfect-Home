
import os
from django import forms
from django.db.models import Q
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm

from .models import (
    UserProfile, Pet, PetPhoto, PetHealth, PetHealthDocument, Shelter,
    SurrenderRequest, SurrenderHealthDocument, RescueReport, AdoptionApplication, AdoptionPayment,
    Volunteer, VolunteerActivity, VolunteerAssignment,
    Donation, Sponsorship, FundraisingCampaign, ShelterExpense, FollowUp, Notification
)

ALLOWED_HEALTH_DOC_EXTENSIONS = {'.pdf', '.jpg', '.jpeg', '.png', '.webp'}
MAX_HEALTH_DOC_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB


def validate_health_document_file(uploaded_file):
    """
    Validate that an uploaded health certificate / medical document is a PDF or image
    and does not exceed 10 MB.
    """
    if not uploaded_file:
        return
    ext = os.path.splitext(uploaded_file.name)[1].lower()
    if ext not in ALLOWED_HEALTH_DOC_EXTENSIONS:
        raise forms.ValidationError(
            f"Unsupported file type '{ext}' for '{uploaded_file.name}'. Allowed formats: PDF, JPG, PNG, WebP."
        )
    if uploaded_file.size > MAX_HEALTH_DOC_SIZE_BYTES:
        raise forms.ValidationError(
            f"File '{uploaded_file.name}' exceeds the 10 MB size limit."
        )



class SignUpForm(UserCreationForm):

    email = forms.EmailField(required=True)
    first_name = forms.CharField(max_length=50, required=True)
    last_name = forms.CharField(max_length=50, required=True)
    phone = forms.CharField(max_length=20, required=False)

    address = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 3}),
        required=False
    )

    # Allow users to choose their account type
    role = forms.ChoiceField(
        choices=[
            ('Adopter', 'Adopter - I want to adopt a pet'),
            ('Pet Owner', 'Pet Owner - I want to surrender my pet'),
            ('Volunteer', 'Volunteer - I want to help animals'),
        ],
        initial='Adopter',
        widget=forms.Select()
    )

    class Meta:
        model = User
        fields = [
            'username',
            'first_name',
            'last_name',
            'email',
            'phone',
            'address',
            'role',
            'password1',
            'password2',
        ]
        error_messages = {
            'username': {
                'unique': "This username already exists. Please choose another username.",
            }
        }

    def clean_username(self):
        username = self.cleaned_data.get('username')
        if username and User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("This username already exists. Please choose another username.")
        return username

    def save(self, commit=True):
        user = super().save(commit=False)

        user.email = self.cleaned_data['email']
        user.first_name = self.cleaned_data['first_name']
        user.last_name = self.cleaned_data['last_name']

        if commit:
            user.save()

            UserProfile.objects.create(
                user=user,
                role=self.cleaned_data['role'],
                phone=self.cleaned_data['phone'],
                address=self.cleaned_data['address']
            )

        return user


class PetForm(forms.ModelForm):
    """
    Form used by Admins to register or update a Pet in shelter custody.
    Filters eligible intake sources (e.g. approved/rescued or unassigned).
    """
    class Meta:
        model = Pet
        fields = [
            'shelter',
            'intake_source',
            'surrender_request',
            'rescue_report',
            'name',
            'species',
            'breed',
            'age',
            'gender',
            'description',
            'intake_date',
            'adoption_fee',
            'status',
        ]
        widgets = {
            'shelter': forms.Select(attrs={'class': 'paw-select'}),
            'intake_source': forms.Select(attrs={'class': 'paw-select', 'id': 'id_intake_source'}),
            'surrender_request': forms.Select(attrs={'class': 'paw-select', 'id': 'id_surrender_request'}),
            'rescue_report': forms.Select(attrs={'class': 'paw-select', 'id': 'id_rescue_report'}),
            'name': forms.TextInput(attrs={'class': 'paw-input', 'placeholder': "Pet's name (e.g. Bella)"}),
            'species': forms.TextInput(attrs={'class': 'paw-input', 'placeholder': "e.g. Dog, Cat, Rabbit"}),
            'breed': forms.TextInput(attrs={'class': 'paw-input', 'placeholder': "e.g. Golden Retriever, Mixed"}),
            'age': forms.NumberInput(attrs={'class': 'paw-input', 'step': '0.1', 'min': '0'}),
            'gender': forms.Select(attrs={'class': 'paw-select'}),
            'description': forms.Textarea(attrs={'class': 'paw-textarea', 'rows': 4, 'placeholder': "Personality, habits, temperament..."}),
            'intake_date': forms.DateInput(attrs={'class': 'paw-input', 'type': 'date'}),
            'adoption_fee': forms.NumberInput(attrs={'class': 'paw-input', 'step': '0.01', 'min': '0'}),
            'status': forms.Select(attrs={'class': 'paw-select'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Ensure eligible unassigned or currently assigned rescue reports are explicitly loaded
        current_rescue_id = self.instance.rescue_report_id if self.instance and self.instance.pk else None
        rescue_qs = RescueReport.objects.filter(
            Q(admitted_pet__isnull=True) | Q(pk=current_rescue_id)
        ).distinct()
        self.fields['rescue_report'].queryset = rescue_qs
        self.fields['rescue_report'].empty_label = "-- Select Eligible Rescue Report --"

        # Ensure eligible unassigned or currently assigned surrender requests are explicitly loaded
        current_surrender_id = self.instance.surrender_request_id if self.instance and self.instance.pk else None
        surrender_qs = SurrenderRequest.objects.filter(
            Q(admitted_pet__isnull=True) | Q(pk=current_surrender_id)
        ).distinct()
        self.fields['surrender_request'].queryset = surrender_qs
        self.fields['surrender_request'].empty_label = "-- Select Eligible Surrender Request --"


    def clean(self):
        cleaned_data = super().clean()
        intake_source = cleaned_data.get('intake_source')
        surrender_request = cleaned_data.get('surrender_request')
        rescue_report = cleaned_data.get('rescue_report')

        if intake_source == 'Surrender':
            if not surrender_request:
                self.add_error('surrender_request', "Surrender intake requires selecting a Surrender Request.")
            if rescue_report:
                self.add_error('rescue_report', "A surrender pet cannot have a linked Rescue Report.")
        elif intake_source == 'Rescue':
            if not rescue_report:
                self.add_error('rescue_report', "Rescue intake requires selecting a Rescue Report.")
            if surrender_request:
                self.add_error('surrender_request', "A rescue pet cannot have a linked Surrender Request.")

        return cleaned_data


class PetPhotoForm(forms.ModelForm):
    """
    Form to upload a photograph for a pet.
    """
    class Meta:
        model = PetPhoto
        fields = ['image', 'caption']
        widgets = {
            'image': forms.FileInput(attrs={'class': 'paw-input', 'accept': 'image/*'}),
            'caption': forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'Optional photo caption (e.g. First day at shelter)'}),
        }


class PetHealthForm(forms.ModelForm):
    """
    Form used by Admins to record healthcare, vaccinations, treatments,
    surgeries, or checkups for a specific pet.
    """
    class Meta:
        model = PetHealth
        fields = [
            'record_type',
            'description',
            'treatment_date',
            'next_checkup_date',
        ]
        widgets = {
            'record_type': forms.Select(attrs={'class': 'paw-select'}),
            'description': forms.Textarea(attrs={
                'class': 'paw-textarea',
                'rows': 4,
                'placeholder': 'Clinical findings, medicine/dosage administered, surgical details, notes...',
            }),
            'treatment_date': forms.DateInput(attrs={'class': 'paw-input', 'type': 'date'}),
            'next_checkup_date': forms.DateInput(attrs={'class': 'paw-input', 'type': 'date'}),
        }


# ==============================================================================
# STAGE 6 - ADOPTION FORMS
# ==============================================================================

class AdoptionApplicationForm(forms.ModelForm):
    """
    Form completed by an Adopter to apply for a pet.
    Collects contact, living environment, accommodation, experience, and care intentions.
    """
    applicant_name = forms.CharField(
        max_length=150,
        required=True,
        widget=forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'Full Name'}),
        label='Full Name'
    )
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={'class': 'paw-input', 'placeholder': 'Email Address'}),
        label='Email Address'
    )
    phone = forms.CharField(
        max_length=25,
        required=True,
        widget=forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'Phone / Mobile Number'}),
        label='Phone Number'
    )
    address = forms.CharField(
        required=True,
        widget=forms.Textarea(attrs={'class': 'paw-textarea', 'rows': 2, 'placeholder': 'Current Residential Address'}),
        label='Residential Address'
    )
    occupation = forms.CharField(
        max_length=120,
        required=True,
        widget=forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'e.g. Software Engineer, Teacher, Retired'}),
        label='Employment / Occupation'
    )
    accommodation_type = forms.ChoiceField(
        choices=[
            ('Own House', 'Own House / Villa'),
            ('Own Apartment', 'Own Apartment / Flat'),
            ('Rented House', 'Rented House'),
            ('Rented Apartment', 'Rented Apartment'),
            ('Other', 'Other'),
        ],
        required=True,
        widget=forms.Select(attrs={'class': 'paw-select'}),
        label='Type of Accommodation'
    )
    pets_allowed = forms.ChoiceField(
        choices=[
            ('Yes', 'Yes - Pets fully permitted'),
            ('Yes - With landlord consent', 'Yes - Landlord/HOA consent granted'),
            ('No / Unsure', 'No / Unsure'),
        ],
        required=True,
        widget=forms.Select(attrs={'class': 'paw-select'}),
        label='Are pets allowed in your home?'
    )
    previous_pet_experience = forms.ChoiceField(
        choices=[
            ('Experienced pet parent', 'Yes - Experienced pet parent (raised dogs/cats previously)'),
            ('First-time adopter', 'First-time pet parent'),
            ('Family pet experience', 'Grew up with family pets'),
        ],
        required=True,
        widget=forms.Select(attrs={'class': 'paw-select'}),
        label='Previous Pet Experience'
    )
    current_pets = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'e.g. 1 vaccinated neutered cat, None'}),
        label='Other pets currently living in your home'
    )
    care_plan = forms.CharField(
        required=True,
        widget=forms.Textarea(attrs={
            'class': 'paw-textarea',
            'rows': 3,
            'placeholder': 'Daily routine, exercise schedule, veterinary care arrangements, care during travel...',
        }),
        label='How do you plan to care for the pet?'
    )
    additional_notes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'class': 'paw-textarea', 'rows': 2, 'placeholder': 'Any other notes for shelter reviewers...'}),
        label='Additional Information (Optional)'
    )

    class Meta:
        model = AdoptionApplication
        fields = ['reason']
        widgets = {
            'reason': forms.Textarea(attrs={
                'class': 'paw-textarea',
                'rows': 3,
                'placeholder': 'Explain why you wish to adopt this specific companion...',
            }),
        }
        labels = {
            'reason': 'Reason for Adopting this Pet *',
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if user and not self.is_bound:
            self.fields['applicant_name'].initial = f"{user.first_name} {user.last_name}".strip() or user.username
            self.fields['email'].initial = user.email
            if hasattr(user, 'profile'):
                self.fields['phone'].initial = user.profile.phone or ''
                self.fields['address'].initial = user.profile.address or ''

    def clean_pets_allowed(self):
        val = self.cleaned_data.get('pets_allowed')
        if val == 'No / Unsure':
            raise forms.ValidationError("Pets must be permitted in your residential accommodation to proceed with an adoption application.")
        return val

    def save(self, commit=True):
        instance = super().save(commit=False)
        # Bundle the structured housing, employment, and lifestyle fields into the model's living_environment
        env_details = [
            f"Applicant: {self.cleaned_data.get('applicant_name')}",
            f"Email: {self.cleaned_data.get('email')}",
            f"Phone: {self.cleaned_data.get('phone')}",
            f"Address: {self.cleaned_data.get('address')}",
            f"Occupation: {self.cleaned_data.get('occupation')}",
            f"Accommodation: {self.cleaned_data.get('accommodation_type')} (Pets Allowed: {self.cleaned_data.get('pets_allowed')})",
            f"Pet Experience: {self.cleaned_data.get('previous_pet_experience')}",
            f"Current Pets at Home: {self.cleaned_data.get('current_pets') or 'None'}",
            f"Care & Exercise Plan: {self.cleaned_data.get('care_plan')}",
        ]
        if self.cleaned_data.get('additional_notes'):
            env_details.append(f"Additional Notes: {self.cleaned_data.get('additional_notes')}")

        instance.living_environment = "\n".join(env_details)
        if commit:
            instance.save()
        return instance


class AdminApplicationReviewForm(forms.ModelForm):
    """
    Form used by Admins to review an AdoptionApplication.
    Allows updating application status (Under review, Approved, Rejected, Completed)
    and recording administrative/rejection notes.
    """
    review_notes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'paw-textarea',
            'rows': 3,
            'placeholder': 'Internal review notes, interview feedback, or rejection reason...',
        }),
        label='Administrative Review / Rejection Notes'
    )
    update_pet_status = forms.BooleanField(
        required=False,
        initial=True,
        label='Automatically sync Pet status (set to "Adoption pending" on Approval, or "Adopted" on Completion)'
    )

    class Meta:
        model = AdoptionApplication
        fields = ['status']
        widgets = {
            'status': forms.Select(attrs={'class': 'paw-select'}),
        }


class AdoptionPaymentRecordForm(forms.ModelForm):
    """
    Form used by Admin to record adoption fee contribution payments.
    """
    class Meta:
        model = AdoptionPayment
        fields = [
            'amount',
            'payment_method',
            'payment_status',
            'transaction_reference',
        ]
        widgets = {
            'amount': forms.NumberInput(attrs={'class': 'paw-input', 'step': '0.01', 'min': '0'}),
            'payment_method': forms.Select(attrs={'class': 'paw-select'}),
            'payment_status': forms.Select(attrs={'class': 'paw-select'}),
            'transaction_reference': forms.TextInput(attrs={
                'class': 'paw-input',
                'placeholder': 'Receipt #, bank transfer ref, or check details (optional)',
            }),
        }


# ==============================================================================
# STAGE 7 - SURRENDER & RESCUE INTAKE FORMS
# ==============================================================================

class SurrenderRequestForm(forms.ModelForm):
    """
    Form completed by registered Pet Owners to submit a pet surrender request.
    Collects comprehensive pet information, medical context, and owner circumstances.
    """
    breed = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'e.g. Labrador Retriever, Persian'}),
        label='Breed'
    )
    age = forms.DecimalField(
        max_digits=4,
        decimal_places=1,
        min_value=0.0,
        required=True,
        widget=forms.NumberInput(attrs={'class': 'paw-input', 'step': '0.1', 'placeholder': 'Age in years (e.g. 2.0)'}),
        label='Pet Age (Years)'
    )
    gender = forms.ChoiceField(
        choices=[('Male', 'Male'), ('Female', 'Female'), ('Unknown', 'Unknown')],
        required=True,
        widget=forms.Select(attrs={'class': 'paw-select'}),
        label='Gender'
    )
    vaccination_status = forms.ChoiceField(
        choices=[
            ('Fully Vaccinated', 'Fully Vaccinated'),
            ('Partially Vaccinated', 'Partially Vaccinated'),
            ('Not Vaccinated', 'Not Vaccinated'),
            ('Unknown', 'Unknown'),
        ],
        required=True,
        widget=forms.Select(attrs={'class': 'paw-select'}),
        label='Vaccination Status'
    )
    vaccines_received = forms.CharField(
        max_length=200,
        required=False,
        widget=forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'e.g. Rabies, DHPP, Parvovirus, Bordetella'}),
        label='Vaccines Received'
    )
    vaccination_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={'class': 'paw-input', 'type': 'date'}),
        label='Last Vaccination Date (If known)'
    )
    next_vaccination_due = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={'class': 'paw-input', 'type': 'date'}),
        label='Next Vaccination Due Date (If known)'
    )
    temperament = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'e.g. Friendly with kids, shy around other dogs'}),
        label='Behavior & Temperament'
    )
    special_care = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'Dietary requirements, daily medication...'}),
        label='Special Care Needs'
    )
    owner_phone = forms.CharField(
        max_length=25,
        required=True,
        widget=forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'Contact Phone Number'}),
        label='Contact Number'
    )
    owner_address = forms.CharField(
        required=True,
        widget=forms.Textarea(attrs={'class': 'paw-textarea', 'rows': 2, 'placeholder': 'Current Residential Address'}),
        label='Address'
    )
    pet_photo = forms.ImageField(
        required=False,
        widget=forms.FileInput(attrs={'class': 'paw-input', 'accept': 'image/*'}),
        label='Pet Photograph (Optional)'
    )
    additional_notes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'class': 'paw-textarea', 'rows': 2, 'placeholder': 'Any other information for shelter caregivers...'}),
        label='Additional Notes'
    )

    class Meta:
        model = SurrenderRequest
        fields = ['pet_name', 'species', 'reason', 'medical_details']
        widgets = {
            'pet_name': forms.TextInput(attrs={'class': 'paw-input', 'placeholder': "Pet's Name"}),
            'species': forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'e.g. Dog, Cat, Bird'}),
            'reason': forms.Textarea(attrs={
                'class': 'paw-textarea',
                'rows': 3,
                'placeholder': 'Please explain the circumstances requiring pet surrender (e.g. relocation, health, allergies)...',
            }),
            'medical_details': forms.Textarea(attrs={
                'class': 'paw-textarea',
                'rows': 3,
                'placeholder': 'Known medical history, existing conditions, or past treatments...',
            }),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if user and not self.is_bound:
            if hasattr(user, 'profile'):
                self.fields['owner_phone'].initial = user.profile.phone or ''
                self.fields['owner_address'].initial = user.profile.address or ''

    def save(self, commit=True):
        instance = super().save(commit=False)
        # Bundle extra attributes neatly into medical_details & reason for complete historical retention
        vacc_date = self.cleaned_data.get('vaccination_date')
        next_due = self.cleaned_data.get('next_vaccination_due')
        medical_bundle = [
            f"Breed: {self.cleaned_data.get('breed') or 'Mixed / Unknown'}",
            f"Age: {self.cleaned_data.get('age')} years",
            f"Gender: {self.cleaned_data.get('gender')}",
            f"Vaccination Status: {self.cleaned_data.get('vaccination_status') or 'Unknown'}",
            f"Vaccines Received: {self.cleaned_data.get('vaccines_received') or 'Not specified'}",
            f"Last Vaccination Date: {vacc_date.strftime('%Y-%m-%d') if vacc_date else 'Not provided'}",
            f"Next Vaccination Due Date: {next_due.strftime('%Y-%m-%d') if next_due else 'Not provided'}",
            f"Behavior & Temperament: {self.cleaned_data.get('temperament') or 'Friendly'}",
            f"Special Care: {self.cleaned_data.get('special_care') or 'None'}",
            f"Owner Contact: {self.cleaned_data.get('owner_phone')}, {self.cleaned_data.get('owner_address')}",
        ]
        if self.cleaned_data.get('medical_details'):
            medical_bundle.append(f"Medical Notes: {self.cleaned_data.get('medical_details')}")
        if self.cleaned_data.get('additional_notes'):
            medical_bundle.append(f"Additional Notes: {self.cleaned_data.get('additional_notes')}")

        instance.medical_details = "\n".join(medical_bundle)
        if commit:
            instance.save()
        return instance


class RescueReportForm(forms.ModelForm):
    """
    Form for users to report stray, abandoned, or injured animals requiring shelter rescue.
    """
    estimated_age = forms.CharField(
        max_length=50,
        required=False,
        widget=forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'e.g. Young pup (~6 months), Adult, Senior'}),
        label='Estimated Age'
    )
    is_injured_or_sick = forms.ChoiceField(
        choices=[
            ('Injured - Urgent', 'Yes - Injured / Bleeding / Urgent'),
            ('Sick / Weak', 'Yes - Sick / Malnourished / Weak'),
            ('Healthy Stray', 'No - Appears physically uninjured'),
            ('Unknown', 'Unknown / Unable to get close'),
        ],
        required=True,
        widget=forms.Select(attrs={'class': 'paw-select'}),
        label='Animal Health Condition'
    )
    date_spotted = forms.CharField(
        max_length=100,
        required=True,
        widget=forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'e.g. Today around 2:30 PM'}),
        label='Date & Time Spotted'
    )
    reporter_contact = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'Your Phone Number (so rescue volunteers can call you)'}),
        label='Reporter Contact Number'
    )
    animal_photo = forms.ImageField(
        required=False,
        widget=forms.FileInput(attrs={'class': 'paw-input', 'accept': 'image/*'}),
        label='Photograph of Animal / Scene (Optional)'
    )

    class Meta:
        model = RescueReport
        fields = ['species', 'location', 'description']
        widgets = {
            'species': forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'e.g. Dog, Cat, Calf, Bird'}),
            'location': forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'Exact Landmark, Street Name, Cross Road, Area...'}),
            'description': forms.Textarea(attrs={
                'class': 'paw-textarea',
                'rows': 3,
                'placeholder': 'Describe visible appearance, color/collar, behavior (friendly/frightened), immediate dangers...',
            }),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if user and not self.is_bound:
            if hasattr(user, 'profile') and user.profile.phone:
                self.fields['reporter_contact'].initial = user.profile.phone

    def save(self, commit=True):
        instance = super().save(commit=False)
        desc_bundle = [
            f"Condition: {self.cleaned_data.get('is_injured_or_sick')}",
            f"Estimated Age: {self.cleaned_data.get('estimated_age') or 'Unknown'}",
            f"Spotted Time: {self.cleaned_data.get('date_spotted')}",
            f"Reporter Contact: {self.cleaned_data.get('reporter_contact') or 'Not provided'}",
        ]
        if self.cleaned_data.get('description'):
            desc_bundle.append(f"Details: {self.cleaned_data.get('description')}")

        instance.description = "\n".join(desc_bundle)
        if commit:
            instance.save()
        return instance


class AdminSurrenderReviewForm(forms.ModelForm):
    """
    Form used by Admin to review and update status of a SurrenderRequest.
    """
    review_notes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'paw-textarea',
            'rows': 3,
            'placeholder': 'Internal shelter review notes, owner interview feedback, or rejection reason...',
        }),
        label='Admin Review / Rejection Notes'
    )

    class Meta:
        model = SurrenderRequest
        fields = ['status']
        widgets = {
            'status': forms.Select(attrs={'class': 'paw-select'}),
        }


class AdminRescueReviewForm(forms.ModelForm):
    """
    Form used by Admin to review and update status of a RescueReport.
    """
    review_notes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'paw-textarea',
            'rows': 3,
            'placeholder': 'Dispatch notes, rescue team assignment, hospital admission, or rejection notes...',
        }),
        label='Admin Rescue Notes / Rejection Reason'
    )

    class Meta:
        model = RescueReport
        fields = ['status']
        widgets = {
            'status': forms.Select(attrs={'class': 'paw-select'}),
        }


# ==============================================================================
# STAGE 8 - VOLUNTEER MANAGEMENT FORMS
# ==============================================================================

class VolunteerRegistrationForm(forms.ModelForm):
    """
    Form for volunteers to register or update their skills, availability, preference, and contact.
    """
    preference = forms.ChoiceField(
        choices=Volunteer.PREFERENCE_CHOICES,
        widget=forms.RadioSelect(attrs={'class': 'paw-radio-preference'}),
        label='Which type of volunteering would you prefer?',
        help_text=(
            "Regular Duties: Feeding, cleaning, grooming, dog walking, watering and basic animal care. | "
            "Special Activities: Adoption drives, vaccination camps, fundraising, awareness campaigns and community outreach. | "
            "Both: Willing to participate in both categories."
        )
    )

    class Meta:
        model = Volunteer
        fields = ['preference', 'skills', 'availability', 'contact']
        widgets = {
            'skills': forms.Textarea(attrs={
                'class': 'paw-textarea',
                'rows': 4,
                'placeholder': 'Tell us about your experience and skills (e.g. dog walking, grooming, medical aid, transport, photography, social media)...'
            }),
            'availability': forms.TextInput(attrs={
                'class': 'paw-input',
                'placeholder': 'e.g. Weekends 10 AM - 4 PM, Tuesday mornings, Flexible'
            }),
            'contact': forms.TextInput(attrs={
                'class': 'paw-input',
                'placeholder': 'e.g. +1 555-0199 (Alternative or direct WhatsApp contact)'
            }),
        }
        labels = {
            'skills': 'Skills & Experience',
            'availability': 'Availability & Schedule',
            'contact': 'Alternative Contact / Phone',
        }


class VolunteerStatusUpdateForm(forms.ModelForm):
    """
    Form used by Admin to approve or update volunteer status (Pending, Active, Inactive).
    """
    class Meta:
        model = Volunteer
        fields = ['status']
        widgets = {
            'status': forms.Select(attrs={'class': 'paw-select'}),
        }
        labels = {
            'status': 'Volunteer Status',
        }


class VolunteerActivityForm(forms.ModelForm):
    """
    Form used by Admin to create and manage volunteer activities and regular duties.
    Validation rules:
    - Special Activity: requires activity_date (event date), start_time, and end_time.
    - Regular Duty: does not require a fixed event date; requires recurring_schedule and shift/schedule details. (Optional start_date).
    """
    activity_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={'class': 'paw-input', 'type': 'date'}),
        label='Event Date (Special Activities) / Optional Start Date (Regular Duties)',
    )
    start_time = forms.TimeField(
        required=False,
        widget=forms.TimeInput(attrs={'class': 'paw-input', 'type': 'time'}),
        label='Start Time',
    )
    end_time = forms.TimeField(
        required=False,
        widget=forms.TimeInput(attrs={'class': 'paw-input', 'type': 'time'}),
        label='End Time',
    )

    class Meta:
        model = VolunteerActivity
        fields = [
            'category', 'title', 'description', 'activity_date',
            'start_time', 'end_time',
            'recurring_schedule', 'schedule_details', 'capacity', 'location', 'status'
        ]
        widgets = {
            'category': forms.Select(attrs={'class': 'paw-select', 'id': 'id_category'}),
            'title': forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'e.g. Daily Feeding & Watering / Adoption Drive'}),
            'description': forms.Textarea(attrs={'class': 'paw-textarea', 'rows': 4, 'placeholder': 'Detailed description of the responsibilities, expectations or event details...'}),
            'recurring_schedule': forms.Select(attrs={'class': 'paw-select', 'id': 'id_recurring_schedule'}),
            'schedule_details': forms.TextInput(attrs={
                'class': 'paw-input',
                'placeholder': "e.g. 'Shift: 8:00 AM - 10:30 AM' or for Custom: 'Every Tuesday & Friday afternoon'"
            }),
            'capacity': forms.NumberInput(attrs={'class': 'paw-input', 'min': 1, 'placeholder': '5'}),
            'location': forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'e.g. Pawfect Home Main Shelter Grounds'}),
            'status': forms.Select(attrs={'class': 'paw-select'}),
        }
        labels = {
            'category': 'Work Category',
            'recurring_schedule': 'Recurrence Pattern (for Regular Duties)',
            'schedule_details': 'Shift Timings / Custom Days Description',
            'capacity': 'Volunteer Capacity (Maximum spots)',
            'location': 'Location / Enclosure',
            'status': 'Status',
        }

    def clean(self):
        cleaned_data = super().clean()
        category = cleaned_data.get('category')
        activity_date = cleaned_data.get('activity_date')
        start_time = cleaned_data.get('start_time')
        end_time = cleaned_data.get('end_time')
        recurring_schedule = cleaned_data.get('recurring_schedule')
        schedule_details = cleaned_data.get('schedule_details')

        if category == 'Special Activity':
            if not activity_date:
                self.add_error('activity_date', 'Event date is required for Special Activities.')
            if not start_time:
                self.add_error('start_time', 'Start time is required for Special Activities.')
            if not end_time:
                self.add_error('end_time', 'End time is required for Special Activities.')
            if start_time and end_time and end_time <= start_time:
                self.add_error('end_time', 'End time must be after the start time.')

        elif category == 'Regular Duty':
            if not recurring_schedule or recurring_schedule == 'None':
                self.add_error('recurring_schedule', 'Please select a recurrence schedule (Daily, Weekly, Weekdays, Weekends, or Custom).')
            if recurring_schedule == 'Custom' and not schedule_details:
                self.add_error('schedule_details', 'Please describe the custom recurring days (e.g. Every Tuesday & Thursday).')
            if not schedule_details:
                self.add_error('schedule_details', 'Please specify the shift timing details for this duty (e.g. 8:00 AM - 10:00 AM).')

        return cleaned_data



class VolunteerJoinRequestForm(forms.ModelForm):
    """
    Form used by an Active Volunteer to submit a request to join an opportunity.
    """
    class Meta:
        model = VolunteerAssignment
        fields = ['request_notes']
        widgets = {
            'request_notes': forms.Textarea(attrs={
                'class': 'paw-textarea',
                'rows': 3,
                'placeholder': 'Optional: Mention your preferred time, reasons, or relevant skills for this opportunity...'
            })
        }
        labels = {
            'request_notes': 'Why would you like to join this duty/activity? (Optional)',
        }


class AdminRequestReviewForm(forms.ModelForm):
    """
    Form used by Admin to approve or reject a volunteer's join request or record attendance.
    """
    class Meta:
        model = VolunteerAssignment
        fields = ['completion_status', 'admin_response_notes']
        widgets = {
            'completion_status': forms.Select(attrs={'class': 'paw-select'}),
            'admin_response_notes': forms.Textarea(attrs={
                'class': 'paw-textarea',
                'rows': 2,
                'placeholder': 'Notes for volunteer, shift assignment, or rejection reason...'
            }),
        }
        labels = {
            'completion_status': 'Participation / Attendance Status',
            'admin_response_notes': 'Admin Review / Attendance Notes',
        }


# ==============================================================================
# STAGE 9 - DONATIONS & SPONSORSHIPS FORMS
# ==============================================================================

PURPOSE_CHOICES = [
    ('General Shelter Support', 'General Shelter Support (Food, Bedding, Daily Care)'),
    ('Medical & Veterinary Care', 'Medical & Veterinary Care (Vaccines, Surgeries, Medications)'),
    ('Emergency Rescue Operations', 'Emergency Rescue Operations (Dispatches, Ambulance, Hospitalisation)'),
    ('Facility & Enclosure Improvement', 'Facility & Enclosure Improvement (Warm Beds, Fencing, Kennels)'),
    ('Special Winter/Summer Relief', 'Special Seasonal Relief & Nutrition Fund'),
]


class DonationForm(forms.ModelForm):
    """
    User-side form to contribute monetary donations to Pawfect Home.
    """
    purpose = forms.ChoiceField(
        choices=PURPOSE_CHOICES,
        widget=forms.Select(attrs={'class': 'paw-select'}),
        label='Donation Purpose / Cause',
        help_text='Direct your gift towards medical aid, food, rescue or general care.'
    )
    donor_name = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'Your Name or Display Name'}),
        label='Donor Name'
    )
    is_anonymous = forms.BooleanField(
        required=False,
        widget=forms.CheckboxInput(attrs={'class': 'paw-checkbox'}),
        label='Make this donation anonymous (Hide my name on public lists and receipts)'
    )
    amount = forms.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=1.00,
        widget=forms.NumberInput(attrs={'class': 'paw-input', 'step': '0.01', 'placeholder': 'e.g. 500.00'}),
        label='Donation Amount (₹)',
        help_text='Minimum contribution is ₹1.00'
    )
    payment_method = forms.ChoiceField(
        choices=Donation.PAYMENT_METHOD_CHOICES,
        widget=forms.Select(attrs={'class': 'paw-select'}),
        label='Payment Method',
        help_text='Pawfect Home records payments manually; no card credentials or passwords are required.'
    )
    transaction_reference = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'e.g. Cheque #1234, Bank Transfer ID, UPI Ref'}),
        label='Payment / Transaction Reference (Optional)'
    )
    message = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'class': 'paw-textarea', 'rows': 3, 'placeholder': 'Leave a kind word of encouragement or dedication...'}),
        label='Message or Dedication (Optional)'
    )

    class Meta:
        model = Donation
        fields = ['donor_name', 'is_anonymous', 'amount', 'purpose', 'payment_method', 'transaction_reference', 'message']

    def clean_amount(self):
        amount = self.cleaned_data.get('amount')
        if not amount or amount <= 0:
            raise forms.ValidationError("Donation amount must be greater than zero.")
        return amount


class SponsorshipForm(forms.ModelForm):
    """
    User-side form to sponsor a specific shelter animal.
    """
    sponsor_name = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'Your Full Name'}),
        label='Sponsor Name'
    )
    is_anonymous = forms.BooleanField(
        required=False,
        widget=forms.CheckboxInput(attrs={'class': 'paw-checkbox'}),
        label='Keep my sponsorship anonymous on the pet sponsor showcase'
    )
    amount = forms.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=5.00,
        widget=forms.NumberInput(attrs={'class': 'paw-input', 'step': '0.01', 'placeholder': 'e.g. 1000.00'}),
        label='Sponsorship Contribution (₹)',
        help_text='Helps provide premium food, grooming and preventive vet care. Minimum ₹5.00'
    )
    frequency = forms.ChoiceField(
        choices=Sponsorship.FREQUENCY_CHOICES,
        widget=forms.Select(attrs={'class': 'paw-select'}),
        label='Sponsorship Frequency',
        help_text='Choose One-time or recurring (Monthly/Yearly)'
    )
    payment_method = forms.ChoiceField(
        choices=Sponsorship.PAYMENT_METHOD_CHOICES,
        widget=forms.Select(attrs={'class': 'paw-select'}),
        label='Payment Method'
    )
    transaction_reference = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'e.g. Transfer ID, Receipt #, UPI ID'}),
        label='Transaction / Payment Reference (Optional)'
    )
    message = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={'class': 'paw-textarea', 'rows': 3, 'placeholder': 'Warm words for this pet or their future adopter...'}),
        label='Message or Sponsorship Note (Optional)'
    )

    class Meta:
        model = Sponsorship
        fields = ['sponsor_name', 'is_anonymous', 'amount', 'frequency', 'payment_method', 'transaction_reference', 'message']

    def clean_amount(self):
        amount = self.cleaned_data.get('amount')
        if not amount or amount <= 0:
            raise forms.ValidationError("Sponsorship amount must be greater than zero.")
        return amount


class AdminDonationUpdateForm(forms.ModelForm):
    """
    Admin form to verify donation status, update payment reference, and add verification notes.
    """
    class Meta:
        model = Donation
        fields = ['payment_status', 'payment_method', 'transaction_reference', 'amount', 'purpose', 'admin_verification_notes']
        widgets = {
            'payment_status': forms.Select(attrs={'class': 'paw-select'}),
            'payment_method': forms.Select(attrs={'class': 'paw-select'}),
            'transaction_reference': forms.TextInput(attrs={'class': 'paw-input'}),
            'amount': forms.NumberInput(attrs={'class': 'paw-input', 'step': '0.01', 'placeholder': 'e.g. 1500.00'}),
            'purpose': forms.TextInput(attrs={'class': 'paw-input'}),
            'admin_verification_notes': forms.Textarea(attrs={'class': 'paw-textarea', 'rows': 3, 'placeholder': 'Bank statement date, verified by, reconciliation comments...'}),
        }
        labels = {
            'payment_status': 'Verification Status',
            'admin_verification_notes': 'Payment Verification / Audit Notes',
        }


class AdminSponsorshipUpdateForm(forms.ModelForm):
    """
    Admin form to verify sponsorship payment, update status, and manage records.
    """
    class Meta:
        model = Sponsorship
        fields = ['payment_status', 'status', 'payment_method', 'transaction_reference', 'amount', 'frequency', 'admin_verification_notes']
        widgets = {
            'payment_status': forms.Select(attrs={'class': 'paw-select'}),
            'status': forms.Select(attrs={'class': 'paw-select'}),
            'payment_method': forms.Select(attrs={'class': 'paw-select'}),
            'transaction_reference': forms.TextInput(attrs={'class': 'paw-input'}),
            'amount': forms.NumberInput(attrs={'class': 'paw-input', 'step': '0.01', 'placeholder': 'e.g. 1500.00'}),
            'frequency': forms.Select(attrs={'class': 'paw-select'}),
            'admin_verification_notes': forms.Textarea(attrs={'class': 'paw-textarea', 'rows': 3, 'placeholder': 'Payment verified on bank statement, sponsor contacted, etc...'}),
        }
        labels = {
            'payment_status': 'Payment Verification Status',
            'status': 'Sponsorship Active Status',
            'admin_verification_notes': 'Admin Verification Notes',
        }


# ==============================================================================
# STAGE 10 - FINANCE & EXPENSE MANAGEMENT FORMS
# ==============================================================================

class ShelterExpenseForm(forms.ModelForm):
    """
    Form for shelter administrators to record operational and care expenses.
    """
    class Meta:
        model = ShelterExpense
        fields = ['title', 'category', 'amount', 'expense_date', 'shelter', 'description', 'receipt_document']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'e.g. 50kg Puppy Food, Rabies Vaccines Stock'}),
            'category': forms.Select(attrs={'class': 'paw-select'}),
            'amount': forms.NumberInput(attrs={'class': 'paw-input', 'step': '0.01', 'placeholder': 'e.g. 2500.00'}),
            'expense_date': forms.DateInput(attrs={'class': 'paw-input', 'type': 'date'}),
            'shelter': forms.Select(attrs={'class': 'paw-select'}),
            'description': forms.Textarea(attrs={'class': 'paw-textarea', 'rows': 3, 'placeholder': 'Detailed description, vendor name, invoice reference, and purpose...'}),
            'receipt_document': forms.FileInput(attrs={'class': 'paw-input', 'accept': '.pdf,.png,.jpg,.jpeg,.webp'}),
        }
        labels = {
            'title': 'Expense Title / Purpose *',
            'category': 'Expense Category *',
            'amount': 'Amount (₹) *',
            'expense_date': 'Expense Date *',
            'shelter': 'Shelter Facility *',
            'description': 'Description & Breakdown *',
            'receipt_document': 'Receipt / Invoice Document (Optional)',
        }
        help_texts = {
            'amount': 'Enter amount in Indian Rupees (₹). Must be greater than zero.',
            'receipt_document': 'Upload invoice scan or voucher (PDF, JPG, PNG). Max 10MB.',
        }

    def clean_amount(self):
        amount = self.cleaned_data.get('amount')
        if amount is None or amount <= 0:
            raise forms.ValidationError("Expense amount must be strictly greater than ₹0.00.")
        return amount

    def clean_receipt_document(self):
        doc = self.cleaned_data.get('receipt_document')
        if doc and hasattr(doc, 'size') and doc.size > 10 * 1024 * 1024:
            raise forms.ValidationError("Receipt file size cannot exceed 10MB.")
        return doc


# ==============================================================================
# STAGE 11 & 12 - ADOPTION FOLLOW-UP FORMS
# ==============================================================================

class FollowUpScheduleForm(forms.ModelForm):
    """
    Admin form to schedule a post-adoption follow-up check.
    Only approved or completed adoption applications are eligible.
    """
    class Meta:
        model = FollowUp
        fields = ['application', 'followup_date', 'notes']
        widgets = {
            'application': forms.Select(attrs={'class': 'paw-select'}),
            'followup_date': forms.DateInput(attrs={'class': 'paw-input', 'type': 'date'}),
            'notes': forms.Textarea(attrs={'class': 'paw-textarea', 'rows': 3, 'placeholder': 'Purpose of follow-up (e.g. 30-day vaccination check, behavioral adjustment, diet review)...'}),
        }
        labels = {
            'application': 'Adoption Application & Adopter *',
            'followup_date': 'Scheduled Follow-Up Date *',
            'notes': 'Follow-Up Goals / Initial Instructions *',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Filter applications to those approved or where pet is adopted
        self.fields['application'].queryset = AdoptionApplication.objects.filter(
            status__in=['Approved', 'Completed']
        ).select_related('adopter', 'pet').order_by('-application_id')

    def clean(self):
        cleaned_data = super().clean()
        app = cleaned_data.get('application')
        if not app:
            raise forms.ValidationError("Please select an approved adoption application.")
        return cleaned_data


class FollowUpUpdateForm(forms.ModelForm):
    """
    Admin form to record health status, outcome, rescheduling or completion.
    """
    class Meta:
        model = FollowUp
        fields = ['followup_date', 'status', 'health_status', 'notes', 'outcome']
        widgets = {
            'followup_date': forms.DateInput(attrs={'class': 'paw-input', 'type': 'date'}),
            'status': forms.Select(attrs={'class': 'paw-select'}),
            'health_status': forms.Select(attrs={'class': 'paw-select'}),
            'notes': forms.Textarea(attrs={'class': 'paw-textarea', 'rows': 3}),
            'outcome': forms.Textarea(attrs={'class': 'paw-textarea', 'rows': 3, 'placeholder': 'Summary outcome of the visit/call, veterinarian comments, and action items...'}),
        }
        labels = {
            'followup_date': 'Follow-Up Date *',
            'status': 'Follow-Up Lifecycle Status *',
            'health_status': 'Observed Pet Health Status *',
            'notes': 'Observations & Environmental Notes *',
            'outcome': 'Final Outcome / Resolutions',
        }


class UserProfileUpdateForm(forms.Form):
    """
    Form allowing users to update their personal information and profile photograph.
    Username and role remain strictly read-only and unmodifiable.
    """
    first_name = forms.CharField(
        max_length=50,
        required=True,
        label="First Name *",
        widget=forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'First Name'})
    )
    last_name = forms.CharField(
        max_length=50,
        required=True,
        label="Last Name *",
        widget=forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'Last Name'})
    )
    email = forms.EmailField(
        required=True,
        label="Email Address *",
        widget=forms.EmailInput(attrs={'class': 'paw-input', 'placeholder': 'Email Address'})
    )
    phone = forms.CharField(
        max_length=20,
        required=False,
        label="Phone Number",
        widget=forms.TextInput(attrs={'class': 'paw-input', 'placeholder': 'e.g. +91 98765 43210'})
    )
    address = forms.CharField(
        required=False,
        label="Residential Address",
        widget=forms.Textarea(attrs={'class': 'paw-textarea', 'rows': 3, 'placeholder': 'Current Residential Address'})
    )
    profile_photo = forms.ImageField(
        required=False,
        label="Upload New Photograph",
        widget=forms.FileInput(attrs={'class': 'paw-file-input', 'accept': 'image/*'})
    )
    remove_photo = forms.BooleanField(
        required=False,
        label="Remove current photograph",
        widget=forms.CheckboxInput(attrs={'class': 'paw-checkbox'})
    )

    def clean_profile_photo(self):
        photo = self.cleaned_data.get('profile_photo')
        if photo:
            # 5 MB max size limit
            max_size = 5 * 1024 * 1024
            if photo.size > max_size:
                raise forms.ValidationError("Profile photograph file size cannot exceed 5 MB.")
            # Validate actual image using Pillow
            try:
                from PIL import Image
                img = Image.open(photo)
                img.verify()
            except Exception:
                raise forms.ValidationError("Please upload a valid image file (JPEG, PNG, WebP, or GIF).")
        return photo











