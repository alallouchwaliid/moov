import 'models.dart';

DateTime? _date(dynamic v) => v == null ? null : DateTime.parse(v as String).toLocal();
User? _user(dynamic j) => j == null ? null : User.fromJson(j as Map<String, dynamic>);

/// Trajet résumé (réclamations, alertes SOS).
class TripSummary {
  TripSummary({required this.id, required this.route, this.departureTime, this.status = '', this.driver, this.vehicle = ''});

  final int id;
  final String route;
  final DateTime? departureTime;
  final String status;
  final User? driver;
  final String vehicle;

  factory TripSummary.fromJson(Map<String, dynamic> j) => TripSummary(
        id: j['id'] as int,
        route: '${j['departure_city'] ?? ''} → ${j['arrival_city'] ?? ''}',
        departureTime: _date(j['departure_time']),
        status: j['status'] as String? ?? '',
        driver: _user(j['driver']),
        vehicle: j['vehicle'] as String? ?? '',
      );
}

/// Réclamation : signalement d'un utilisateur ou d'un trajet, ou demande d'aide.
class Complaint {
  Complaint({
    required this.id,
    required this.kind,
    required this.kindLabel,
    required this.category,
    required this.categoryLabel,
    required this.message,
    required this.status,
    required this.statusLabel,
    this.staffReply = '',
    this.author,
    this.targetUser,
    this.trip,
    this.handledBy = '',
    this.createdAt,
  });

  final int id;
  final String kind;
  final String kindLabel;
  final String category;
  final String categoryLabel;
  final String message;
  final String status;
  final String statusLabel;
  final String staffReply;
  final User? author;
  final User? targetUser;
  final TripSummary? trip;
  final String handledBy;
  final DateTime? createdAt;

  bool get isClosed => status == 'resolved' || status == 'rejected';

  factory Complaint.fromJson(Map<String, dynamic> j) => Complaint(
        id: j['id'] as int,
        kind: j['kind'] as String? ?? '',
        kindLabel: j['kind_label'] as String? ?? '',
        category: j['category'] as String? ?? '',
        categoryLabel: j['category_label'] as String? ?? '',
        message: j['message'] as String? ?? '',
        status: j['status'] as String? ?? 'open',
        statusLabel: j['status_label'] as String? ?? '',
        staffReply: j['staff_reply'] as String? ?? '',
        author: _user(j['author']),
        targetUser: _user(j['target_user']),
        trip: j['trip'] == null ? null : TripSummary.fromJson(j['trip'] as Map<String, dynamic>),
        handledBy: j['handled_by'] as String? ?? '',
        createdAt: _date(j['created_at']),
      );
}

/// Motifs proposés selon le type de réclamation (mêmes valeurs que le serveur).
const complaintCategories = <String, List<(String, String)>>{
  'user': [
    ('behavior', 'Comportement inapproprié'),
    ('fake_profile', 'Faux profil'),
    ('safety', 'Problème de sécurité'),
    ('no_show', 'Absent au rendez-vous'),
    ('other', 'Autre'),
  ],
  'trip': [
    ('fraud', 'Annonce frauduleuse'),
    ('price', 'Prix abusif'),
    ('no_show', 'Trajet non effectué'),
    ('safety', 'Problème de sécurité'),
    ('other', 'Autre'),
  ],
  'support': [
    ('bug', 'Problème technique'),
    ('account', 'Mon compte'),
    ('safety', 'Sécurité'),
    ('other', 'Autre'),
  ],
};

/// Carte étudiant envoyée pour rejoindre une école (espace équipe).
class StaffCard {
  StaffCard({required this.id, required this.user, required this.community, required this.status,
      required this.statusLabel, this.cardUrl = '', this.rejectionReason = '', this.createdAt});

  final int id;
  final User user;
  final String community;
  final String status;
  final String statusLabel;
  final String cardUrl;
  final String rejectionReason;
  final DateTime? createdAt;

  factory StaffCard.fromJson(Map<String, dynamic> j) => StaffCard(
        id: j['id'] as int,
        user: User.fromJson(j['user'] as Map<String, dynamic>),
        community: j['community'] as String? ?? '',
        status: j['status'] as String? ?? '',
        statusLabel: j['status_label'] as String? ?? '',
        cardUrl: j['card_url'] as String? ?? '',
        rejectionReason: j['rejection_reason'] as String? ?? '',
        createdAt: _date(j['created_at']),
      );
}

/// Alerte SOS (espace équipe).
class SosItem {
  SosItem({required this.id, required this.user, required this.trip, required this.passengers,
      this.mapUrl = '', this.action = '', this.handled = false, this.note = '', this.createdAt});

  final int id;
  final User user;
  final TripSummary trip;
  final List<User> passengers;
  final String mapUrl;
  final String action;
  final bool handled;
  final String note;
  final DateTime? createdAt;

  factory SosItem.fromJson(Map<String, dynamic> j) => SosItem(
        id: j['id'] as int,
        user: User.fromJson(j['user'] as Map<String, dynamic>),
        trip: TripSummary.fromJson(j['trip'] as Map<String, dynamic>),
        passengers: (j['passengers'] as List<dynamic>? ?? [])
            .map((p) => User.fromJson(p as Map<String, dynamic>))
            .toList(),
        mapUrl: j['map_url'] as String? ?? '',
        action: j['action'] as String? ?? '',
        handled: j['handled'] as bool? ?? false,
        note: j['note'] as String? ?? '',
        createdAt: _date(j['created_at']),
      );
}

/// Membre vu par l'équipe : coordonnées et compteurs.
class StaffUser {
  StaffUser({required this.user, this.tripsCount = 0, this.bookingsCount = 0, this.complaintsCount = 0,
      this.lastLogin});

  final User user;
  final int tripsCount;
  final int bookingsCount;
  final int complaintsCount;
  final DateTime? lastLogin;

  factory StaffUser.fromJson(Map<String, dynamic> j) => StaffUser(
        user: User.fromJson(j),
        tripsCount: j['trips_count'] as int? ?? 0,
        bookingsCount: j['bookings_count'] as int? ?? 0,
        complaintsCount: j['complaints_count'] as int? ?? 0,
        lastLogin: _date(j['last_login']),
      );
}

/// Avis signalé (espace équipe).
class StaffReview {
  StaffReview({required this.id, required this.author, required this.target, required this.rating,
      this.comment = '', this.reportReason = '', this.isHidden = false, this.createdAt});

  final int id;
  final User author;
  final User target;
  final int rating;
  final String comment;
  final String reportReason;
  final bool isHidden;
  final DateTime? createdAt;

  factory StaffReview.fromJson(Map<String, dynamic> j) => StaffReview(
        id: j['id'] as int,
        author: User.fromJson(j['author'] as Map<String, dynamic>),
        target: User.fromJson(j['target'] as Map<String, dynamic>),
        rating: j['rating'] as int? ?? 0,
        comment: j['comment'] as String? ?? '',
        reportReason: j['report_reason'] as String? ?? '',
        isHidden: j['is_hidden'] as bool? ?? false,
        createdAt: _date(j['created_at']),
      );
}
