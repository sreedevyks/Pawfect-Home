from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.urls import reverse

from djangoapp.models import (
    UserProfile, Pet, PetHealth, PetHealthDocument, Shelter, RescueReport,
    SurrenderRequest, SurrenderHealthDocument,
    AdoptionApplication, Donation, Sponsorship, Volunteer, VolunteerActivity, VolunteerAssignment, Notification
)
from django.core.files.uploadedfile import SimpleUploadedFile
from djangoapp.forms import SignUpForm
import datetime


class DuplicateUsernameValidationTestCase(TestCase):
    """
    Test suite for Duplicate Username Validation.
    Uses Django's isolated test database - completely isolated from db.sqlite3.
    """
    def setUp(self):
        # Create an existing test user in the isolated test database
        self.existing_user = User.objects.create_user(
            username='existinguser',
            password='TestPassword123!',
            email='existing@example.com',
            first_name='Existing',
            last_name='User'
        )
        UserProfile.objects.create(
            user=self.existing_user,
            role='Adopter',
            phone='1234567890',
            address='123 Test Lane'
        )

    def test_duplicate_username_rejected_in_form(self):
        """1 & 2. Existing username displays the exact requested error and is invalid."""
        form_data = {
            'username': 'existinguser',
            'first_name': 'New',
            'last_name': 'Person',
            'email': 'new@example.com',
            'phone': '9876543210',
            'address': '456 Another St',
            'role': 'Adopter',
            'password1': 'NewPassword123!',
            'password2': 'NewPassword123!',
        }
        form = SignUpForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn('username', form.errors)
        expected_msg = "This username already exists. Please choose another username."
        self.assertIn(expected_msg, form.errors['username'])

    def test_duplicate_username_case_insensitive_rejected(self):
        """Case variations also trigger the exact error."""
        form_data = {
            'username': 'ExistingUser',
            'first_name': 'New',
            'last_name': 'Person',
            'email': 'new2@example.com',
            'phone': '9876543210',
            'address': '456 Another St',
            'role': 'Volunteer',
            'password1': 'NewPassword123!',
            'password2': 'NewPassword123!',
        }
        form = SignUpForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn('username', form.errors)
        expected_msg = "This username already exists. Please choose another username."
        self.assertIn(expected_msg, form.errors['username'])

    def test_duplicate_registration_prevented_in_view(self):
        """3 & 4. No duplicate User or UserProfile record is created."""
        initial_user_count = User.objects.count()
        initial_profile_count = UserProfile.objects.count()

        client = Client()
        response = client.post(reverse('signup'), {
            'username': 'existinguser',
            'first_name': 'Duplicate',
            'last_name': 'Attempt',
            'email': 'duplicate@example.com',
            'phone': '1112223333',
            'address': 'Nowhere',
            'role': 'Adopter',
            'password1': 'StrongPass123!',
            'password2': 'StrongPass123!',
        }, follow=True)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.count(), initial_user_count)
        self.assertEqual(UserProfile.objects.count(), initial_profile_count)

        # Check that error is in response HTML directly
        content = response.content.decode('utf-8')
        expected_msg = "This username already exists. Please choose another username."
        self.assertIn(expected_msg, content)

    def test_unique_username_registration_succeeds(self):
        """5 & 6. Registration with a unique username succeeds and creates User + UserProfile."""
        initial_user_count = User.objects.count()
        initial_profile_count = UserProfile.objects.count()

        client = Client()
        response = client.post(reverse('signup'), {
            'username': 'brandnewuniqueuser',
            'first_name': 'Unique',
            'last_name': 'User',
            'email': 'unique@example.com',
            'phone': '9998887777',
            'address': '789 Unique Ave',
            'role': 'Volunteer',
            'password1': 'SecurePass123!',
            'password2': 'SecurePass123!',
        }, follow=True)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.count(), initial_user_count + 1)
        self.assertEqual(UserProfile.objects.count(), initial_profile_count + 1)
        new_user = User.objects.get(username='brandnewuniqueuser')
        self.assertEqual(new_user.email, 'unique@example.com')
        self.assertEqual(new_user.profile.role, 'Volunteer')
        self.assertEqual(new_user.profile.phone, '9998887777')


class PetBrowsingAndLiveSearchTestCase(TestCase):
    """
    Test suite for Browse Pets and Fetch API live search preservation.
    """
    def setUp(self):
        self.client = Client()

    def test_browse_pets_page_and_live_search_work(self):
        """Browse pets page loads properly and Fetch API live search returns JSON."""
        # 1. Browse Pets page loads successfully
        r_browse = self.client.get(reverse('pet_list'))
        self.assertEqual(r_browse.status_code, 200)
        content = r_browse.content.decode('utf-8')
        self.assertIn("Meet Our Rescued Friends", content)

        # Verify that the Breed Explorer banner and link are completely removed
        self.assertNotIn("dog-breed-explorer-banner", content)
        self.assertNotIn("Cat &amp; Dog Breed Explorer", content)
        self.assertNotIn("Explore Dog Breeds", content)
        self.assertNotIn("explore-dog-breeds", content)
        self.assertNotIn("explore-breeds", content)

        # 2. Live Pet Search Fetch JSON API continues working
        r_search = self.client.get(reverse('pet_live_search_api'), {'q': 'dog'})
        self.assertEqual(r_search.status_code, 200)
        self.assertEqual(r_search['Content-Type'], 'application/json')
        data = r_search.json()
        self.assertIn('pets', data)
        self.assertIn('count', data)


class RoleBasedAccessControlTestCase(TestCase):
    """
    Comprehensive RBAC verification across all 5 user categories:
    Admin (including superusers with inconsistent profile), Adopter, Pet Owner, Volunteer, and Guest.
    Uses Django's isolated test database - db.sqlite3 is never modified.
    """
    def setUp(self):
        self.password = 'StrongPass123!'

        # Users & Profiles
        self.admin_user = User.objects.create_user(username='rbac_admin', password=self.password, email='admin@paw.org')
        UserProfile.objects.create(user=self.admin_user, role='Admin', phone='9999999991')

        # Superuser with inconsistent UserProfile.role='Adopter'
        self.inconsistent_superuser = User.objects.create_superuser(
            username='rbac_super', password=self.password, email='super@paw.org'
        )
        UserProfile.objects.create(user=self.inconsistent_superuser, role='Adopter')

        self.adopter_user = User.objects.create_user(username='rbac_adopter', password=self.password, email='adopter@paw.org')
        UserProfile.objects.create(user=self.adopter_user, role='Adopter', phone='9999999992', address='10 Adopter St')

        self.pet_owner_user = User.objects.create_user(username='rbac_owner', password=self.password, email='owner@paw.org')
        UserProfile.objects.create(user=self.pet_owner_user, role='Pet Owner', phone='9999999993', address='20 Owner Rd')

        self.other_pet_owner = User.objects.create_user(username='rbac_owner2', password=self.password, email='owner2@paw.org')
        UserProfile.objects.create(user=self.other_pet_owner, role='Pet Owner', phone='9999999995', address='21 Owner Rd')

        self.volunteer_user = User.objects.create_user(username='rbac_volunteer', password=self.password, email='vol@paw.org')
        UserProfile.objects.create(user=self.volunteer_user, role='Volunteer', phone='9999999994', address='30 Vol Ln')
        self.volunteer_profile = Volunteer.objects.create(
            user=self.volunteer_user,
            preference='Both',
            skills='Dog walking, feeding',
            availability='Weekends',
            status='Active',
        )
        self.activity = VolunteerActivity.objects.create(
            category='Special Activity',
            title='Weekend Adoption Drive',
            description='Help showcase pets.',
            activity_date=datetime.date.today() + datetime.timedelta(days=5),
            start_time=datetime.time(10, 0),
            end_time=datetime.time(14, 0),
            capacity=5,
            status='Upcoming',
        )

        # Shelter & Pets
        self.shelter = Shelter.objects.create(
            name='Pawfect Test Sanctuary',
            address='24 Test Cross',
            contact='9778289714',
            capacity=50,
        )
        self.rescue_available = RescueReport.objects.create(
            species='Dog',
            description='Friendly golden pup found near park',
            location='Park Avenue',
            status='Rescued',
        )
        self.pet_available = Pet.objects.create(
            shelter=self.shelter,
            rescue_report=self.rescue_available,
            name='Bella',
            species='Dog',
            breed='Golden Retriever',
            age=2.0,
            gender='Female',
            description='Very sweet and playful secret shelter details.',
            intake_source='Rescue',
            intake_date=datetime.date.today(),
            adoption_fee=1500.00,
            status='Available for adoption',
        )

        self.rescue_adopted = RescueReport.objects.create(
            species='Cat',
            description='Calm tabby rescued',
            location='Lake View',
            status='Rescued',
        )
        self.pet_adopted = Pet.objects.create(
            shelter=self.shelter,
            rescue_report=self.rescue_adopted,
            name='Milo',
            species='Cat',
            breed='Tabby',
            age=3.0,
            gender='Male',
            description='Already happily adopted.',
            intake_source='Rescue',
            intake_date=datetime.date.today(),
            adoption_fee=800.00,
            status='Adopted',
        )

    def _adoption_payload(self):
        return {
            'applicant_name': 'Test Applicant',
            'email': 'test@paw.org',
            'phone': '9876543210',
            'address': '123 Pet Friendly St',
            'occupation': 'Engineer',
            'accommodation_type': 'Own House',
            'pets_allowed': 'Yes',
            'previous_pet_experience': 'Experienced pet parent',
            'current_pets': 'None',
            'reason': 'I want to offer a loving forever home.',
            'care_plan': 'Daily walks, nutritious food, and regular vet visits.',
        }

    def _surrender_payload(self):
        return {
            'pet_name': 'Rocky',
            'species': 'Dog',
            'breed': 'Beagle',
            'age': '3.0',
            'gender': 'Male',
            'reason': 'Relocating overseas and unable to transport.',
            'vaccination_status': 'Fully Vaccinated',
            'vaccines_received': 'Rabies, DHPP',
            'medical_details': 'Vaccinated last month.',
            'owner_phone': '9999999993',
            'owner_address': '20 Owner Rd',
        }

    def _donation_payload(self):
        return {
            'purpose': 'General Shelter Support',
            'donor_name': 'Kind Donor',
            'amount': '500.00',
            'payment_method': 'UPI',
            'transaction_reference': 'UPI123456',
            'message': 'Keep up the good work!',
        }

    def _sponsorship_payload(self):
        return {
            'sponsor_name': 'Kind Sponsor',
            'amount': '1000.00',
            'frequency': 'Monthly',
            'payment_method': 'UPI',
            'transaction_reference': 'SPONUPI99',
            'message': 'For treats and toys!',
        }

    # ------------------------------------------------------------------
    # TEST 1: ADMIN (and Superuser with inconsistent UserProfile.role)
    # ------------------------------------------------------------------
    def test_1_admin_management_allowed_and_personal_actions_blocked(self):
        for admin_account in (self.admin_user, self.inconsistent_superuser):
            c = Client()
            self.assertTrue(c.login(username=admin_account.username, password=self.password))

            # Allowed admin views
            for url_name in (
                'admin_dashboard', 'pet_create', 'admin_intake_list',
                'admin_adoption_list', 'admin_donation_list', 'admin_sponsorship_list',
                'admin_volunteer_list', 'admin_activity_list', 'finance_dashboard',
                'admin_follow_up_list', 'admin_reports_analytics',
            ):
                resp = c.get(reverse(url_name))
                self.assertEqual(resp.status_code, 200, f"{admin_account.username} failed {url_name}")

            # Can view pet_detail and see Admin controls, NOT Apply/Sponsor buttons
            r_detail = c.get(reverse('pet_detail', args=[self.pet_available.pet_id]))
            self.assertEqual(r_detail.status_code, 200)
            detail_html = r_detail.content.decode('utf-8')
            self.assertIn('Edit Pet', detail_html)
            self.assertNotIn('Apply for Adoption', detail_html)
            self.assertNotIn(f'Sponsor {self.pet_available.name}', detail_html)

            # Navbar & Homepage hide Surrender Pet, Donate, Sponsor an Animal
            r_home = c.get(reverse('home'))
            home_html = r_home.content.decode('utf-8')
            self.assertNotIn(reverse('surrender_pet'), home_html)
            self.assertNotIn(reverse('donate'), home_html)
            self.assertNotIn(reverse('sponsor_browse'), home_html)
            self.assertIn(reverse('admin_intake_list'), home_html)

            # Personal Adoption, Sponsorship, Donation, Surrender GET & POST blocked (redirected, no 403 crash, no DB mutation)
            init_apps = AdoptionApplication.objects.count()
            r_adopt_get = c.get(reverse('adoption_apply', args=[self.pet_available.pet_id]))
            r_adopt_post = c.post(reverse('adoption_apply', args=[self.pet_available.pet_id]), self._adoption_payload())
            self.assertEqual(r_adopt_get.status_code, 302)
            self.assertEqual(r_adopt_post.status_code, 302)
            self.assertEqual(AdoptionApplication.objects.count(), init_apps)

            init_spon = Sponsorship.objects.count()
            r_spon_browse = c.get(reverse('sponsor_browse'))
            r_spon_get = c.get(reverse('sponsor_pet', args=[self.pet_available.pet_id]))
            r_spon_post = c.post(reverse('sponsor_pet', args=[self.pet_available.pet_id]), self._sponsorship_payload())
            self.assertEqual(r_spon_browse.status_code, 302)
            self.assertEqual(r_spon_get.status_code, 302)
            self.assertEqual(r_spon_post.status_code, 302)
            self.assertEqual(Sponsorship.objects.count(), init_spon)

            init_don = Donation.objects.count()
            r_don_get = c.get(reverse('donate'))
            r_don_post = c.post(reverse('donate'), self._donation_payload())
            self.assertEqual(r_don_get.status_code, 302)
            self.assertEqual(r_don_post.status_code, 302)
            self.assertEqual(Donation.objects.count(), init_don)

            init_sur = SurrenderRequest.objects.count()
            r_sur_get = c.get(reverse('surrender_pet'))
            r_sur_post = c.post(reverse('surrender_pet'), self._surrender_payload())
            self.assertEqual(r_sur_get.status_code, 302)
            self.assertEqual(r_sur_post.status_code, 302)
            self.assertEqual(SurrenderRequest.objects.count(), init_sur)

    # ------------------------------------------------------------------
    # TEST 2: ADOPTER
    # ------------------------------------------------------------------
    def test_2_adopter_permissions_and_surrender_blocked(self):
        c = Client()
        c.login(username=self.adopter_user.username, password=self.password)

        # Can view pet details & see Apply + Sponsor buttons
        r_detail = c.get(reverse('pet_detail', args=[self.pet_available.pet_id]))
        self.assertEqual(r_detail.status_code, 200)
        html = r_detail.content.decode('utf-8')
        self.assertIn('Apply for Adoption', html)
        self.assertIn(f'Sponsor {self.pet_available.name}', html)

        # Surrender Pet hidden in navbar/home
        r_home = c.get(reverse('home'))
        self.assertNotIn(reverse('surrender_pet'), r_home.content.decode('utf-8'))

        # Can submit Adoption Application, Sponsorship, Donation
        r_app = c.post(reverse('adoption_apply', args=[self.pet_available.pet_id]), self._adoption_payload())
        self.assertEqual(r_app.status_code, 302)
        self.assertTrue(AdoptionApplication.objects.filter(adopter=self.adopter_user, pet=self.pet_available).exists())

        r_spon = c.post(reverse('sponsor_pet', args=[self.pet_available.pet_id]), self._sponsorship_payload())
        self.assertEqual(r_spon.status_code, 302)
        self.assertTrue(Sponsorship.objects.filter(sponsor=self.adopter_user, pet=self.pet_available).exists())

        r_don = c.post(reverse('donate'), self._donation_payload())
        self.assertEqual(r_don.status_code, 302)
        self.assertTrue(Donation.objects.filter(donor=self.adopter_user).exists())

        # Cannot access or POST Surrender Pet
        init_sur = SurrenderRequest.objects.count()
        self.assertEqual(c.get(reverse('surrender_pet')).status_code, 302)
        self.assertEqual(c.post(reverse('surrender_pet'), self._surrender_payload()).status_code, 302)
        self.assertEqual(SurrenderRequest.objects.count(), init_sur)

        # Cannot access Admin Dashboard
        self.assertEqual(c.get(reverse('admin_dashboard')).status_code, 302)

    # ------------------------------------------------------------------
    # TEST 3: PET OWNER
    # ------------------------------------------------------------------
    def test_3_pet_owner_permissions_including_surrender_and_adoption(self):
        c = Client()
        c.login(username=self.pet_owner_user.username, password=self.password)

        # Can see Surrender Pet in navbar & home
        r_home = c.get(reverse('home'))
        self.assertIn(reverse('surrender_pet'), r_home.content.decode('utf-8'))

        # Can view pet details, adopt, sponsor, donate
        self.assertEqual(c.get(reverse('pet_detail', args=[self.pet_available.pet_id])).status_code, 200)
        self.assertEqual(c.get(reverse('adoption_apply', args=[self.pet_available.pet_id])).status_code, 200)
        c.post(reverse('adoption_apply', args=[self.pet_available.pet_id]), self._adoption_payload())
        self.assertTrue(AdoptionApplication.objects.filter(adopter=self.pet_owner_user, pet=self.pet_available).exists())

        c.post(reverse('sponsor_pet', args=[self.pet_available.pet_id]), self._sponsorship_payload())
        self.assertTrue(Sponsorship.objects.filter(sponsor=self.pet_owner_user).exists())

        c.post(reverse('donate'), self._donation_payload())
        self.assertTrue(Donation.objects.filter(donor=self.pet_owner_user).exists())

        # Can open & submit Surrender Request and view own status
        self.assertEqual(c.get(reverse('surrender_pet')).status_code, 200)
        c.post(reverse('surrender_pet'), self._surrender_payload())
        sur = SurrenderRequest.objects.get(owner=self.pet_owner_user, pet_name='Rocky')
        r_my_req = c.get(reverse('my_requests'))
        self.assertEqual(r_my_req.status_code, 200)
        self.assertIn('Rocky', r_my_req.content.decode('utf-8'))
        self.assertEqual(c.get(reverse('surrender_detail', args=[sur.request_id])).status_code, 200)

        # Ownership: another Pet Owner cannot view this surrender detail
        c2 = Client()
        c2.login(username=self.other_pet_owner.username, password=self.password)
        self.assertEqual(c2.get(reverse('surrender_detail', args=[sur.request_id])).status_code, 404)

    # ------------------------------------------------------------------
    # TEST 4: VOLUNTEER
    # ------------------------------------------------------------------
    def test_4_volunteer_permissions_and_surrender_blocked(self):
        c = Client()
        c.login(username=self.volunteer_user.username, password=self.password)

        # Can browse full pet detail, apply for adoption, sponsor, donate
        self.assertEqual(c.get(reverse('pet_detail', args=[self.pet_available.pet_id])).status_code, 200)
        c.post(reverse('adoption_apply', args=[self.pet_available.pet_id]), self._adoption_payload())
        self.assertTrue(AdoptionApplication.objects.filter(adopter=self.volunteer_user, pet=self.pet_available).exists())

        c.post(reverse('sponsor_pet', args=[self.pet_available.pet_id]), self._sponsorship_payload())
        self.assertTrue(Sponsorship.objects.filter(sponsor=self.volunteer_user).exists())

        c.post(reverse('donate'), self._donation_payload())
        self.assertTrue(Donation.objects.filter(donor=self.volunteer_user).exists())

        # Can access volunteer dashboard & join activity
        r_vd = c.get(reverse('volunteer_dashboard'))
        self.assertEqual(r_vd.status_code, 200)
        self.assertIn('Weekend Adoption Drive', r_vd.content.decode('utf-8'))
        self.assertEqual(c.get(reverse('volunteer_join_request', args=[self.activity.activity_id])).status_code, 200)

        # Cannot see or submit surrender requests
        r_home = c.get(reverse('home'))
        self.assertNotIn(reverse('surrender_pet'), r_home.content.decode('utf-8'))
        init_sur = SurrenderRequest.objects.count()
        self.assertEqual(c.get(reverse('surrender_pet')).status_code, 302)
        self.assertEqual(c.post(reverse('surrender_pet'), self._surrender_payload()).status_code, 302)
        self.assertEqual(SurrenderRequest.objects.count(), init_sur)

    # ------------------------------------------------------------------
    # TEST 5 & 6: GUEST RESTRICTIONS, MINIMAL PET LISTING, AJAX, LOGIN NEXT REDIRECT
    # ------------------------------------------------------------------
    def test_5_guest_access_restrictions_and_login_next_flow(self):
        c = Client()

        # Public pages accessible
        self.assertEqual(c.get(reverse('home')).status_code, 200)
        self.assertEqual(c.get(reverse('about')).status_code, 200)
        self.assertEqual(c.get(reverse('contact')).status_code, 200)

        # Navbar & Home hide restricted options from Guest
        home_html = c.get(reverse('home')).content.decode('utf-8')
        self.assertNotIn(reverse('surrender_pet'), home_html)
        self.assertNotIn(reverse('donate'), home_html)
        self.assertNotIn(reverse('sponsor_browse'), home_html)

        # Basic Pet Listing shows ONLY name and photo, hiding breed/age/desc/fee/status
        r_list = c.get(reverse('pet_list'))
        self.assertEqual(r_list.status_code, 200)
        list_html = r_list.content.decode('utf-8')
        list_body = list_html.split('<script>')[0]
        self.assertIn('Bella', list_body)
        self.assertIn('Log in to View Details', list_body)
        self.assertNotIn('Milo', list_body)  # Adopted pet excluded
        self.assertNotIn('Golden Retriever', list_body)
        self.assertNotIn('secret shelter details', list_body)
        self.assertNotIn('1500.00', list_body)
        self.assertNotIn('Available for adoption', list_body)
        self.assertNotIn('pet-card-badge-pos', list_body)

        # Live search AJAX for Guest exposes ONLY minimal fields (no breed/age/desc/fee/status)
        r_ajax = c.get(reverse('pet_live_search_api'), {'q': 'Bella'})
        self.assertEqual(r_ajax.status_code, 200)
        data = r_ajax.json()
        self.assertTrue(data['restricted'])
        self.assertEqual(data['count'], 1)
        pet_item = data['pets'][0]
        self.assertEqual(set(pet_item.keys()), {'pet_id', 'name', 'image_url', 'detail_url'})
        self.assertEqual(pet_item['name'], 'Bella')

        # Guest cannot probe breed/status via AJAX query params
        r_ajax_probe = c.get(reverse('pet_live_search_api'), {'q': 'Golden'})
        self.assertEqual(r_ajax_probe.json()['count'], 0)

        # Guest clicking pet detail redirects to Login with ?next= and exact friendly message
        from urllib.parse import urlencode
        detail_url = reverse('pet_detail', args=[self.pet_available.pet_id])
        r_det = c.get(detail_url, follow=True)
        self.assertEqual(r_det.redirect_chain[0][0], f"{reverse('login')}?{urlencode({'next': detail_url})}")
        self.assertIn('Please log in or create an account to view full pet details.', r_det.content.decode('utf-8'))

        # After logging in via login POST with `next`, redirects straight to pet_detail
        r_login_follow = c.post(
            f"{reverse('login')}?next={detail_url}",
            {'username': self.adopter_user.username, 'password': self.password, 'next': detail_url},
            follow=True
        )
        self.assertEqual(r_login_follow.status_code, 200)
        self.assertIn('Apply for Adoption', r_login_follow.content.decode('utf-8'))
        self.assertIn('Sponsor Bella', r_login_follow.content.decode('utf-8'))

    def test_6_guest_and_direct_url_post_protections_and_adopted_pet_lock(self):
        c = Client()

        # Guest GET & POST blocked on all protected action URLs
        protected_gets = [
            reverse('adoption_apply', args=[self.pet_available.pet_id]),
            reverse('donate'),
            reverse('sponsor_browse'),
            reverse('sponsor_pet', args=[self.pet_available.pet_id]),
            reverse('surrender_pet'),
            reverse('volunteer_dashboard'),
            reverse('volunteer_join_request', args=[self.activity.activity_id]),
            reverse('my_applications'),
            reverse('my_contributions'),
            reverse('my_requests'),
            reverse('admin_dashboard'),
        ]
        for url in protected_gets:
            resp = c.get(url)
            self.assertEqual(resp.status_code, 302, f"Expected 302 for Guest GET {url}")
            self.assertTrue(resp.url.startswith(reverse('login')), f"Expected login redirect for {url}, got {resp.url}")

        init_don = Donation.objects.count()
        init_spon = Sponsorship.objects.count()
        init_app = AdoptionApplication.objects.count()
        init_sur = SurrenderRequest.objects.count()

        c.post(reverse('donate'), self._donation_payload())
        c.post(reverse('sponsor_pet', args=[self.pet_available.pet_id]), self._sponsorship_payload())
        c.post(reverse('adoption_apply', args=[self.pet_available.pet_id]), self._adoption_payload())
        c.post(reverse('surrender_pet'), self._surrender_payload())

        self.assertEqual(Donation.objects.count(), init_don)
        self.assertEqual(Sponsorship.objects.count(), init_spon)
        self.assertEqual(AdoptionApplication.objects.count(), init_app)
        self.assertEqual(SurrenderRequest.objects.count(), init_sur)

        # Already adopted pet cannot receive new adoption applications
        c.login(username=self.adopter_user.username, password=self.password)
        r_adopted_apply = c.post(reverse('adoption_apply', args=[self.pet_adopted.pet_id]), self._adoption_payload())
        self.assertEqual(r_adopted_apply.status_code, 404)
        self.assertEqual(AdoptionApplication.objects.count(), init_app)

        # Guest logs in via ?next=/surrender/ as Adopter -> gracefully redirected away with friendly message, no 403
        g = Client()
        r_after_login = g.post(
            f"{reverse('login')}?next={reverse('surrender_pet')}",
            {'username': self.adopter_user.username, 'password': self.password, 'next': reverse('surrender_pet')},
            follow=True
        )
        self.assertEqual(r_after_login.status_code, 200)
        self.assertIn('Only registered Pet Owner accounts can submit pet surrender requests.', r_after_login.content.decode('utf-8'))


class FinalThreeEnhancementsTestCase(TestCase):
    """
    Tests for:
    1. Guest Report Stray restriction (UI + direct GET/POST)
    2. Health certificates on Pet Surrender form + Admin review download
    3. Health certificates on Admin Add Pet + Pet Details display & protected download
    """
    def setUp(self):
        self.password = 'StrongPass123!'
        self.admin_user = User.objects.create_user(username='enh_admin', password=self.password)
        UserProfile.objects.create(user=self.admin_user, role='Admin')

        self.owner_user = User.objects.create_user(username='enh_owner', password=self.password)
        UserProfile.objects.create(user=self.owner_user, role='Pet Owner', phone='9999999993', address='20 Owner Rd')

        self.adopter_user = User.objects.create_user(username='enh_adopter', password=self.password)
        UserProfile.objects.create(user=self.adopter_user, role='Adopter')

        self.shelter = Shelter.objects.create(name='Enhancement Shelter', address='123 St', contact='9778289714', capacity=20)
        self.rescue = RescueReport.objects.create(species='Dog', description='Found stray', location='Main Rd', status='Rescued')

    def test_1_guest_report_stray_hidden_and_blocked(self):
        c = Client()
        # Hidden from Guest home and navbar
        r_home = c.get(reverse('home'))
        self.assertNotIn(reverse('report_rescue'), r_home.content.decode('utf-8'))

        # Direct GET & POST blocked for Guest
        r_get = c.get(reverse('report_rescue'))
        self.assertEqual(r_get.status_code, 302)
        self.assertTrue(r_get.url.startswith(reverse('login')))

        init_cnt = RescueReport.objects.count()
        r_post = c.post(reverse('report_rescue'), {
            'species': 'Dog', 'location': 'Park', 'is_injured_or_sick': 'Healthy Stray', 'date_spotted': 'Today'
        })
        self.assertEqual(r_post.status_code, 302)
        self.assertEqual(RescueReport.objects.count(), init_cnt)

        # Allowed for logged-in Adopter
        c.login(username=self.adopter_user.username, password=self.password)
        self.assertEqual(c.get(reverse('report_rescue')).status_code, 200)

    def test_2_surrender_health_certificates_upload_and_admin_download(self):
        c = Client()
        c.login(username=self.owner_user.username, password=self.password)

        pdf_file = SimpleUploadedFile('rabies_cert.pdf', b'%PDF-1.4 test content', content_type='application/pdf')
        bad_file = SimpleUploadedFile('malware.exe', b'MZ...', content_type='application/octet-stream')

        # Invalid file type rejected
        r_bad = c.post(reverse('surrender_pet'), {
            'pet_name': 'Buddy', 'species': 'Dog', 'age': '2.0', 'gender': 'Male',
            'vaccination_status': 'Fully Vaccinated', 'reason': 'Moving',
            'owner_phone': '9999999993', 'owner_address': '20 Owner Rd',
            'vaccination_certificates': [bad_file],
        })
        self.assertEqual(r_bad.status_code, 200)
        self.assertFalse(SurrenderRequest.objects.filter(pet_name='Buddy').exists())

        # Valid PDF upload succeeds
        r_ok = c.post(reverse('surrender_pet'), {
            'pet_name': 'Buddy', 'species': 'Dog', 'age': '2.0', 'gender': 'Male',
            'vaccination_status': 'Fully Vaccinated', 'vaccines_received': 'Rabies',
            'reason': 'Moving', 'owner_phone': '9999999993', 'owner_address': '20 Owner Rd',
            'vaccination_certificates': [pdf_file],
        })
        self.assertEqual(r_ok.status_code, 302)
        sur = SurrenderRequest.objects.get(pet_name='Buddy')
        doc = SurrenderHealthDocument.objects.get(surrender_request=sur)
        self.assertEqual(doc.document_type, 'Vaccination Certificate')

        # Unrelated Adopter cannot download surrender document
        c_adopter = Client()
        c_adopter.login(username=self.adopter_user.username, password=self.password)
        self.assertEqual(c_adopter.get(reverse('surrender_document_download', args=[doc.document_id])).status_code, 302)

        # Admin can view & download
        c_admin = Client()
        c_admin.login(username=self.admin_user.username, password=self.password)
        r_admin_det = c_admin.get(reverse('admin_surrender_detail', args=[sur.request_id]))
        self.assertEqual(r_admin_det.status_code, 200)
        self.assertIn('Vaccination Certificate', r_admin_det.content.decode('utf-8'))
        r_dl = c_admin.get(reverse('surrender_document_download', args=[doc.document_id]))
        self.assertEqual(r_dl.status_code, 200)
        r_dl.close()

        # Clean up stored test file
        doc.file.delete(save=False)

    def test_3_admin_pet_registration_certificates_and_detail_visibility(self):
        c_admin = Client()
        c_admin.login(username=self.admin_user.username, password=self.password)

        cert_pdf = SimpleUploadedFile('pet_vacc.pdf', b'%PDF-1.4 pet cert', content_type='application/pdf')
        r_create = c_admin.post(reverse('pet_create'), {
            'shelter': self.shelter.shelter_id,
            'intake_source': 'Rescue',
            'rescue_report': self.rescue.report_id,
            'name': 'Luna',
            'species': 'Cat',
            'breed': 'Siamese',
            'age': '1.5',
            'gender': 'Female',
            'intake_date': datetime.date.today().strftime('%Y-%m-%d'),
            'adoption_fee': '500.00',
            'status': 'Available for adoption',
            'vaccination_status': 'Fully Vaccinated',
            'vaccines_received': 'FVRCP, Rabies',
            'vaccination_certificates': [cert_pdf],
        })
        self.assertEqual(r_create.status_code, 302)
        pet = Pet.objects.get(name='Luna')
        self.assertTrue(PetHealth.objects.filter(pet=pet, record_type='Vaccination').exists())
        doc = PetHealthDocument.objects.get(pet=pet)

        # Guest cannot download pet certificate
        c_guest = Client()
        r_guest_dl = c_guest.get(reverse('pet_document_download', args=[doc.document_id]))
        self.assertEqual(r_guest_dl.status_code, 302)
        self.assertTrue(r_guest_dl.url.startswith(reverse('login')))

        # Registered Adopter can view on Pet Detail and download
        c_adopter = Client()
        c_adopter.login(username=self.adopter_user.username, password=self.password)
        r_det = c_adopter.get(reverse('pet_detail', args=[pet.pet_id]))
        self.assertEqual(r_det.status_code, 200)
        self.assertIn('Health &amp; Vaccination Certificates', r_det.content.decode('utf-8'))
        self.assertIn('FVRCP, Rabies', r_det.content.decode('utf-8'))
        r_dl = c_adopter.get(reverse('pet_document_download', args=[doc.document_id]))
        self.assertEqual(r_dl.status_code, 200)
        r_dl.close()

        doc.file.delete(save=False)

    def test_4_admin_pet_detail_certificate_upload_and_persistence(self):
        c_admin = Client()
        c_admin.login(username=self.admin_user.username, password=self.password)

        pet = Pet.objects.create(
            shelter=self.shelter,
            rescue_report=self.rescue,
            name='Oscar',
            species='Dog',
            breed='Labrador',
            age=3.0,
            gender='Male',
            intake_source='Rescue',
            intake_date=datetime.date.today(),
            adoption_fee=400.00,
            status='Available for adoption',
        )

        cert_pdf = SimpleUploadedFile('oscar_health.pdf', b'%PDF-1.4 oscar cert', content_type='application/pdf')
        r_up = c_admin.post(reverse('pet_document_upload', args=[pet.pet_id]), {
            'document_type': 'Veterinary Health Certificate',
            'certificate_files': [cert_pdf],
        }, follow=True)
        self.assertEqual(r_up.status_code, 200)
        html = r_up.content.decode('utf-8')
        self.assertIn('Uploaded 1 certificate(s) for Oscar.', html)
        self.assertIn('Veterinary Health Certificate', html)
        self.assertIn('oscar_health.pdf', html)

        # Refresh pet detail page and confirm persistence
        r_refresh = c_admin.get(reverse('pet_detail', args=[pet.pet_id]))
        self.assertEqual(r_refresh.status_code, 200)
        self.assertIn('oscar_health.pdf', r_refresh.content.decode('utf-8'))

        # Non-admin cannot upload
        c_adopter = Client()
        c_adopter.login(username=self.adopter_user.username, password=self.password)
        cert_pdf2 = SimpleUploadedFile('unauth.pdf', b'%PDF-1.4', content_type='application/pdf')
        r_unauth = c_adopter.post(reverse('pet_document_upload', args=[pet.pet_id]), {
            'document_type': 'Vaccination Certificate',
            'certificate_files': [cert_pdf2],
        })
        self.assertEqual(r_unauth.status_code, 302)
        self.assertEqual(PetHealthDocument.objects.filter(pet=pet).count(), 1)

        doc = PetHealthDocument.objects.get(pet=pet)
        doc.file.delete(save=False)


class RoleDashboardsTestCase(TestCase):
    """
    Tests for Adopter Dashboard and Pet Owner Dashboard:
    - Displays only the logged-in user's own records
    - Replaces Under Development placeholder
    - Enforces role-based access control
    """
    def setUp(self):
        self.password = 'StrongPass123!'
        self.adopter = User.objects.create_user(username='dash_adopter', password=self.password, first_name='Alice')
        UserProfile.objects.create(user=self.adopter, role='Adopter')

        self.owner = User.objects.create_user(username='dash_owner', password=self.password, first_name='Bob')
        UserProfile.objects.create(user=self.owner, role='Pet Owner')

        self.shelter = Shelter.objects.create(name='Dash Shelter', address='1 St', contact='9778289714', capacity=10)
        self.rescue = RescueReport.objects.create(species='Dog', description='Stray', location='Park', status='Rescued')
        self.pet = Pet.objects.create(
            shelter=self.shelter, rescue_report=self.rescue, name='Charlie', species='Dog',
            breed='Beagle', age=2.0, gender='Male', intake_source='Rescue',
            intake_date=datetime.date.today(), adoption_fee=500.00, status='Available for adoption'
        )

        # Adopter records
        AdoptionApplication.objects.create(adopter=self.adopter, pet=self.pet, reason='Love dogs', status='Submitted')
        Donation.objects.create(donor=self.adopter, amount=250.00, purpose='Food', payment_method='UPI', payment_status='Received')
        Sponsorship.objects.create(sponsor=self.adopter, pet=self.pet, amount=500.00, frequency='Monthly', payment_method='UPI')

        # Pet Owner records
        SurrenderRequest.objects.create(owner=self.owner, pet_name='Shadow', species='Cat', reason='Allergy', status='Submitted')
        AdoptionApplication.objects.create(adopter=self.owner, pet=self.pet, reason='Second pet', status='Under review')
        Donation.objects.create(donor=self.owner, amount=100.00, purpose='Care', payment_method='Cash', payment_status='Pending')

    def test_adopter_dashboard_displays_own_records(self):
        c = Client()
        c.login(username=self.adopter.username, password=self.password)
        resp = c.get(reverse('adopter_dashboard'))
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode('utf-8')
        self.assertNotIn('In Development', html)
        self.assertNotIn('Favourite', html)
        self.assertIn('Charlie', html)
        self.assertIn('250.00', html)
        self.assertIn('500.00', html)
        self.assertNotIn('Shadow', html)
        self.assertNotIn('100.00', html)
        self.assertIn(reverse('pet_list'), html)
        # Cross-role blocked
        self.assertEqual(c.get(reverse('pet_owner_dashboard')).status_code, 302)

    def test_pet_owner_dashboard_displays_own_records(self):
        c = Client()
        c.login(username=self.owner.username, password=self.password)
        resp = c.get(reverse('pet_owner_dashboard'))
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode('utf-8')
        self.assertNotIn('In Development', html)
        self.assertNotIn('Favourite', html)
        self.assertIn('Shadow', html)
        self.assertIn('Charlie', html)
        self.assertIn('100.00', html)
        self.assertNotIn('250.00', html)
        self.assertIn(reverse('surrender_pet'), html)
        self.assertIn(reverse('pet_list'), html)
        # Cross-role blocked
        self.assertEqual(c.get(reverse('adopter_dashboard')).status_code, 302)


class AdminNotificationsTestCase(TestCase):
    """
    Tests that Admin receives in-app notifications for all 6 user activities:
    Surrender, Rescue, Adoption, Donation, Sponsorship, Volunteer Registration,
    along with unread count, target_url links, and mark-as-read.
    """
    def setUp(self):
        self.password = 'StrongPass123!'
        self.admin = User.objects.create_user(username='notif_admin', password=self.password)
        UserProfile.objects.create(user=self.admin, role='Admin')

        self.owner = User.objects.create_user(username='notif_owner', password=self.password, first_name='Sam')
        UserProfile.objects.create(user=self.owner, role='Pet Owner', phone='9999999993', address='20 Owner Rd')

        self.adopter = User.objects.create_user(username='notif_adopter', password=self.password, first_name='Mia')
        UserProfile.objects.create(user=self.adopter, role='Adopter', phone='9999999992', address='10 Adopter St')

        self.shelter = Shelter.objects.create(name='Notif Shelter', address='1 St', contact='9778289714', capacity=10)
        self.rescue = RescueReport.objects.create(species='Dog', description='Stray', location='Park', status='Rescued')
        self.pet = Pet.objects.create(
            shelter=self.shelter, rescue_report=self.rescue, name='Daisy', species='Dog',
            breed='Poodle', age=2.0, gender='Female', intake_source='Rescue',
            intake_date=datetime.date.today(), adoption_fee=500.00, status='Available for adoption'
        )

    def test_all_six_admin_notifications_and_mark_read(self):
        c_owner = Client()
        c_owner.login(username=self.owner.username, password=self.password)

        # 1. Surrender Request
        c_owner.post(reverse('surrender_pet'), {
            'pet_name': 'Coco', 'species': 'Cat', 'age': '2.0', 'gender': 'Female',
            'vaccination_status': 'Fully Vaccinated', 'reason': 'Moving',
            'owner_phone': '9999999993', 'owner_address': '20 Owner Rd',
        })

        # 2. Rescue Report
        c_owner.post(reverse('report_rescue'), {
            'species': 'Dog', 'location': 'MG Road', 'is_injured_or_sick': 'Healthy Stray',
            'date_spotted': 'Today 9 AM', 'description': 'Needs help',
        })

        c_adopter = Client()
        c_adopter.login(username=self.adopter.username, password=self.password)

        # 3. Adoption Application
        c_adopter.post(reverse('adoption_apply', args=[self.pet.pet_id]), {
            'applicant_name': 'Mia', 'email': 'mia@paw.org', 'phone': '9999999992',
            'address': '10 Adopter St', 'occupation': 'Teacher', 'accommodation_type': 'Own House',
            'pets_allowed': 'Yes', 'previous_pet_experience': 'Experienced pet parent',
            'reason': 'Loving home', 'care_plan': 'Daily walks',
        })

        # 4. Donation
        c_adopter.post(reverse('donate'), {
            'purpose': 'General Shelter Support', 'donor_name': 'Mia', 'amount': '500.00',
            'payment_method': 'UPI', 'transaction_reference': 'UPI999',
        })

        # 5. Sponsorship
        c_adopter.post(reverse('sponsor_pet', args=[self.pet.pet_id]), {
            'sponsor_name': 'Mia', 'amount': '1000.00', 'frequency': 'Monthly',
            'payment_method': 'UPI', 'transaction_reference': 'SPON999',
        })

        # 6. Volunteer Registration
        c_adopter.post(reverse('volunteer_register'), {
            'preference': 'Both', 'skills': 'Dog walking', 'availability': 'Weekends',
        })

        admin_notifs = Notification.objects.filter(recipient=self.admin, is_read=False)
        self.assertEqual(admin_notifs.count(), 6)
        types = set(admin_notifs.values_list('notification_type', flat=True))
        self.assertEqual(types, {'Surrender', 'Rescue', 'Adoption', 'Donation', 'Sponsorship', 'Volunteer'})

        # Verify target_url is populated on all 6
        for n in admin_notifs:
            self.assertTrue(n.target_url and n.target_url.startswith('/'))

        # Admin views notification center and marks one read, then marks all read
        c_admin = Client()
        c_admin.login(username=self.admin.username, password=self.password)
        r_nc = c_admin.get(reverse('notification_center'))
        self.assertEqual(r_nc.status_code, 200)
        self.assertIn('New Pet Surrender Request', r_nc.content.decode('utf-8'))

        first_n = admin_notifs.first()
        c_admin.post(reverse('notification_mark_read', args=[first_n.notification_id]))
        self.assertEqual(Notification.objects.filter(recipient=self.admin, is_read=False).count(), 5)

        c_admin.post(reverse('notification_mark_all_read'))
        self.assertEqual(Notification.objects.filter(recipient=self.admin, is_read=False).count(), 0)


class UserNotificationsTestCase(TestCase):
    """
    Tests that Pet Owners and Adopters receive in-app notifications
    when Admin approves or rejects their surrender requests or adoption applications.
    """
    def setUp(self):
        self.password = 'StrongPass123!'
        self.admin = User.objects.create_user(username='unotif_admin', password=self.password)
        UserProfile.objects.create(user=self.admin, role='Admin')

        self.owner = User.objects.create_user(username='unotif_owner', password=self.password)
        UserProfile.objects.create(user=self.owner, role='Pet Owner')

        self.adopter = User.objects.create_user(username='unotif_adopter', password=self.password)
        UserProfile.objects.create(user=self.adopter, role='Adopter')

        self.shelter = Shelter.objects.create(name='UNotif Shelter', address='1 St', contact='9778289714', capacity=10)
        self.rescue = RescueReport.objects.create(species='Dog', description='Stray', location='Park', status='Rescued')
        self.pet = Pet.objects.create(
            shelter=self.shelter, rescue_report=self.rescue, name='Max', species='Dog',
            breed='Boxer', age=2.0, gender='Male', intake_source='Rescue',
            intake_date=datetime.date.today(), adoption_fee=500.00, status='Available for adoption'
        )
        self.surrender = SurrenderRequest.objects.create(
            owner=self.owner, pet_name='Teddy', species='Dog', reason='Relocation', status='Submitted'
        )
        self.app = AdoptionApplication.objects.create(
            adopter=self.adopter, pet=self.pet, reason='Love dogs', status='Submitted'
        )

    def test_surrender_and_adoption_approval_rejection_notify_correct_users(self):
        c_admin = Client()
        c_admin.login(username=self.admin.username, password=self.password)

        # 1. Admin approves SurrenderRequest -> Pet Owner notified
        c_admin.post(reverse('admin_surrender_detail', args=[self.surrender.request_id]), {
            'action': 'review',
            'status': 'Approved',
            'review_notes': 'Welcome.',
        })
        owner_notifs = Notification.objects.filter(recipient=self.owner)
        self.assertEqual(owner_notifs.count(), 1)
        self.assertEqual(owner_notifs.first().notification_type, 'Surrender')
        self.assertIn('Your surrender request for Teddy has been approved.', owner_notifs.first().message)
        self.assertEqual(owner_notifs.first().target_url, reverse('surrender_detail', args=[self.surrender.request_id]))
        self.assertEqual(Notification.objects.filter(recipient=self.adopter).count(), 0)

        # 2. Admin rejects AdoptionApplication -> Adopter notified
        c_admin.post(reverse('admin_adoption_detail', args=[self.app.application_id]), {
            'action': 'review',
            'status': 'Rejected',
            'review_notes': 'Not a fit.',
        })
        adopter_notifs = Notification.objects.filter(recipient=self.adopter)
        self.assertEqual(adopter_notifs.count(), 1)
        self.assertEqual(adopter_notifs.first().notification_type, 'Adoption')
        self.assertIn('Your adoption application for Max has been rejected.', adopter_notifs.first().message)
        self.assertEqual(adopter_notifs.first().target_url, reverse('application_detail', args=[self.app.application_id]))

        # 3. Each user sees only their own notifications in notification_center
        c_owner = Client()
        c_owner.login(username=self.owner.username, password=self.password)
        r_owner = c_owner.get(reverse('notification_center'))
        self.assertIn('Your surrender request for Teddy has been approved.', r_owner.content.decode('utf-8'))
        self.assertNotIn('Max', r_owner.content.decode('utf-8'))

        c_adopter = Client()
        c_adopter.login(username=self.adopter.username, password=self.password)
        r_adopter = c_adopter.get(reverse('notification_center'))
        self.assertIn('Your adoption application for Max has been rejected.', r_adopter.content.decode('utf-8'))
        self.assertNotIn('Teddy', r_adopter.content.decode('utf-8'))


class VolunteerNotificationsTestCase(TestCase):
    """
    Tests Volunteer notifications only:
    - Registration approval/rejection
    - Activity join request approval/rejection
    - Attendance status change
    - Assigned activity cancellation
    - Only the affected Volunteer is notified
    """
    def setUp(self):
        self.password = 'StrongPass123!'
        self.admin = User.objects.create_user(username='vnotif_admin', password=self.password)
        UserProfile.objects.create(user=self.admin, role='Admin')

        self.vol_user = User.objects.create_user(username='vnotif_vol1', password=self.password)
        UserProfile.objects.create(user=self.vol_user, role='Volunteer')
        self.vol = Volunteer.objects.create(
            user=self.vol_user, preference='Both', skills='Walking', availability='Weekends', status='Pending'
        )

        self.other_vol_user = User.objects.create_user(username='vnotif_vol2', password=self.password)
        UserProfile.objects.create(user=self.other_vol_user, role='Volunteer')
        self.other_vol = Volunteer.objects.create(
            user=self.other_vol_user, preference='Both', skills='Feeding', availability='Weekdays', status='Active'
        )

        self.activity = VolunteerActivity.objects.create(
            category='Special Activity',
            title='Park Adoption Camp',
            description='Camp',
            activity_date=datetime.date.today() + datetime.timedelta(days=3),
            start_time=datetime.time(10, 0),
            end_time=datetime.time(13, 0),
            capacity=5,
            status='Upcoming',
        )

    def test_volunteer_lifecycle_notifications(self):
        c_admin = Client()
        c_admin.login(username=self.admin.username, password=self.password)

        # 1. Approve volunteer registration -> only vol_user notified
        c_admin.post(reverse('admin_volunteer_detail', args=[self.vol.volunteer_id]), {'status': 'Active'})
        self.assertEqual(Notification.objects.filter(recipient=self.vol_user).count(), 1)
        self.assertEqual(Notification.objects.filter(recipient=self.other_vol_user).count(), 0)

        # 2. Volunteer submits join request, Admin approves -> vol_user notified
        assign = VolunteerAssignment.objects.create(volunteer=self.vol, activity=self.activity, completion_status='Pending')
        c_admin.post(reverse('admin_activity_detail', args=[self.activity.activity_id]), {
            'action': 'review_request',
            'assignment_id': assign.assignment_id,
            'decision': 'Approved',
            'admin_response_notes': 'See you there!',
        })
        self.assertEqual(Notification.objects.filter(recipient=self.vol_user).count(), 2)
        self.assertEqual(Notification.objects.filter(recipient=self.other_vol_user).count(), 0)

        # 3. Admin records attendance Completed -> vol_user notified
        c_admin.post(reverse('admin_activity_detail', args=[self.activity.activity_id]), {
            'action': 'record_attendance',
            'assignment_id': assign.assignment_id,
            'attendance_status': 'Completed',
        })
        self.assertEqual(Notification.objects.filter(recipient=self.vol_user).count(), 3)

        # 4. Admin cancels activity -> vol_user notified, unassigned other_vol_user NOT notified
        assign.completion_status = 'Approved'
        assign.save(update_fields=['completion_status'])
        c_admin.post(reverse('admin_activity_detail', args=[self.activity.activity_id]), {
            'action': 'update_activity_status',
            'status': 'Cancelled',
        })
        self.assertEqual(Notification.objects.filter(recipient=self.vol_user).count(), 4)
        self.assertEqual(Notification.objects.filter(recipient=self.other_vol_user).count(), 0)

        # 5. Volunteer sees notifications in notification_center
        c_vol = Client()
        c_vol.login(username=self.vol_user.username, password=self.password)
        r_nc = c_vol.get(reverse('notification_center'))
        self.assertEqual(r_nc.status_code, 200)
        self.assertIn('Volunteer Registration Approved', r_nc.content.decode('utf-8'))
        self.assertIn('Volunteer Activity Cancelled', r_nc.content.decode('utf-8'))
