"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from djangoapp import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.home, name='home'),
    path('about/', views.about_view, name='about'),
    path('contact/', views.contact_view, name='contact'),
    path('profile/', views.user_profile_view, name='user_profile'),
    # Stage 5 - Pet Management Routes
    path('pets/', views.pet_list_view, name='pet_list'),
    path('pets/live-search/', views.pet_live_search_api, name='pet_live_search_api'),
    path('pets/add/', views.pet_create_view, name='pet_create'),
    path('pets/<int:pet_id>/', views.pet_detail_view, name='pet_detail'),
    path('pets/<int:pet_id>/edit/', views.pet_update_view, name='pet_edit'),
    path('pets/<int:pet_id>/delete/', views.pet_delete_view, name='pet_delete'),
    path('pets/<int:pet_id>/photo/upload/', views.pet_photo_upload_view, name='pet_photo_upload'),
    path('pets/photo/<int:photo_id>/delete/', views.pet_photo_delete_view, name='pet_photo_delete'),
    path('pets/<int:pet_id>/health/add/', views.pet_health_create_view, name='pet_health_create'),
    path('pets/health/<int:health_id>/edit/', views.pet_health_update_view, name='pet_health_edit'),
    path('pets/health/<int:health_id>/delete/', views.pet_health_delete_view, name='pet_health_delete'),
    path('pets/<int:pet_id>/certificates/upload/', views.pet_document_upload_view, name='pet_document_upload'),
    path('pet-documents/<int:doc_id>/download/', views.pet_document_download_view, name='pet_document_download'),
    path('pet-documents/<int:doc_id>/delete/', views.pet_document_delete_view, name='pet_document_delete'),

    # Stage 6 - Adoption Management Routes
    path('pets/<int:pet_id>/apply/', views.adoption_apply_view, name='adoption_apply'),
    path('my-applications/', views.my_applications_view, name='my_applications'),
    path('my-applications/<int:application_id>/', views.application_detail_view, name='application_detail'),
    path('my-applications/<int:application_id>/cancel/', views.application_cancel_view, name='application_cancel'),
    path('admin-manage/adoptions/', views.admin_adoption_list_view, name='admin_adoption_list'),
    path('admin-manage/adoptions/<int:application_id>/', views.admin_adoption_detail_view, name='admin_adoption_detail'),
    path('admin-manage/adoptions/<int:application_id>/payment/', views.admin_record_payment_view, name='admin_record_payment'),

    # Stage 7 - Rescue and Surrender Management Routes
    path('surrender/', views.surrender_create_view, name='surrender_pet'),
    path('rescue/', views.rescue_report_create_view, name='report_rescue'),
    path('my-requests/', views.my_requests_view, name='my_requests'),
    path('my-requests/surrender/<int:request_id>/', views.surrender_detail_view, name='surrender_detail'),
    path('my-requests/rescue/<int:report_id>/', views.rescue_detail_view, name='rescue_detail'),
    path('my-requests/surrender/<int:request_id>/cancel/', views.surrender_cancel_view, name='surrender_cancel'),
    path('admin-manage/intake/', views.admin_intake_list_view, name='admin_intake_list'),
    path('admin-manage/intake/surrender/<int:request_id>/', views.admin_surrender_detail_view, name='admin_surrender_detail'),
    path('admin-manage/intake/rescue/<int:report_id>/', views.admin_rescue_detail_view, name='admin_rescue_detail'),
    path('surrender-documents/<int:doc_id>/download/', views.surrender_document_download_view, name='surrender_document_download'),

    # Stage 8 - Volunteer Management Routes
    path('volunteer/', views.volunteer_register_view, name='volunteer_register'),
    path('volunteer/opportunity/<int:activity_id>/join/', views.volunteer_join_request_view, name='volunteer_join_request'),
    path('volunteer/assignment/<int:assignment_id>/withdraw/', views.volunteer_withdraw_request_view, name='volunteer_withdraw_request'),
    path('admin-manage/volunteers/', views.admin_volunteer_list_view, name='admin_volunteer_list'),
    path('admin-manage/volunteers/<int:volunteer_id>/', views.admin_volunteer_detail_view, name='admin_volunteer_detail'),
    path('admin-manage/activities/', views.admin_activity_list_view, name='admin_activity_list'),
    path('admin-manage/activities/create/', views.admin_activity_create_view, name='admin_activity_create'),
    path('admin-manage/activities/<int:activity_id>/', views.admin_activity_detail_view, name='admin_activity_detail'),
    path('admin-manage/activities/<int:activity_id>/edit/', views.admin_activity_edit_view, name='admin_activity_edit'),

    # Stage 9 - Donations and Animal Sponsorship Routes
    path('donate/', views.donate_view, name='donate'),
    path('donations/<int:donation_id>/', views.donation_detail_view, name='donation_detail'),
    path('sponsor/', views.sponsor_browse_view, name='sponsor_browse'),
    path('sponsor/<int:pet_id>/', views.sponsor_pet_view, name='sponsor_pet'),
    path('sponsorships/<int:sponsorship_id>/', views.sponsorship_detail_view, name='sponsorship_detail'),
    path('my-contributions/', views.my_contributions_view, name='my_contributions'),

    # Admin Management for Contributions
    path('admin-manage/donations/', views.admin_donation_list_view, name='admin_donation_list'),
    path('admin-manage/donations/<int:donation_id>/', views.admin_donation_edit_view, name='admin_donation_edit'),
    path('admin-manage/sponsorships/', views.admin_sponsorship_list_view, name='admin_sponsorship_list'),
    path('admin-manage/sponsorships/<int:sponsorship_id>/', views.admin_sponsorship_edit_view, name='admin_sponsorship_edit'),

    # Stage 10 - Finance & Expense Management Routes
    path('admin-manage/finance/', views.finance_dashboard_view, name='finance_dashboard'),
    path('admin-manage/finance/expenses/', views.expense_list_view, name='expense_list'),
    path('admin-manage/finance/expenses/add/', views.expense_create_view, name='expense_create'),
    path('admin-manage/finance/expenses/<int:expense_id>/', views.expense_detail_view, name='expense_detail'),
    path('admin-manage/finance/expenses/<int:expense_id>/edit/', views.expense_edit_view, name='expense_edit'),
    path('admin-manage/finance/expenses/<int:expense_id>/delete/', views.expense_delete_view, name='expense_delete'),
    path('admin-manage/finance/income/', views.income_list_view, name='income_list'),
    path('admin-manage/finance/reports/', views.financial_reports_view, name='financial_reports'),
    path('admin-manage/finance/export/expenses/', views.export_expenses_csv, name='export_expenses_csv'),
    path('admin-manage/finance/export/income/', views.export_income_csv, name='export_income_csv'),
    path('admin-manage/finance/export/summary/', views.export_summary_csv, name='export_summary_csv'),

    # Stage 11 - Adoption Follow-up Routes
    path('admin-manage/follow-ups/', views.follow_up_list_view, name='admin_follow_up_list'),
    path('admin-manage/follow-ups/schedule/', views.follow_up_create_view, name='admin_follow_up_create'),
    path('admin-manage/follow-ups/<int:followup_id>/', views.follow_up_detail_view, name='admin_follow_up_detail'),
    path('my-followups/', views.adopter_follow_up_view, name='my_followups'),

    # Stage 11 - In-App Notification Center Routes
    path('notifications/', views.notification_center_view, name='notification_center'),
    path('notifications/<int:notification_id>/read/', views.notification_mark_read_view, name='notification_mark_read'),
    path('notifications/mark-all-read/', views.notification_mark_all_read_view, name='notification_mark_all_read'),

    # Session Management Route
    path('pets/recently-viewed/clear/', views.clear_recently_viewed_view, name='clear_recently_viewed'),

    # Stage 12 - Admin Advanced Analytics & Reports
    path('admin-manage/reports/', views.admin_reports_analytics_view, name='admin_reports_analytics'),

    path('login/', views.login_view, name='login'),
    path('signup/', views.signup_view, name='signup'),
    path('logout/', views.logout_view, name='logout'),
    path('dashboard/admin/', views.admin_dashboard, name='admin_dashboard'),
    path('dashboard/adopter/', views.adopter_dashboard, name='adopter_dashboard'),
    path('dashboard/pet-owner/', views.pet_owner_dashboard, name='pet_owner_dashboard'),
    path('dashboard/volunteer/', views.volunteer_dashboard, name='volunteer_dashboard'),   
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)


