"""Tests du parcours complet : inscription → publication/réservation → évaluation."""
from datetime import timedelta

from django.core import mail
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import PasswordResetCode, User
from bookings.models import Booking
from communities.models import Community, Membership
from trips.models import Trip
from notifications.models import Notification

PASSWORD = "Moov!2026secure"


class BaseAPITest(APITestCase):
    def register(self, email, first="Amira", last="Test", school=True):
        res = self.client.post("/api/auth/register/", {
            "email": email, "password": PASSWORD, "first_name": first, "last_name": last, "phone": "+212612345678",
            "community_id": self.school().id,
        }, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        if school:
            # MOOV est fermé par école : tout le monde est membre vérifié de la même école.
            membership = Membership.objects.get(user__email=email, community=self.school())
            membership.mark_verified(Membership.Method.EMAIL)
            membership.save()
        return res.data

    def school(self):
        return Community.objects.filter(university__short_name="UM6P").order_by("id").first()

    def auth(self, tokens):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")

    def make_trip(self, **kw):
        data = {
            "departure_city": "Rabat", "departure_place": "Gare Rabat Ville",
            "arrival_city": "Benguerir", "arrival_place": "Campus UM6P",
            "departure_time": (timezone.now() + timedelta(days=2)).isoformat(),
            "seats_total": 3, "price_per_seat": "150.00",
        }
        data.update(kw)
        return self.client.post("/api/trips/", data, format="json")


class AuthTests(BaseAPITest):
    def test_register_login_me(self):
        self.register("amira@um6p.ma")
        res = self.client.post("/api/auth/login/", {"email": "amira@um6p.ma", "password": PASSWORD}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertIn("access", res.data)
        self.auth(res.data)
        me = self.client.get("/api/me/")
        self.assertEqual(me.data["email"], "amira@um6p.ma")
        patch = self.client.patch("/api/me/", {"bio": "Basée à Rabat."}, format="json")
        self.assertEqual(patch.data["bio"], "Basée à Rabat.")

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", DEBUG=True)
    def test_register_requires_student_email_of_the_school(self):
        school = self.school()
        base = {"password": PASSWORD, "first_name": "Sara", "last_name": "B", "community_id": school.id}
        # Email personnel refusé
        res = self.client.post("/api/auth/register/", {**base, "email": "sara@gmail.com"}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("@um6p.ma", str(res.data["email"]))
        # Email d'une autre université refusé
        res = self.client.post("/api/auth/register/", {**base, "email": "sara@uca.ac.ma"}, format="json")
        self.assertEqual(res.status_code, 400)
        # École obligatoire
        res = self.client.post("/api/auth/register/", {**base, "email": "sara@um6p.ma", "community_id": None}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("community_id", res.data)
        # Email étudiant accepté : le code part tout de suite, l'école reste à vérifier
        res = self.client.post("/api/auth/register/", {**base, "email": "Sara@UM6P.ma"}, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertTrue(res.data["school_code"]["sent"])
        self.assertEqual(mail.outbox[0].to, ["sara@um6p.ma"])
        membership = Membership.objects.get(user__email="sara@um6p.ma")
        self.assertEqual(membership.community, school)
        self.assertFalse(membership.is_active)
        # Le code reçu valide l'école
        self.auth(res.data)
        res = self.client.post(f"/api/communities/{school.id}/confirm-code/",
                               {"email": "sara@um6p.ma", "code": res.data["school_code"]["dev_code"]}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        membership.refresh_from_db()
        self.assertTrue(membership.is_active)

    def test_duplicate_email_and_bad_phone(self):
        self.register("a@um6p.ma")
        res = self.client.post("/api/auth/register/", {
            "email": "A@um6p.ma", "password": PASSWORD, "first_name": "x", "last_name": "y",
            "community_id": self.school().id,
        }, format="json")
        self.assertEqual(res.status_code, 400)
        res = self.client.post("/api/auth/register/", {
            "email": "b@um6p.ma", "password": PASSWORD, "first_name": "x", "last_name": "y", "phone": "0612345678",
            "community_id": self.school().id,
        }, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("phone", res.data)

    def test_me_requires_auth(self):
        self.assertEqual(self.client.get("/api/me/").status_code, 401)

    def test_logout_blacklists_refresh(self):
        tokens = self.register("c@um6p.ma")
        self.auth(tokens)
        self.assertEqual(self.client.post("/api/auth/logout/", {"refresh": tokens["refresh"]}, format="json").status_code, 205)
        self.assertEqual(self.client.post("/api/auth/refresh/", {"refresh": tokens["refresh"]}, format="json").status_code, 401)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", DEBUG=True)
class PasswordResetTests(BaseAPITest):
    def ask_code(self, email):
        res = self.client.post("/api/auth/password-reset/", {"email": email}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        return res.data.get("dev_code")

    def test_reset_flow(self):
        tokens = self.register("reset@um6p.ma", school=False)
        mail.outbox.clear()  # l'inscription a déjà envoyé le code de l'école
        code = self.ask_code("Reset@um6p.ma")
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(code, mail.outbox[0].subject)
        # Le code n'est jamais stocké en clair
        self.assertNotEqual(PasswordResetCode.objects.get().code_hash, code)

        new = "Nouveau!2026mdp"
        res = self.client.post("/api/auth/password-reset/confirm/",
                               {"email": "reset@um6p.ma", "code": code, "new_password": new}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        # Ancien mot de passe refusé, nouveau accepté, anciennes sessions fermées
        login = lambda pwd: self.client.post("/api/auth/login/", {"email": "reset@um6p.ma", "password": pwd}, format="json")
        self.assertEqual(login(PASSWORD).status_code, 401)
        self.assertEqual(login(new).status_code, 200)
        self.assertEqual(self.client.post("/api/auth/refresh/", {"refresh": tokens["refresh"]}, format="json").status_code, 401)
        # Le code ne sert qu'une fois
        again = self.client.post("/api/auth/password-reset/confirm/",
                                 {"email": "reset@um6p.ma", "code": code, "new_password": "Encore!2026mdp"}, format="json")
        self.assertEqual(again.status_code, 400)

    def test_unknown_email_reveals_nothing(self):
        res = self.client.post("/api/auth/password-reset/", {"email": "personne@um6p.ma"}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertNotIn("dev_code", res.data)
        self.assertEqual(len(mail.outbox), 0)

    def test_wrong_code_weak_password_and_limits(self):
        self.register("limits@um6p.ma", school=False)
        code = self.ask_code("limits@um6p.ma")
        weak = self.client.post("/api/auth/password-reset/confirm/",
                                {"email": "limits@um6p.ma", "code": code, "new_password": "12345678"}, format="json")
        self.assertEqual(weak.status_code, 400)
        self.assertIn("new_password", weak.data)
        for _ in range(PasswordResetCode.MAX_ATTEMPTS - 1):
            self.client.post("/api/auth/password-reset/confirm/",
                             {"email": "limits@um6p.ma", "code": "000000", "new_password": "Nouveau!2026mdp"}, format="json")
        blocked = self.client.post("/api/auth/password-reset/confirm/",
                                   {"email": "limits@um6p.ma", "code": code, "new_password": "Nouveau!2026mdp"}, format="json")
        self.assertIn("Trop d", str(blocked.data))
        # Code expiré
        PasswordResetCode.objects.all().delete()
        code = self.ask_code("limits@um6p.ma")
        PasswordResetCode.objects.update(created_at=timezone.now() - timedelta(minutes=16))
        expired = self.client.post("/api/auth/password-reset/confirm/",
                                   {"email": "limits@um6p.ma", "code": code, "new_password": "Nouveau!2026mdp"}, format="json")
        self.assertEqual(expired.status_code, 400)
        # Pas plus de 3 codes par quart d'heure (le code expiré ne compte plus)
        for _ in range(3):
            self.ask_code("limits@um6p.ma")
        res =self.client.post("/api/auth/password-reset/", {"email": "limits@um6p.ma"}, format="json")
        self.assertEqual(res.status_code, 429)


class FullJourneyTests(BaseAPITest):
    def setUp(self):
        self.driver_tokens = self.register("youssef@um6p.ma", "Youssef", "Amrani")
        self.passenger_tokens = self.register("salma@um6p.ma", "Salma", "Idrissi")
        self.driver = User.objects.get(email="youssef@um6p.ma")
        self.passenger = User.objects.get(email="salma@um6p.ma")

    def test_full_journey(self):
        # Le conducteur ajoute son véhicule et publie un trajet
        self.auth(self.driver_tokens)
        v = self.client.post("/api/me/vehicles/", {"brand": "Toyota", "model": "Corolla", "color": "Bleue", "seats": 3}, format="json")
        self.assertEqual(v.status_code, 201)
        trip = self.make_trip(vehicle_id=v.data["id"])
        self.assertEqual(trip.status_code, 201, trip.data)
        trip_id = trip.data["id"]
        self.assertEqual(trip.data["available_seats"], 3)

        # Recherche par un camarade de la même école
        self.auth(self.passenger_tokens)
        date = trip.data["departure_time"][:10]
        res = self.client.get("/api/trips/", {"departure_city": "rabat", "arrival_city": "benguerir", "date": date})
        self.assertEqual(res.data["count"], 1)
        self.assertEqual(self.client.get("/api/trips/", {"arrival_city": "Fès"}).data["count"], 0)

        # Le passager demande 2 places
        self.auth(self.passenger_tokens)
        b = self.client.post("/api/bookings/", {"trip_id": trip_id, "seats": 2, "message": "Bonjour !"}, format="json")
        self.assertEqual(b.status_code, 201, b.data)
        self.assertEqual(b.data["status"], "pending")
        self.assertIsNone(b.data["contact"])
        booking_id = b.data["id"]
        # Pas de double réservation
        self.assertEqual(self.client.post("/api/bookings/", {"trip_id": trip_id}, format="json").status_code, 400)
        # Le passager ne peut pas accepter sa propre demande
        self.assertEqual(self.client.post(f"/api/bookings/{booking_id}/accept/").status_code, 403)

        # Le conducteur voit la demande, est notifié, et accepte
        self.auth(self.driver_tokens)
        received = self.client.get("/api/bookings/received/", {"status": "pending"})
        self.assertEqual(received.data["count"], 1)
        self.assertEqual(self.client.get("/api/notifications/", {"is_read": "false"}).data["count"], 1)
        acc = self.client.post(f"/api/bookings/{booking_id}/accept/")
        self.assertEqual(acc.status_code, 200)
        self.assertEqual(acc.data["status"], "accepted")
        self.assertEqual(acc.data["contact"]["email"], "salma@um6p.ma")
        self.assertEqual(self.client.get(f"/api/trips/{trip_id}/").data["available_seats"], 1)

        # Avis impossible avant la fin du trajet
        self.auth(self.passenger_tokens)
        early = self.client.post("/api/reviews/", {"trip_id": trip_id, "target_id": self.driver.id, "rating": 5}, format="json")
        self.assertEqual(early.status_code, 400)

        # Le trajet a lieu, le conducteur le marque terminé
        Trip.objects.filter(pk=trip_id).update(departure_time=timezone.now() - timedelta(hours=3))
        self.auth(self.driver_tokens)
        self.assertEqual(self.client.post(f"/api/trips/{trip_id}/complete/").data["status"], "completed")

        # Évaluations croisées
        self.auth(self.passenger_tokens)
        r = self.client.post("/api/reviews/", {
            "trip_id": trip_id, "target_id": self.driver.id, "rating": 5,
            "comment": "Ponctuel et trajet confortable.",
        }, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        dup = self.client.post("/api/reviews/", {"trip_id": trip_id, "target_id": self.driver.id, "rating": 4}, format="json")
        self.assertEqual(dup.status_code, 400)
        bad = self.client.post("/api/reviews/", {"trip_id": trip_id, "target_id": self.passenger.id, "rating": 5}, format="json")
        self.assertEqual(bad.status_code, 400)

        self.auth(self.driver_tokens)
        r2 = self.client.post("/api/reviews/", {"trip_id": trip_id, "target_id": self.passenger.id, "rating": 4}, format="json")
        self.assertEqual(r2.status_code, 201, r2.data)
        out_of_range = self.client.post("/api/reviews/", {"trip_id": trip_id, "target_id": self.passenger.id, "rating": 6}, format="json")
        self.assertEqual(out_of_range.status_code, 400)

        profile = self.client.get(f"/api/users/{self.driver.id}/")
        self.assertEqual(profile.data["rating"], {"average": 5.0, "count": 1})
        self.assertEqual(self.client.get("/api/me/").data["stats"]["trips_as_driver"], 1)

        # Signalement d'un avis par la personne évaluée
        report = self.client.post(f"/api/reviews/{r.data['id']}/report/", {"reason": "test"}, format="json")
        self.assertEqual(report.status_code, 200)

    def test_overbooking_is_prevented(self):
        self.auth(self.driver_tokens)
        trip_id = self.make_trip(seats_total=1).data["id"]
        third = self.register("omar@um6p.ma", "Omar", "Khattabi")

        self.auth(self.passenger_tokens)
        b1 = self.client.post("/api/bookings/", {"trip_id": trip_id}, format="json").data["id"]
        self.auth(third)
        b2 = self.client.post("/api/bookings/", {"trip_id": trip_id}, format="json").data["id"]

        self.auth(self.driver_tokens)
        self.assertEqual(self.client.post(f"/api/bookings/{b1}/accept/").status_code, 200)
        self.assertEqual(self.client.post(f"/api/bookings/{b2}/accept/").status_code, 400)
        # Trajet complet : n'apparaît plus si on demande au moins 1 place
        self.auth(self.passenger_tokens)
        self.assertEqual(self.client.get("/api/trips/", {"seats": 1}).data["count"], 0)

    def test_driver_cannot_book_own_trip_and_refuse_flow(self):
        self.auth(self.driver_tokens)
        trip_id = self.make_trip().data["id"]
        self.assertEqual(self.client.post("/api/bookings/", {"trip_id": trip_id}, format="json").status_code, 400)

        self.auth(self.passenger_tokens)
        bid = self.client.post("/api/bookings/", {"trip_id": trip_id}, format="json").data["id"]
        self.auth(self.driver_tokens)
        self.assertEqual(self.client.post(f"/api/bookings/{bid}/refuse/").data["status"], "refused")
        self.assertEqual(self.client.post(f"/api/bookings/{bid}/accept/").status_code, 400)

    def test_cancel_trip_cancels_bookings(self):
        self.auth(self.driver_tokens)
        trip_id = self.make_trip().data["id"]
        self.auth(self.passenger_tokens)
        bid = self.client.post("/api/bookings/", {"trip_id": trip_id}, format="json").data["id"]
        # Seul le conducteur peut annuler
        self.assertEqual(self.client.post(f"/api/trips/{trip_id}/cancel/").status_code, 403)
        self.auth(self.driver_tokens)
        self.assertEqual(self.client.post(f"/api/trips/{trip_id}/cancel/").data["status"], "cancelled")
        self.assertEqual(Booking.objects.get(pk=bid).status, "cancelled")
        self.assertEqual(self.client.get("/api/trips/mine/", {"status": "cancelled"}).data["count"], 1)

    def test_past_departure_rejected(self):
        self.auth(self.driver_tokens)
        res = self.make_trip(departure_time=(timezone.now() - timedelta(hours=1)).isoformat())
        self.assertEqual(res.status_code, 400)

    def test_map_coordinates(self):
        self.auth(self.driver_tokens)
        res = self.make_trip(departure_lat=33.9716, departure_lng=-6.8498, arrival_lat=32.2196, arrival_lng=-7.9372)
        self.assertEqual(res.status_code, 201, res.data)
        detail = self.client.get(f"/api/trips/{res.data['id']}/").data
        self.assertAlmostEqual(float(detail["departure_lat"]), 33.9716)
        self.assertAlmostEqual(float(detail["arrival_lng"]), -7.9372)
        # Point incomplet ou hors limites : refusé.
        self.assertEqual(self.make_trip(departure_lat=33.9).status_code, 400)
        self.assertEqual(self.make_trip(departure_lat=120, departure_lng=-6.8).status_code, 400)
        # Sans carte : toujours accepté.
        self.assertEqual(self.make_trip().status_code, 201)

    def test_passenger_cancels_and_auto_accept(self):
        self.auth(self.driver_tokens)
        trip_id = self.make_trip(auto_accept=True).data["id"]
        self.auth(self.passenger_tokens)
        b = self.client.post("/api/bookings/", {"trip_id": trip_id}, format="json")
        self.assertEqual(Booking.objects.get(pk=b.data["id"]).status, "accepted")
        self.assertEqual(self.client.post(f"/api/bookings/{b.data['id']}/cancel/").data["status"], "cancelled")
        # Peut re-réserver après annulation
        self.assertEqual(self.client.post("/api/bookings/", {"trip_id": trip_id}, format="json").status_code, 201)

    def test_saved_routes(self):
        self.auth(self.passenger_tokens)
        res = self.client.post("/api/saved-routes/", {"departure_city": "Marrakech", "arrival_city": "Benguerir"}, format="json")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(self.client.get("/api/saved-routes/").data["count"], 1)


class BrevoBackendTests(BaseAPITest):
    """Render (gratuit) bloque le SMTP : les emails partent par l'API HTTPS de Brevo."""

    @override_settings(EMAIL_BACKEND="accounts.email_backends.BrevoEmailBackend", BREVO_API_KEY="test-key",
                       DEFAULT_FROM_EMAIL="MOOV <moov@example.com>", EMAIL_LOGO_URL="https://exemple.ma/logo.jpeg")
    def test_code_email_goes_through_brevo_api(self):
        import json
        from unittest import mock

        from accounts.emails import send_code_email

        class FakeResponse:
            status = 201

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        with mock.patch("urllib.request.urlopen", return_value=FakeResponse()) as urlopen:
            send_code_email(to="sara@um6p.ma", subject="123456 est ton code", first_name="Sara",
                            title="Titre", intro="Intro", code="123456")
        request = urlopen.call_args[0][0]
        payload = json.loads(request.data)
        self.assertEqual(request.full_url, "https://api.brevo.com/v3/smtp/email")
        self.assertEqual(request.get_header("Api-key"), "test-key")
        self.assertEqual(payload["to"], [{"email": "sara@um6p.ma"}])
        self.assertEqual(payload["sender"], {"name": "MOOV", "email": "moov@example.com"})
        self.assertIn("123456", payload["htmlContent"])
        self.assertIn("https://exemple.ma/logo.jpeg", payload["htmlContent"])


class PublicProfileTests(BaseAPITest):
    """Profil public : visible des autres membres, sans données privées."""

    def setUp(self):
        self.driver = self.register("karim@um6p.ma", first="Karim")
        self.auth(self.driver)
        self.client.post("/api/me/vehicles/", {"brand": "Dacia", "model": "Logan", "color": "Gris",
                                               "plate_number": "12345-A-6", "seats": 3}, format="json")
        res = self.make_trip()
        self.assertEqual(res.status_code, 201, res.data)
        self.trip_id = res.data["id"]
        self.passenger = self.register("sara@um6p.ma", first="Sara")
        self.auth(self.passenger)

    def test_profile_shows_stats_and_vehicle_without_private_data(self):
        res = self.client.get(f"/api/users/{self.driver['user']['id']}/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["first_name"], "Karim")
        self.assertEqual(res.data["stats"], {"trips_as_driver": 0, "trips_as_passenger": 0})
        self.assertEqual(res.data["vehicles"][0]["brand"], "Dacia")
        for private in ("email", "phone", "plate_number"):
            self.assertNotIn(private, res.data)
            self.assertNotIn(private, res.data["vehicles"][0])

    def test_upcoming_trips_of_a_driver(self):
        res = self.client.get(f"/api/trips/?driver={self.driver['user']['id']}")
        self.assertEqual([t["id"] for t in res.data["results"]], [self.trip_id])
        res = self.client.get(f"/api/trips/?driver={self.passenger['user']['id']}")
        self.assertEqual(res.data["results"], [])

    def test_profile_requires_login(self):
        self.client.credentials()
        self.assertEqual(self.client.get(f"/api/users/{self.driver['user']['id']}/").status_code, 401)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
                   SOS_ALERT_EMAILS=["equipe@moov.ma", "admin@moov.ma"])
class SosTests(BaseAPITest):
    """Bouton SOS pendant le trajet : l'équipe MOOV reçoit la position, le trajet, le conducteur et le véhicule."""

    def setUp(self):
        self.driver = self.register("karim@um6p.ma", first="Karim")
        self.auth(self.driver)
        self.client.post("/api/me/vehicles/", {"brand": "Dacia", "model": "Logan", "color": "Gris",
                                               "plate_number": "12345-A-6", "seats": 3}, format="json")
        vehicle_id = self.client.get("/api/me/vehicles/").data["results"][0]["id"]
        self.trip_id = self.make_trip(vehicle_id=vehicle_id).data["id"]
        self.passenger = self.register("sara@um6p.ma", first="Sara")
        self.auth(self.passenger)
        booking = self.client.post("/api/bookings/", {"trip_id": self.trip_id}, format="json").data["id"]
        self.auth(self.driver)
        self.client.post(f"/api/bookings/{booking}/accept/")
        self.auth(self.passenger)

    def test_passenger_sos_alerts_team_with_position_and_car(self):
        from django.core import mail

        from trips.models import SosAlert

        mail.outbox.clear()
        res = self.client.post(f"/api/trips/{self.trip_id}/sos/",
                               {"latitude": 32.2280, "longitude": -7.9410, "action": "police"}, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertTrue(res.data["sent"])
        alert = SosAlert.objects.get()
        self.assertEqual(alert.user.email, "sara@um6p.ma")
        self.assertEqual(sorted(m.to[0] for m in mail.outbox), ["admin@moov.ma", "equipe@moov.ma"])
        body = mail.outbox[0].body
        self.assertIn("https://maps.google.com/?q=32.228000,-7.941000", body)
        self.assertIn("12345-A-6", body)
        self.assertIn("karim@um6p.ma", body)
        self.assertIn("SOS", mail.outbox[0].subject)

    def test_sos_without_gps_still_works(self):
        res = self.client.post(f"/api/trips/{self.trip_id}/sos/", {}, format="json")
        self.assertEqual(res.status_code, 201, res.data)

    @override_settings(SOS_ALERT_EMAILS=[], EMAIL_HOST_USER="")
    def test_sos_says_so_when_nobody_could_be_emailed(self):
        res = self.client.post(f"/api/trips/{self.trip_id}/sos/", {}, format="json")
        self.assertEqual(res.status_code, 201)
        self.assertFalse(res.data["sent"])
        self.assertIn("19", res.data["detail"])

    def test_stranger_cannot_send_sos(self):
        other = self.register("ali@um6p.ma", first="Ali")
        self.auth(other)
        self.assertEqual(self.client.post(f"/api/trips/{self.trip_id}/sos/", {}, format="json").status_code, 403)


def _firebase_account():
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                            serialization.NoEncryption()).decode()
    import json
    return json.dumps({"project_id": "moov-test", "client_email": "push@moov-test.iam.gserviceaccount.com",
                       "private_key": pem})


@override_settings(PUSH_SYNC=True)
class PushNotificationTests(BaseAPITest):
    """Chaque notification part aussi en push (Firebase) sur les téléphones du destinataire."""

    @classmethod
    def setUpTestData(cls):
        cls.account = _firebase_account()

    def setUp(self):
        from notifications import push

        push._cache.update(token=None, expires=0)
        self.driver = self.register("karim@um6p.ma", first="Karim")
        self.auth(self.driver)
        self.trip_id = self.make_trip().data["id"]
        res = self.client.post("/api/devices/", {"token": "tel-karim", "platform": "android"}, format="json")
        self.assertEqual(res.status_code, 201)
        self.passenger = self.register("sara@um6p.ma", first="Sara")
        self.auth(self.passenger)

    @staticmethod
    def _response(body=b"{}"):
        class FakeResponse:
            def read(self):
                return body

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        return FakeResponse()

    def _book(self, urlopen_side_effect):
        from unittest import mock

        with override_settings(FIREBASE_SERVICE_ACCOUNT=self.account), mock.patch(
            "urllib.request.urlopen", side_effect=urlopen_side_effect
        ) as urlopen, self.captureOnCommitCallbacks(execute=True):
            res = self.client.post("/api/bookings/", {"trip_id": self.trip_id, "seats": 1}, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        return urlopen

    def test_driver_phone_gets_push_when_someone_books(self):
        import json

        urlopen = self._book([self._response(b'{"access_token": "jeton", "expires_in": 3600}'),
                              self._response()])
        self.assertEqual(urlopen.call_count, 2)
        send = urlopen.call_args_list[1][0][0]
        self.assertEqual(send.full_url, "https://fcm.googleapis.com/v1/projects/moov-test/messages:send")
        self.assertEqual(send.get_header("Authorization"), "Bearer jeton")
        message = json.loads(send.data)["message"]
        self.assertEqual(message["token"], "tel-karim")
        self.assertEqual(message["data"]["kind"], "booking_request")
        self.assertEqual(message["data"]["trip_id"], str(self.trip_id))
        self.assertTrue(message["notification"]["title"])

    def test_expired_phone_token_is_forgotten(self):
        import io
        import urllib.error

        from notifications.models import Device

        gone = urllib.error.HTTPError("url", 404, "Not Found", {}, io.BytesIO(b'{"error": "UNREGISTERED"}'))
        self._book([self._response(b'{"access_token": "jeton", "expires_in": 3600}'), gone])
        self.assertFalse(Device.objects.filter(token="tel-karim").exists())

    def test_no_push_without_firebase_config(self):
        from unittest import mock

        with mock.patch("urllib.request.urlopen") as urlopen, self.captureOnCommitCallbacks(execute=True):
            self.client.post("/api/bookings/", {"trip_id": self.trip_id, "seats": 1}, format="json")
        urlopen.assert_not_called()

    def test_phone_moves_to_last_account_and_can_be_removed(self):
        from notifications.models import Device

        self.client.post("/api/devices/", {"token": "tel-karim"}, format="json")
        self.assertEqual(Device.objects.get(token="tel-karim").user.email, "sara@um6p.ma")
        self.assertEqual(self.client.post("/api/devices/remove/", {"token": "tel-karim"}, format="json").status_code, 204)
        self.assertFalse(Device.objects.exists())


class EmailRelayBackendTests(BaseAPITest):
    """Render envoie les emails au relais PythonAnywhere (SMTP Gmail), Brevo en secours."""

    relay = dict(EMAIL_BACKEND="accounts.email_backends.EmailRelayBackend",
                 EMAIL_RELAY_URL="https://relais.example/relay/send-email/", EMAIL_RELAY_SECRET="s3cret",
                 DEFAULT_FROM_EMAIL="MOOV <moov@example.com>", EMAIL_LOGO_URL="https://exemple.ma/logo.jpeg")

    @staticmethod
    def _response(body, status=200):
        class FakeResponse:
            def __init__(self):
                self.status = status

            def read(self):
                return body

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        return FakeResponse()

    def _send(self):
        from accounts.emails import send_code_email

        send_code_email(to="sara@um6p.ma", subject="123456 est ton code", first_name="Sara",
                        title="Titre", intro="Intro", code="123456")

    def test_code_email_goes_through_relay(self):
        import json
        from unittest import mock

        with override_settings(**self.relay, BREVO_API_KEY=""), mock.patch(
            "urllib.request.urlopen", return_value=self._response(b'{"ok": true}')
        ) as urlopen:
            self._send()
        self.assertEqual(urlopen.call_count, 1)
        request = urlopen.call_args[0][0]
        payload = json.loads(request.data)
        self.assertEqual(request.full_url, "https://relais.example/relay/send-email/")
        self.assertEqual(payload["secret"], "s3cret")
        self.assertEqual(payload["to"], "sara@um6p.ma")
        self.assertEqual(payload["name"], "MOOV")
        self.assertIn("123456", payload["html"])
        self.assertIn("https://exemple.ma/logo.jpeg", payload["html"])

    def test_falls_back_to_brevo_when_relay_fails(self):
        from unittest import mock

        responses = [self._response(b'{"ok": false, "error": "SMTPException"}'), self._response(b"", status=201)]
        with override_settings(**self.relay, BREVO_API_KEY="test-key"), mock.patch(
            "urllib.request.urlopen", side_effect=responses
        ) as urlopen:
            self._send()
        self.assertEqual(urlopen.call_count, 2)
        self.assertEqual(urlopen.call_args_list[1][0][0].full_url, "https://api.brevo.com/v3/smtp/email")

    def test_relay_failure_without_brevo_is_reported(self):
        from unittest import mock

        with override_settings(**self.relay, BREVO_API_KEY=""), mock.patch(
            "urllib.request.urlopen", return_value=self._response(b'{"ok": false, "error": "forbidden"}')
        ), self.assertRaises(RuntimeError):
            self._send()


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", EMAIL_RELAY_SECRET="s3cret",
                   DEFAULT_FROM_EMAIL="MOOV <moov@example.com>")
class EmailRelayEndpointTests(BaseAPITest):
    """Sur PythonAnywhere, /relay/send-email/ expédie l'email reçu de Render (avec le bon secret)."""

    url = "/relay/send-email/"

    def _post(self, **data):
        payload = {"secret": "s3cret", "to": "sara@um6p.ma", "subject": "123456 est ton code",
                   "text": "Ton code : 123456", "html": "<p>123456</p>", **data}
        return self.client.post(self.url, payload, format="json")

    def test_sends_email_with_valid_secret(self):
        from django.core import mail

        res = self._post()
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), {"ok": True})
        self.assertEqual(len(mail.outbox), 1)
        sent = mail.outbox[0]
        self.assertEqual(sent.to, ["sara@um6p.ma"])
        self.assertEqual(sent.from_email, "MOOV <moov@example.com>")
        self.assertIn("123456", sent.alternatives[0][0])

    def test_rejects_wrong_secret_and_bad_recipient(self):
        from django.core import mail

        self.assertEqual(self._post(secret="faux").status_code, 403)
        self.assertEqual(self._post(to="a@b.ma, c@d.ma").status_code, 400)
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(EMAIL_RELAY_SECRET="")
    def test_disabled_without_secret(self):
        self.assertEqual(self._post().status_code, 404)


class SupabaseStorageNameTests(BaseAPITest):
    """Supabase refuse les clés avec accents : les noms de fichiers sont ramenés en ASCII."""

    def test_accents_and_spaces_are_removed(self):
        from config.storage import ascii_name

        self.assertEqual(ascii_name("avatars/Capture d’écran 2026.png"), "avatars/Capture_decran_2026.png")
        self.assertEqual(ascii_name("avatars/photo.jpg"), "avatars/photo.jpg")


class ComplaintTests(BaseAPITest):
    """Réclamations : signaler un utilisateur, un trajet, ou contacter le support."""

    def setUp(self):
        self.driver = self.register("karim@um6p.ma", first="Karim")
        self.auth(self.driver)
        self.trip_id = self.make_trip().data["id"]
        self.passenger = self.register("sara@um6p.ma", first="Sara")
        self.auth(self.passenger)

    def post(self, **data):
        return self.client.post("/api/complaints/", data, format="json")

    def test_report_user_trip_and_support(self):
        uid = self.driver["user"]["id"]
        r1 = self.post(kind="user", category="behavior", target_user_id=uid, message="Il a été très impoli.")
        self.assertEqual(r1.status_code, 201, r1.data)
        self.assertEqual(r1.data["target_user"]["id"], uid)
        self.assertNotIn("email", r1.data["target_user"])
        r2 = self.post(kind="trip", category="price", trip_id=self.trip_id, message="Prix bien trop élevé.")
        self.assertEqual(r2.status_code, 201, r2.data)
        self.assertEqual(r2.data["target_user"]["id"], uid)  # le conducteur est rattaché
        r3 = self.post(kind="support", category="bug", message="L'app plante à l'ouverture de la carte.")
        self.assertEqual(r3.status_code, 201, r3.data)
        self.assertEqual(r3.data["status"], "open")
        self.assertEqual(len(self.client.get("/api/complaints/").data["results"]), 3)

    def test_invalid_complaints(self):
        me = self.passenger["user"]["id"]
        self.assertEqual(self.post(kind="user", category="behavior", target_user_id=me,
                                   message="Je me signale moi-même.").status_code, 400)
        self.assertEqual(self.post(kind="support", category="price", message="Mauvais motif ici.").status_code, 400)
        self.assertEqual(self.post(kind="support", category="bug", message="court").status_code, 400)
        self.auth(self.driver)
        self.assertEqual(self.post(kind="trip", category="fraud", trip_id=self.trip_id,
                                   message="Mon propre trajet signalé.").status_code, 400)


@override_settings(DEBUG=True)
class StaffSpaceTests(BaseAPITest):
    """Espace équipe : réservé à is_staff ; cartes, réclamations, SOS, utilisateurs, avis."""

    def setUp(self):
        self.staff = self.register("equipe@um6p.ma", first="Equipe")
        User.objects.filter(email="equipe@um6p.ma").update(is_staff=True)
        self.driver = self.register("karim@um6p.ma", first="Karim")
        self.auth(self.driver)
        self.trip_id = self.make_trip().data["id"]
        self.student = self.register("sara@um6p.ma", first="Sara", school=False)

    def test_reserved_to_staff(self):
        self.auth(self.driver)
        self.assertEqual(self.client.get("/api/staff/dashboard/").status_code, 403)
        self.assertFalse(self.client.get("/api/me/").data["is_staff"])
        self.auth(self.staff)
        res = self.client.get("/api/staff/dashboard/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["trips_upcoming"], 1)
        self.assertTrue(self.client.get("/api/me/").data["is_staff"])

    def test_validate_student_card(self):
        from django.core.files.base import ContentFile

        m = Membership.objects.get(user__email="sara@um6p.ma")
        m.method = Membership.Method.CARD
        m.card_image.save("carte.jpg", ContentFile(b"fake-image"), save=True)
        self.auth(self.staff)
        cards = self.client.get("/api/staff/cards/").data
        self.assertEqual(len(cards), 1)
        url = cards[0]["card_url"]
        self.client.credentials()  # le lien signé suffit, sans connexion
        img = self.client.get(url.replace("http://testserver", ""))
        self.assertEqual(img.status_code, 200)
        self.assertEqual(b"".join(img.streaming_content), b"fake-image")
        self.assertEqual(self.client.get("/api/staff/card-image/faux/").status_code, 404)
        self.auth(self.staff)
        res = self.client.post(f"/api/staff/cards/{m.id}/approve/")
        self.assertEqual(res.data["status"], "verified")
        self.assertEqual(self.client.get("/api/staff/cards/").data, [])
        self.assertTrue(Notification.objects.filter(recipient__email="sara@um6p.ma", kind="community_verified").exists())

    def test_reject_card_with_reason(self):
        m = Membership.objects.get(user__email="sara@um6p.ma")
        m.method = Membership.Method.CARD
        m.save()
        self.auth(self.staff)
        res = self.client.post(f"/api/staff/cards/{m.id}/reject/", {"reason": "Photo floue"}, format="json")
        self.assertEqual(res.data["status"], "rejected")
        self.assertEqual(res.data["rejection_reason"], "Photo floue")

    def test_answer_complaint_notifies_author(self):
        self.auth(self.driver)
        c = self.client.post("/api/complaints/", {"kind": "support", "category": "account",
                                                  "message": "Je n'arrive pas à changer ma photo."}, format="json")
        self.auth(self.staff)
        self.assertEqual(len(self.client.get("/api/staff/complaints/").data["results"]), 1)
        res = self.client.patch(f"/api/staff/complaints/{c.data['id']}/",
                                {"status": "resolved", "staff_reply": "C'est corrigé, réessaie."}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["handled_by"], "Equipe Test")
        self.assertIsNotNone(res.data["resolved_at"])
        self.assertEqual(self.client.get("/api/staff/complaints/").data["results"], [])
        n = Notification.objects.get(recipient__email="karim@um6p.ma", kind="support_update")
        self.assertEqual(n.body, "C'est corrigé, réessaie.")
        self.auth(self.driver)
        self.assertEqual(self.client.get("/api/complaints/").data["results"][0]["staff_reply"], "C'est corrigé, réessaie.")

    def test_sos_follow_up(self):
        from trips.models import SosAlert, Trip

        alert = SosAlert.objects.create(trip=Trip.objects.get(id=self.trip_id),
                                        user=User.objects.get(email="karim@um6p.ma"), latitude=32.2, longitude=-7.9)
        self.auth(self.staff)
        data = self.client.get("/api/staff/sos/?handled=false").data["results"]
        self.assertEqual(data[0]["user"]["email"], "karim@um6p.ma")
        self.assertIn("maps.google.com", data[0]["map_url"])
        res = self.client.patch(f"/api/staff/sos/{alert.id}/", {"handled": True, "note": "Rappelé, tout va bien."},
                                format="json")
        self.assertTrue(res.data["handled"])
        self.assertEqual(self.client.get("/api/staff/dashboard/").data["sos_open"], 0)

    def test_block_user_cancels_trips_and_login(self):
        from trips.models import Trip

        uid = self.driver["user"]["id"]
        self.auth(self.staff)
        found = self.client.get("/api/staff/users/?search=karim").data["results"]
        self.assertEqual(found[0]["trips_count"], 1)
        res = self.client.post(f"/api/staff/users/{uid}/block/")
        self.assertFalse(res.data["is_active"])
        self.assertEqual(Trip.objects.get(id=self.trip_id).status, "cancelled")
        self.client.credentials()
        login = self.client.post("/api/auth/login/", {"email": "karim@um6p.ma", "password": PASSWORD}, format="json")
        self.assertEqual(login.status_code, 401)
        self.auth(self.staff)
        self.assertTrue(self.client.post(f"/api/staff/users/{uid}/unblock/").data["is_active"])
        own = self.staff["user"]["id"]
        self.assertEqual(self.client.post(f"/api/staff/users/{own}/block/").status_code, 400)

    def test_moderate_reported_review(self):
        from reviews.models import Review
        from trips.models import Trip

        trip = Trip.objects.get(id=self.trip_id)
        review = Review.objects.create(trip=trip, author=User.objects.get(email="sara@um6p.ma"),
                                       target=trip.driver, rating=1, comment="Insulte", is_reported=True,
                                       report_reason="Propos injurieux")
        self.auth(self.staff)
        self.assertEqual(len(self.client.get("/api/staff/reviews/").data), 1)
        self.assertTrue(self.client.post(f"/api/staff/reviews/{review.id}/hide/").data["is_hidden"])


class EnsureSuperuserTests(BaseAPITest):
    def test_creates_admin_or_promotes_existing_account(self):
        import os
        from unittest import mock

        from django.core.management import call_command

        with mock.patch.dict(os.environ, {"DJANGO_SUPERUSER_EMAIL": "chef@moov.ma",
                                          "DJANGO_SUPERUSER_PASSWORD": "Un-mot-de-passe-1"}):
            call_command("ensure_superuser", stdout=open(os.devnull, "w"))
        admin = User.objects.get(email="chef@moov.ma")
        self.assertTrue(admin.is_superuser and admin.is_staff)
        self.assertTrue(admin.check_password("Un-mot-de-passe-1"))

        self.register("sara@um6p.ma", first="Sara")
        with mock.patch.dict(os.environ, {"DJANGO_SUPERUSER_EMAIL": "Sara@um6p.ma",
                                          "DJANGO_SUPERUSER_PASSWORD": "autre-mot-de-passe"}):
            call_command("ensure_superuser", stdout=open(os.devnull, "w"))
        sara = User.objects.get(email="sara@um6p.ma")
        self.assertTrue(sara.is_superuser and sara.is_staff)
        self.assertTrue(sara.check_password(PASSWORD))  # mot de passe inchangé


class TeamBackOfficeTests(BaseAPITest):
    """Back-office : un membre simple de l'équipe (groupe « Équipe MOOV ») n'a que les droits utiles."""

    def setUp(self):
        from django.contrib.auth.models import Group
        from django.core.management import call_command
        import os

        call_command("setup_team_group", stdout=open(os.devnull, "w"))
        self.boss = User.objects.create_superuser(email="chef@moov.ma", password=PASSWORD)
        self.member = User.objects.create_user(email="membre@moov.ma", password=PASSWORD, is_staff=True)
        self.member.groups.add(Group.objects.get(name="Équipe MOOV"))
        self.client.force_login(self.member)

    def test_dashboard_and_allowed_pages(self):
        home = self.client.get("/admin/")
        self.assertEqual(home.status_code, 200)
        self.assertContains(home, "À traiter aujourd")
        for url in ("/admin/support/complaint/", "/admin/trips/sosalert/", "/admin/communities/membership/",
                    "/admin/accounts/user/"):
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_member_cannot_escalate_or_touch_admins(self):
        users = self.client.get("/admin/accounts/user/")
        self.assertNotContains(users, "chef@moov.ma")  # les superutilisateurs sont cachés
        self.assertEqual(self.client.get(f"/admin/accounts/user/{self.boss.pk}/change/").status_code, 302)
        page = self.client.get(f"/admin/accounts/user/{self.member.pk}/change/")
        self.assertNotContains(page, 'name="is_superuser"')
        self.assertEqual(self.client.get(f"/admin/accounts/user/{self.member.pk}/password/").status_code, 403)
        self.assertEqual(self.client.get("/admin/auth/group/").status_code, 403)
