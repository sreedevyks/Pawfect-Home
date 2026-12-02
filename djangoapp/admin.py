from django.contrib.auth.models import User
from django.contrib.auth.admin import UserAdmin
from django.contrib import admin
from .models import (
    UserProfile,
    Shelter,
    SurrenderRequest,
    RescueReport,
    Pet,
    PetPhoto,
    PetHealth,
    AdoptionApplication,
    Favourite,
    Volunteer,
    VolunteerActivity,
    VolunteerAssignment,
    Donation,
    Sponsorship,
    AdoptionPayment,
    ShelterExpense,
    FollowUp,
    FundraisingCampaign,
)

# Display user roles in the Django Users list
admin.site.unregister(User)

@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = UserAdmin.list_display + ('get_role',)

    def get_role(self, obj):
        try:
            return obj.profile.role
        except UserProfile.DoesNotExist:
            return 'Not Assigned'

    get_role.short_description = 'Role'

@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('profile_id', 'user', 'get_email', 'role', 'phone')
    list_filter = ('role',)
    search_fields = ('user__username', 'user__email', 'phone')

    def get_email(self, obj):
        return obj.user.email

    get_email.short_description = 'Email'


@admin.register(Shelter)
class ShelterAdmin(admin.ModelAdmin):
    list_display = ('shelter_id', 'name', 'contact', 'capacity')
    search_fields = ('name', 'address')


@admin.register(SurrenderRequest)
class SurrenderRequestAdmin(admin.ModelAdmin):
    list_display = ('pet_name', 'species', 'owner', 'status', 'request_date')
    list_filter = ('status', 'species')
    search_fields = ('pet_name', 'owner__username')


@admin.register(RescueReport)
class RescueReportAdmin(admin.ModelAdmin):
    list_display = ('species', 'location', 'status', 'report_date')
    list_filter = ('status', 'species')
    search_fields = ('species', 'location')


@admin.register(Pet)
class PetAdmin(admin.ModelAdmin):
    list_display = ('pet_id', 'name', 'species', 'breed', 'age', 'gender', 'status')
    list_filter = ('species', 'gender', 'status', 'intake_source')
    search_fields = ('name', 'breed', 'species')


@admin.register(PetPhoto)
class PetPhotoAdmin(admin.ModelAdmin):
    list_display = ('pet',)
    search_fields = ('pet__name',)


@admin.register(PetHealth)
class PetHealthAdmin(admin.ModelAdmin):
    list_display = ('pet',)
    search_fields = ('pet__name',)


@admin.register(AdoptionApplication)
class AdoptionApplicationAdmin(admin.ModelAdmin):
    list_display = ('application_id', 'adopter', 'pet', 'status', 'application_date')
    list_filter = ('status',)
    search_fields = ('adopter__username', 'pet__name')


@admin.register(Favourite)
class FavouriteAdmin(admin.ModelAdmin):
    list_display = ('user', 'pet', 'created_at')
    search_fields = ('user__username', 'pet__name')


@admin.register(Volunteer)
class VolunteerAdmin(admin.ModelAdmin):
    list_display = ('user', 'status', 'registration_date')
    list_filter = ('status',)
    search_fields = ('user__username', 'skills')


@admin.register(VolunteerActivity)
class VolunteerActivityAdmin(admin.ModelAdmin):
    list_display = ('title', 'activity_date', 'location', 'status')
    list_filter = ('status',)
    search_fields = ('title', 'location')


@admin.register(VolunteerAssignment)
class VolunteerAssignmentAdmin(admin.ModelAdmin):
    list_display = ('volunteer', 'activity', 'completion_status')
    list_filter = ('completion_status',)


@admin.register(Donation)
class DonationAdmin(admin.ModelAdmin):
    list_display = ('donor_name', 'amount', 'payment_method', 'payment_status', 'donation_date')
    list_filter = ('payment_method', 'payment_status')
    search_fields = ('donor_name', 'purpose')


@admin.register(Sponsorship)
class SponsorshipAdmin(admin.ModelAdmin):
    list_display = ('sponsor', 'pet', 'amount', 'frequency', 'status')
    list_filter = ('frequency', 'status')


@admin.register(AdoptionPayment)
class AdoptionPaymentAdmin(admin.ModelAdmin):
    list_display = ('application', 'amount', 'payment_method', 'payment_status')
    list_filter = ('payment_method', 'payment_status')


@admin.register(ShelterExpense)
class ShelterExpenseAdmin(admin.ModelAdmin):
    list_display = ('title', 'shelter', 'category', 'amount', 'expense_date', 'has_receipt')
    list_filter = ('category', 'expense_date', 'shelter')
    search_fields = ('title', 'description')

    def has_receipt(self, obj):
        return bool(obj.receipt_document)
    has_receipt.boolean = True
    has_receipt.short_description = 'Receipt'


@admin.register(FollowUp)
class FollowUpAdmin(admin.ModelAdmin):
    list_display = ('application', 'pet', 'followup_date', 'health_status', 'status')
    list_filter = ('health_status', 'status')


@admin.register(FundraisingCampaign)
class FundraisingCampaignAdmin(admin.ModelAdmin):
    list_display = ('title', 'target_amount', 'start_date', 'end_date', 'status')
    list_filter = ('status',)
    search_fields = ('title',)
