import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../api/moov_api.dart';
import '../../models/models.dart';
import '../../state/auth_provider.dart';
import '../../theme.dart';
import '../../utils/format.dart';
import '../../widgets/common.dart';
import '../../widgets/report_sheet.dart';
import '../trip/trip_detail_screen.dart';
import 'reviews_screen.dart';

/// Profil public d'un membre (conducteur ou passager) : ce que les autres étudiants peuvent voir.
/// Jamais d'email, de téléphone ni d'immatriculation ici.
class PublicProfileScreen extends StatefulWidget {
  const PublicProfileScreen({super.key, required this.user});

  /// Aperçu déjà connu (nom, photo…) affiché pendant le chargement du profil complet.
  final User user;

  @override
  State<PublicProfileScreen> createState() => _PublicProfileScreenState();
}

class _PublicProfileScreenState extends State<PublicProfileScreen> {
  late User _user = widget.user;
  List<Review> _reviews = [];
  int _reviewCount = 0;
  List<Trip> _trips = [];
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final results = await Future.wait([
        MoovApi.user(widget.user.id),
        MoovApi.reviewsFor(widget.user.id),
        MoovApi.driverTrips(widget.user.id),
      ]);
      if (!mounted) return;
      final reviews = results[1] as Paged<Review>;
      setState(() {
        _user = results[0] as User;
        _reviews = reviews.results.take(3).toList();
        _reviewCount = reviews.count;
        _trips = results[2] as List<Trip>;
      });
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final u = _user;
    final isMe = context.watch<AuthProvider>().user?.id == u.id;
    const muted = TextStyle(color: MoovColors.muted);
    const gap = SizedBox(height: 20);

    return Scaffold(
      appBar: AppBar(title: Text(isMe ? 'Mon profil public' : 'Profil de ${u.firstName}'), actions: [
        if (!isMe)
          PopupMenuButton<String>(
            tooltip: 'Plus',
            onSelected: (_) => showReportSheet(context,
                kind: 'user', title: 'Signaler ${u.firstName}', targetUserId: u.id),
            itemBuilder: (_) => const [
              PopupMenuItem(value: 'report', child: ListTile(
                  leading: Icon(Icons.flag_outlined, color: MoovColors.red), title: Text('Signaler ce membre'),
                  contentPadding: EdgeInsets.zero)),
            ],
          ),
      ]),
      body: _error != null
          ? ErrorView(message: _error!, onRetry: _load)
          : RefreshIndicator(
              onRefresh: _load,
              child: ListView(
                padding: const EdgeInsets.fromLTRB(24, 8, 24, 32),
                children: [
                  // En-tête : photo, nom, école, badges
                  Center(child: UserAvatar(u, size: 96)),
                  const SizedBox(height: 14),
                  Text(u.fullName, textAlign: TextAlign.center, style: Theme.of(context).textTheme.headlineSmall),
                  const SizedBox(height: 4),
                  Text(ratingText(u), textAlign: TextAlign.center, style: muted),
                  const SizedBox(height: 12),
                  Wrap(alignment: WrapAlignment.center, spacing: 8, runSpacing: 8, children: [
                    if (u.isVerified) const Pill.green('Identité vérifiée', icon: Icons.verified_user_outlined),
                    for (final c in u.communities) CommunityPill(c),
                  ]),
                  if (u.bio.isNotEmpty) ...[
                    gap,
                    MoovCard(soft: true, child: Text(u.bio, style: const TextStyle(fontSize: 15, height: 1.4))),
                  ],
                  gap,
                  // Infos et statistiques
                  MoovCard(
                    child: Column(children: [
                      if (u.city.isNotEmpty) _info(Icons.location_city_outlined, 'Ville', u.city),
                      if (u.dateJoined != null)
                        _info(Icons.calendar_month_outlined, 'Membre depuis', formatMonthYear(u.dateJoined!)),
                      _info(Icons.directions_car_outlined, 'Trajets comme conducteur', '${u.tripsAsDriver}'),
                      _info(Icons.airline_seat_recline_normal_outlined, 'Trajets comme passager',
                          '${u.tripsAsPassenger}'),
                    ]),
                  ),
                  if (u.vehicles.isNotEmpty) ...[
                    gap,
                    const SectionTitle('Véhicule'),
                    for (final v in u.vehicles)
                      MoovCard(
                        child: Row(children: [
                          const Icon(Icons.directions_car_filled_outlined, color: MoovColors.blue),
                          const SizedBox(width: 12),
                          Expanded(child: Text(v.label, style: const TextStyle(fontWeight: FontWeight.w600))),
                          Text(plural(v.seats, 'place'), style: muted),
                        ]),
                      ),
                  ],
                  gap,
                  // Avis
                  SectionTitle(_reviewCount == 0 ? 'Avis' : 'Avis ($_reviewCount)'),
                  if (_loading && _reviews.isEmpty)
                    const Padding(padding: EdgeInsets.all(16), child: Loading())
                  else if (_reviews.isEmpty)
                    Text("${u.firstName} n'a pas encore reçu d'avis.", style: muted)
                  else ...[
                    for (final r in _reviews) ReviewTile(review: r),
                    if (_reviewCount > _reviews.length)
                      MoovButton(
                        label: 'Voir tous les avis',
                        secondary: true,
                        onPressed: () =>
                            Navigator.of(context).push(MaterialPageRoute(builder: (_) => ReviewsScreen(user: u))),
                      ),
                  ],
                  // Trajets à venir
                  if (_trips.isNotEmpty) ...[
                    gap,
                    SectionTitle('Prochains trajets de ${u.firstName}'),
                    for (final t in _trips)
                      Padding(
                        padding: const EdgeInsets.only(bottom: 12),
                        child: TripCard(
                          trip: t,
                          onTap: () => Navigator.of(context)
                              .push(MaterialPageRoute(builder: (_) => TripDetailScreen(tripId: t.id))),
                        ),
                      ),
                  ],
                ],
              ),
            ),
    );
  }

  Widget _info(IconData icon, String label, String value) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 7),
        child: Row(children: [
          Icon(icon, size: 20, color: MoovColors.muted),
          const SizedBox(width: 12),
          Expanded(child: Text(label, style: const TextStyle(color: MoovColors.muted))),
          Text(value, style: const TextStyle(fontWeight: FontWeight.w600)),
        ]),
      );
}
