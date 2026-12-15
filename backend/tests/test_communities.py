"""Communautés : vérification par email / carte et visibilité des trajets."""
import shutil
import tempfile
from datetime import timedelta
from io import BytesIO

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from PIL import Image
from rest_framework.test import APITestCase

from accounts.models import User
from communities.models import Community, EmailVerification, Membership, University

PASSWORD = "Moov!2026secure"
TMP_PRIVATE = tempfile.mkdtemp()


def card_file():
    buf = BytesIO()
    Image.new("RGB", (60, 40), "white").save(buf, "JPEG")
    return SimpleUploadedFile("carte.jpg", buf.getvalue(), content_type="image/jpeg")


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", DEBUG=True)
class CommunityTests(APITestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP_PRIVATE, ignore_errors=True)

    def setUp(self):
        self.uca = University.objects.get(short_name="UCA")
        self.ensa_mkch = Community.objects.get(university=self.uca, short_name="ENSA", city="Marrakech")
        self.ensa_safi = Community.objects.get(university=self.uca, short_name="ENSA", city="Safi")
        self.emi = Community.objects.get(short_name="EMI")

    def login(self, email):
        User.objects.create_user(email=email, password=PASSWORD, first_name="Test", last_name="User")
        res = self.client.post("/api/auth/login/", {"email": email, "password": PASSWORD}, format="json")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")
        return User.objects.get(email=email)

    def verify_by_email(self, community, school_email):
        res = self.client.post(f"/api/communities/{community.id}/request-code/", {"email": school_email}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        return self.client.post(
            f"/api/communities/{community.id}/confirm-code/",
            {"email": school_email, "code": res.data["dev_code"]}, format="json",
        )

    # --- Données de base
    def test_schools_are_seeded_and_searchable(self):
        res = self.client.get("/api/communities/", {"search": "ensa"})
        self.assertEqual(res.status_code, 200)
        self.assertGreaterEqual(len(res.data), 10)
        self.assertTrue(all("ENSA" in c["short_name"] for c in res.data))

    # --- Vérification par email
    def test_email_verification_flow(self):
        user = self.login("salma@gmail.com")
        res = self.verify_by_email(self.ensa_mkch, "salma.idrissi@edu.uca.ac.ma")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["status"], "verified")
        self.assertTrue(res.data["is_active"])
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("salma.idrissi@edu.uca.ac.ma", mail.outbox[0].to)
        # Le code n'est jamais stocké en clair
        self.assertNotIn(res.data["school_email"], EmailVerification.objects.first().code_hash)
        # Badge sur le profil public
        me = self.client.get("/api/me/").data
        self.assertEqual(me["communities"][0]["label"], "ENSA Marrakech")
        self.assertEqual(self.client.get(f"/api/users/{user.id}/").data["communities"][0]["university"], "UCA")

    def test_wrong_domain_is_refused(self):
        self.login("a@gmail.com")
        res = self.client.post(f"/api/communities/{self.ensa_mkch.id}/request-code/", {"email": "a@gmail.com"}, format="json")
        self.assertEqual(res.status_code, 400)
        res = self.client.post(f"/api/communities/{self.ensa_mkch.id}/request-code/", {"email": "a@fakeuca.ac.ma"}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_wrong_code_and_attempt_limit(self):
        self.login("b@gmail.com")
        self.client.post(f"/api/communities/{self.ensa_mkch.id}/request-code/", {"email": "b@uca.ac.ma"}, format="json")
        for _ in range(EmailVerification.MAX_ATTEMPTS):
            res = self.client.post(f"/api/communities/{self.ensa_mkch.id}/confirm-code/",
                                   {"email": "b@uca.ac.ma", "code": "000000"}, format="json")
            self.assertEqual(res.status_code, 400)
        res = self.client.post(f"/api/communities/{self.ensa_mkch.id}/confirm-code/",
                               {"email": "b@uca.ac.ma", "code": "000000"}, format="json")
        self.assertIn("Trop d", str(res.data))

    def test_expired_code(self):
        self.login("c@gmail.com")
        res = self.client.post(f"/api/communities/{self.ensa_mkch.id}/request-code/", {"email": "c@uca.ac.ma"}, format="json")
        EmailVerification.objects.update(created_at=timezone.now() - timedelta(minutes=16))
        res = self.client.post(f"/api/communities/{self.ensa_mkch.id}/confirm-code/",
                               {"email": "c@uca.ac.ma", "code": res.data["dev_code"]}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_code_rate_limit(self):
        self.login("d@gmail.com")
        for i in range(3):
            self.client.post(f"/api/communities/{self.ensa_mkch.id}/request-code/", {"email": "d@uca.ac.ma"}, format="json")
        res = self.client.post(f"/api/communities/{self.ensa_mkch.id}/request-code/", {"email": "d@uca.ac.ma"}, format="json")
        self.assertEqual(res.status_code, 429)

    # --- Vérification par carte
    def test_card_flow_and_private_storage(self):
        from communities import models as cm

        # Stockage temporaire pour le test (évite d'écrire dans private_media/)
        saved = dict(cm.private_storage.__dict__)
        cm.private_storage.__dict__.update(base_location=TMP_PRIVATE, location=TMP_PRIVATE)
        self.addCleanup(lambda: (cm.private_storage.__dict__.clear(), cm.private_storage.__dict__.update(saved)))
        self.login("e@gmail.com")
        res = self.client.post(f"/api/communities/{self.emi.id}/card/", {"card": card_file()}, format="multipart")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["status"], "pending")
        self.assertTrue(res.data["has_card"])
        membership = Membership.objects.get()
        # La photo n'est pas accessible publiquement via /media/
        self.assertEqual(self.client.get(f"/media/{membership.card_image.name}").status_code, 404)
        # Validation par l'admin : photo supprimée
        membership.mark_verified(Membership.Method.CARD)
        membership.save()
        self.assertFalse(Membership.objects.get().card_image)
        self.assertEqual(self.client.get("/api/communities/mine/").data[0]["status"], "verified")

    # --- Visibilité des trajets
    def test_trip_visibility(self):
        def trip_payload(**kw):
            data = {
                "departure_city": "Marrakech", "arrival_city": "Benguerir",
                "departure_time": (timezone.now() + timedelta(days=2)).isoformat(),
                "seats_total": 3, "price_per_seat": "40.00",
            }
            data.update(kw)
            return data

        # Conducteur non vérifié : ne peut rien publier
        self.login("driver@gmail.com")
        res = self.client.post("/api/trips/", trip_payload(), format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("community_id", res.data)
        self.verify_by_email(self.ensa_mkch, "driver@uca.ac.ma")
        # Même s'il demande « public », le trajet est réservé à son école
        trip = self.client.post("/api/trips/", trip_payload(visibility="public"), format="json")
        self.assertEqual(trip.status_code, 201, trip.data)
        self.assertEqual(trip.data["community"]["label"], "ENSA Marrakech")
        self.assertEqual(trip.data["visibility"], "school")
        # Impossible de publier pour une école dont on n'est pas membre
        other = self.client.post("/api/trips/", trip_payload(community_id=self.emi.id), format="json")
        self.assertEqual(other.status_code, 400)
        self.assertEqual(self.client.get("/api/trips/").data["count"], 1)  # le conducteur voit le sien

        # Visiteur sans compte : rien
        self.client.credentials()
        self.assertEqual(self.client.get("/api/trips/").status_code, 401)
        self.assertEqual(self.client.get(f"/api/trips/{trip.data['id']}/").status_code, 401)

        # Inscrit mais pas encore vérifié : rien
        self.login("new@gmail.com")
        self.assertEqual(self.client.get("/api/trips/").data["count"], 0)

        # ENSA Safi (même université UCA, autre école) : ne voit pas, ne peut pas réserver
        self.login("safi@gmail.com")
        self.verify_by_email(self.ensa_safi, "safi@uca.ac.ma")
        self.assertEqual(self.client.get("/api/trips/").data["count"], 0)
        self.assertEqual(self.client.get(f"/api/trips/{trip.data['id']}/").status_code, 404)
        res = self.client.post("/api/bookings/", {"trip_id": trip.data["id"]}, format="json")
        self.assertEqual(res.status_code, 400)

        # Camarade de l'ENSA Marrakech : voit et réserve
        self.login("mate@gmail.com")
        self.verify_by_email(self.ensa_mkch, "mate@edu.uca.ac.ma")
        self.assertEqual(self.client.get("/api/trips/").data["count"], 1)
        self.assertEqual(self.client.post("/api/bookings/", {"trip_id": trip.data["id"]}, format="json").status_code, 201)

    def test_leave_community(self):
        self.login("f@gmail.com")
        self.verify_by_email(self.ensa_mkch, "f@uca.ac.ma")
        self.assertEqual(self.client.post(f"/api/communities/{self.ensa_mkch.id}/leave/").status_code, 204)
        self.assertEqual(self.client.get("/api/communities/mine/").data, [])

    @override_settings(DEBUG=False, EMAIL_CONFIGURED=False)
    def test_no_smtp_in_production_is_reported(self):
        """Sans serveur SMTP en production : erreur claire, pas de faux « code envoyé »."""
        self.login("nosmtp@gmail.com")
        res = self.client.post(f"/api/communities/{self.ensa_mkch.id}/request-code/",
                               {"email": "nosmtp@uca.ac.ma"}, format="json")
        self.assertEqual(res.status_code, 503)
        self.assertIn("carte étudiant", res.data["detail"])

    @override_settings(DEBUG=False, EMAIL_CONFIGURED=True)
    def test_code_sent_in_production_without_dev_code(self):
        self.login("prod@gmail.com")
        res = self.client.post(f"/api/communities/{self.ensa_mkch.id}/request-code/",
                               {"email": "prod@uca.ac.ma"}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertNotIn("dev_code", res.data)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["prod@uca.ac.ma"])
