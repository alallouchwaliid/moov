import 'package:image_picker/image_picker.dart';
import 'package:intl/intl.dart';

import '../models/models.dart';
import '../models/support_models.dart';
import '../utils/geo.dart';
import 'api_client.dart';

/// Critères de recherche de trajets.
class SearchQuery {
  SearchQuery({
    this.from = '',
    this.to = '',
    this.date,
    this.passengers = 1,
    this.maxPrice,
    this.verifiedOnly = false,
    this.departureAfter,
    this.ordering = 'departure_time',
    this.myCommunities = false,
  });

  String from;
  String to;
  DateTime? date;
  int passengers;
  int? maxPrice;
  bool verifiedOnly;
  String? departureAfter; // "HH:MM"
  String ordering;
  bool myCommunities;

  SearchQuery copy() => SearchQuery(
        from: from,
        to: to,
        date: date,
        passengers: passengers,
        maxPrice: maxPrice,
        verifiedOnly: verifiedOnly,
        departureAfter: departureAfter,
        ordering: ordering,
        myCommunities: myCommunities,
      );

  int get activeFilters => (maxPrice != null ? 1 : 0) + (verifiedOnly ? 1 : 0) + (departureAfter != null ? 1 : 0);

  Map<String, dynamic> toQuery(int page) => {
        'departure_city': from.trim(),
        'arrival_city': to.trim(),
        'date': date == null ? null : DateFormat('yyyy-MM-dd').format(date!),
        'seats': passengers,
        'max_price': maxPrice,
        'verified_only': verifiedOnly ? 'true' : null,
        'departure_after': departureAfter,
        'ordering': ordering,
        'my_communities': myCommunities ? 'true' : null,
        'page': page,
      };
}

/// Appels typés vers les endpoints MOOV.
class MoovApi {
  // --- Auth & profil
  static Future<Map<String, dynamic>> login(String email, String password) async =>
      await api.post('/auth/login/', {'email': email, 'password': password}) as Map<String, dynamic>;

  static Future<Map<String, dynamic>> register(Map<String, dynamic> data) async =>
      await api.post('/auth/register/', data) as Map<String, dynamic>;

  static Future<void> logout(String refresh) => api.post('/auth/logout/', {'refresh': refresh});

  static Future<void> changePassword(String oldPassword, String newPassword) =>
      api.post('/auth/change-password/', {'old_password': oldPassword, 'new_password': newPassword});

  /// Mot de passe oublié : envoie un code à 6 chiffres à l'adresse du compte.
  static Future<Map<String, dynamic>> requestPasswordReset(String email) async =>
      await api.post('/auth/password-reset/', {'email': email}) as Map<String, dynamic>;

  static Future<void> confirmPasswordReset(String email, String code, String newPassword) => api.post(
      '/auth/password-reset/confirm/', {'email': email, 'code': code, 'new_password': newPassword});

  static Future<User> me() async => User.fromJson(await api.get('/me/') as Map<String, dynamic>);

  static Future<User> updateMe(Map<String, dynamic> data) async =>
      User.fromJson(await api.patch('/me/', data) as Map<String, dynamic>);

  static Future<User> uploadAvatar(XFile file) async => User.fromJson(
      await api.uploadFile('/me/', 'avatar', await file.readAsBytes(), file.name) as Map<String, dynamic>);

  static Future<User> user(int id) async => User.fromJson(await api.get('/users/$id/') as Map<String, dynamic>);

  // --- Véhicules
  static Future<List<Vehicle>> vehicles() async =>
      Paged.fromJson(await api.get('/me/vehicles/'), Vehicle.fromJson).results;

  static Future<Vehicle> addVehicle(Map<String, dynamic> data) async =>
      Vehicle.fromJson(await api.post('/me/vehicles/', data) as Map<String, dynamic>);

  static Future<void> deleteVehicle(int id) => api.delete('/me/vehicles/$id/');

  // --- Trajets
  static Future<Paged<Trip>> searchTrips(SearchQuery q, {int page = 1}) async =>
      Paged.fromJson(await api.get('/trips/', query: q.toQuery(page)), Trip.fromJson);

  static Future<Trip> trip(int id) async => Trip.fromJson(await api.get('/trips/$id/') as Map<String, dynamic>);

  /// Bouton SOS : l'équipe MOOV reçoit la position, le trajet, le conducteur et le véhicule.
  /// Renvoie (équipe prévenue ?, message du serveur).
  static Future<(bool, String)> sendSos(int tripId, {double? lat, double? lng, String action = ''}) async {
    final res = await api.post('/trips/$tripId/sos/', {
      'latitude': lat == null ? null : round6(lat),
      'longitude': lng == null ? null : round6(lng),
      'action': action,
    }) as Map<String, dynamic>;
    return (res['sent'] as bool? ?? false, res['detail'] as String? ?? '');
  }

  /// Trajets à venir d'un conducteur (visibles par moi : même école).
  static Future<List<Trip>> driverTrips(int driverId) async =>
      Paged.fromJson(await api.get('/trips/', query: {'driver': driverId}), Trip.fromJson).results;

  static Future<Trip> publishTrip(Map<String, dynamic> data) async =>
      Trip.fromJson(await api.post('/trips/', data) as Map<String, dynamic>);

  static Future<List<Trip>> myTrips() async {
    final all = <Trip>[];
    var page = 1;
    while (true) {
      final p = Paged.fromJson(await api.get('/trips/mine/', query: {'page': page}), Trip.fromJson);
      all.addAll(p.results);
      if (!p.hasNext) return all;
      page++;
    }
  }

  static Future<Trip> cancelTrip(int id) async =>
      Trip.fromJson(await api.post('/trips/$id/cancel/') as Map<String, dynamic>);

  static Future<Trip> completeTrip(int id) async =>
      Trip.fromJson(await api.post('/trips/$id/complete/') as Map<String, dynamic>);

  static Future<List<Booking>> tripBookings(int tripId) async =>
      Paged.fromJson(await api.get('/trips/$tripId/bookings/'), Booking.fromJson).results;

  // --- Trajets enregistrés
  static Future<List<SavedRoute>> savedRoutes() async =>
      Paged.fromJson(await api.get('/saved-routes/'), SavedRoute.fromJson).results;

  static Future<SavedRoute> saveRoute(String from, String to) async => SavedRoute.fromJson(
      await api.post('/saved-routes/', {'departure_city': from, 'arrival_city': to}) as Map<String, dynamic>);

  static Future<void> deleteSavedRoute(int id) => api.delete('/saved-routes/$id/');

  // --- Réservations
  static Future<Booking> book(int tripId, int seats, String message) async => Booking.fromJson(
      await api.post('/bookings/', {'trip_id': tripId, 'seats': seats, 'message': message}) as Map<String, dynamic>);

  static Future<Booking> booking(int id) async =>
      Booking.fromJson(await api.get('/bookings/$id/') as Map<String, dynamic>);

  static Future<List<Booking>> myBookings() async {
    final all = <Booking>[];
    var page = 1;
    while (true) {
      final p = Paged.fromJson(await api.get('/bookings/', query: {'page': page}), Booking.fromJson);
      all.addAll(p.results);
      if (!p.hasNext) return all;
      page++;
    }
  }

  static Future<List<Booking>> receivedPending() async =>
      Paged.fromJson(await api.get('/bookings/received/', query: {'status': 'pending'}), Booking.fromJson).results;

  static Future<Booking> bookingAction(int id, String action) async =>
      Booking.fromJson(await api.post('/bookings/$id/$action/') as Map<String, dynamic>);

  // --- Avis
  static Future<Paged<Review>> reviewsFor(int userId, {int page = 1}) async =>
      Paged.fromJson(await api.get('/reviews/', query: {'user': userId, 'page': page}), Review.fromJson);

  static Future<void> postReview({required int tripId, required int targetId, required int rating, String comment = ''}) =>
      api.post('/reviews/', {'trip_id': tripId, 'target_id': targetId, 'rating': rating, 'comment': comment});

  static Future<void> reportReview(int id, String reason) => api.post('/reviews/$id/report/', {'reason': reason});

  // --- Communautés (écoles)
  static Future<List<Community>> communities({String search = ''}) async =>
      Paged.fromJson(await api.get('/communities/', query: {'search': search}), Community.fromJson).results;

  static Future<List<Membership>> myCommunities() async =>
      Paged.fromJson(await api.get('/communities/mine/'), Membership.fromJson).results;

  /// Renvoie le message à afficher (et le code en mode développement).
  static Future<Map<String, dynamic>> requestCommunityCode(int communityId, String email) async =>
      await api.post('/communities/$communityId/request-code/', {'email': email}) as Map<String, dynamic>;

  static Future<Membership> confirmCommunityCode(int communityId, String email, String code) async =>
      Membership.fromJson(await api.post('/communities/$communityId/confirm-code/', {'email': email, 'code': code})
          as Map<String, dynamic>);

  static Future<Membership> sendStudentCard(int communityId, XFile card) async => Membership.fromJson(
      await api.uploadFile('/communities/$communityId/card/', 'card', await card.readAsBytes(), card.name,
          method: 'POST') as Map<String, dynamic>);

  static Future<void> leaveCommunity(int communityId) => api.post('/communities/$communityId/leave/');

  // --- Notifications
  static Future<List<AppNotification>> notifications() async =>
      Paged.fromJson(await api.get('/notifications/'), AppNotification.fromJson).results;

  static Future<int> unreadCount() async =>
      Paged.fromJson(await api.get('/notifications/', query: {'is_read': 'false'}), AppNotification.fromJson).count;

  static Future<void> markRead(int id) => api.post('/notifications/$id/read/');

  // --- Notifications push (téléphone)
  static Future<void> registerDevice(String token, String platform) =>
      api.post('/devices/', {'token': token, 'platform': platform});

  static Future<void> removeDevice(String token) => api.post('/devices/remove/', {'token': token});

  static Future<void> markAllRead() => api.post('/notifications/read-all/');

  // --- Réclamations (signaler un utilisateur, un trajet, contacter le support)
  static Future<Complaint> sendComplaint({required String kind, required String category, required String message,
          int? targetUserId, int? tripId}) async =>
      Complaint.fromJson(await api.post('/complaints/', {
        'kind': kind,
        'category': category,
        'message': message,
        if (targetUserId != null) 'target_user_id': targetUserId,
        if (tripId != null) 'trip_id': tripId,
      }) as Map<String, dynamic>);

  static Future<List<Complaint>> myComplaints() async =>
      Paged.fromJson(await api.get('/complaints/'), Complaint.fromJson).results;

  // --- Espace équipe (comptes is_staff)
  static Future<Map<String, dynamic>> staffDashboard() async =>
      await api.get('/staff/dashboard/') as Map<String, dynamic>;

  static Future<List<StaffCard>> staffCards({String status = 'pending'}) async =>
      Paged.fromJson(await api.get('/staff/cards/', query: {'status': status}), StaffCard.fromJson).results;

  static Future<StaffCard> staffCardDecision(int id, bool approve, {String reason = ''}) async =>
      StaffCard.fromJson(await api.post('/staff/cards/$id/${approve ? 'approve' : 'reject'}/',
          approve ? null : {'reason': reason}) as Map<String, dynamic>);

  static Future<List<Complaint>> staffComplaints({String status = 'active', int? targetId}) async =>
      Paged.fromJson(
              await api.get('/staff/complaints/', query: {'status': status, if (targetId != null) 'target': targetId}),
              Complaint.fromJson)
          .results;

  static Future<Complaint> staffUpdateComplaint(int id, {required String status, required String reply}) async =>
      Complaint.fromJson(
          await api.patch('/staff/complaints/$id/', {'status': status, 'staff_reply': reply}) as Map<String, dynamic>);

  static Future<List<SosItem>> staffSos({bool? handled}) async => Paged.fromJson(
          await api.get('/staff/sos/', query: {if (handled != null) 'handled': '$handled'}), SosItem.fromJson)
      .results;

  static Future<SosItem> staffUpdateSos(int id, {required bool handled, required String note}) async =>
      SosItem.fromJson(await api.patch('/staff/sos/$id/', {'handled': handled, 'note': note}) as Map<String, dynamic>);

  static Future<List<StaffUser>> staffUsers({String search = '', bool? blocked}) async => Paged.fromJson(
          await api.get('/staff/users/', query: {if (search.isNotEmpty) 'search': search, if (blocked != null) 'blocked': '$blocked'}),
          StaffUser.fromJson)
      .results;

  static Future<StaffUser> staffUser(int id) async =>
      StaffUser.fromJson(await api.get('/staff/users/$id/') as Map<String, dynamic>);

  static Future<StaffUser> staffBlockUser(int id, bool block) async =>
      StaffUser.fromJson(await api.post('/staff/users/$id/${block ? 'block' : 'unblock'}/') as Map<String, dynamic>);

  static Future<List<StaffReview>> staffReviews() async =>
      Paged.fromJson(await api.get('/staff/reviews/'), StaffReview.fromJson).results;

  static Future<StaffReview> staffReviewDecision(int id, bool hide) async =>
      StaffReview.fromJson(await api.post('/staff/reviews/$id/${hide ? 'hide' : 'restore'}/') as Map<String, dynamic>);
}
