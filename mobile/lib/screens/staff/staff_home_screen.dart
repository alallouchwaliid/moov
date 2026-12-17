import 'package:flutter/material.dart';

import '../../api/moov_api.dart';
import '../../config.dart';
import '../../theme.dart';
import '../../widgets/common.dart';
import 'staff_cards_screen.dart';
import 'staff_common.dart';
import 'staff_complaints_screen.dart';
import 'staff_reviews_screen.dart';
import 'staff_sos_screen.dart';
import 'staff_user_screen.dart';

/// Onglet « Équipe » : ce qui attend l'équipe MOOV et l'activité de la semaine.
class StaffHomeScreen extends StatefulWidget {
  const StaffHomeScreen({super.key});

  @override
  State<StaffHomeScreen> createState() => StaffHomeScreenState();
}

class StaffHomeScreenState extends State<StaffHomeScreen> {
  Map<String, dynamic>? _data;
  String? _error;

  @override
  void initState() {
    super.initState();
    reload();
  }

  Future<void> reload() async {
    setState(() => _error = null);
    try {
      final d = await MoovApi.staffDashboard();
      if (mounted) setState(() => _data = d);
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    }
  }

  Future<void> _open(Widget screen) async {
    await Navigator.of(context).push(MaterialPageRoute(builder: (_) => screen));
    reload();
  }

  int _n(String key) => (_data?[key] as num?)?.toInt() ?? 0;

  @override
  Widget build(BuildContext context) {
    final d = _data;
    return SafeArea(
      child: d == null
          ? (_error != null ? ErrorView(message: _error!, onRetry: reload) : const Loading())
          : RefreshIndicator(
              onRefresh: reload,
              child: ListView(
                padding: const EdgeInsets.fromLTRB(24, 16, 24, 32),
                children: [
                  Text('Espace équipe', style: Theme.of(context).textTheme.headlineSmall),
                  const Text('Modération et support de MOOV', style: TextStyle(color: MoovColors.muted)),
                  const SizedBox(height: 20),
                  Text('À traiter', style: Theme.of(context).textTheme.titleMedium),
                  const SizedBox(height: 10),
                  GridView(
                    shrinkWrap: true,
                    physics: const NeverScrollableScrollPhysics(),
                    gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                        crossAxisCount: 2, mainAxisSpacing: 12, crossAxisSpacing: 12, mainAxisExtent: 104),
                    children: [
                      _todo(Icons.sos, 'Alertes SOS', _n('sos_open'), MoovColors.red, () => _open(const StaffSosScreen())),
                      _todo(Icons.badge_outlined, 'Cartes à valider', _n('cards_pending'), MoovColors.blue,
                          () => _open(const StaffCardsScreen())),
                      _todo(Icons.support_agent, 'Réclamations', _n('complaints_open'), MoovColors.orange,
                          () => _open(const StaffComplaintsScreen())),
                      _todo(Icons.reviews_outlined, 'Avis signalés', _n('reviews_reported'), MoovColors.navy,
                          () => _open(const StaffReviewsScreen())),
                    ],
                  ),
                  const SizedBox(height: 24),
                  Text('Activité', style: Theme.of(context).textTheme.titleMedium),
                  const SizedBox(height: 10),
                  MoovCard(
                    child: Column(children: [
                      _stat(Icons.groups_outlined, 'Membres actifs', _n('users_total')),
                      _stat(Icons.person_add_alt, 'Nouveaux membres (7 jours)', _n('users_new_week')),
                      _stat(Icons.route, 'Trajets à venir', _n('trips_upcoming')),
                      _stat(Icons.add_road, 'Trajets publiés (7 jours)', _n('trips_week')),
                      _stat(Icons.event_seat_outlined, 'Réservations (7 jours)', _n('bookings_week')),
                      _stat(Icons.block, 'Comptes bloqués', _n('users_blocked')),
                    ]),
                  ),
                  const SizedBox(height: 16),
                  MoovButton(
                    label: 'Rechercher un membre',
                    icon: Icons.person_search,
                    onPressed: () => _open(const StaffUsersScreen()),
                  ),
                  const SizedBox(height: 10),
                  MoovButton(
                    label: 'Back-office avancé',
                    icon: Icons.open_in_new,
                    secondary: true,
                    onPressed: () => openLink(context, apiBaseUrl.replaceFirst(RegExp(r'/api/?$'), '/admin/')),
                  ),
                ],
              ),
            ),
    );
  }

  Widget _todo(IconData icon, String label, int count, Color color, VoidCallback onTap) => Material(
        color: count > 0 ? color.withValues(alpha: 0.1) : MoovColors.bg,
        borderRadius: BorderRadius.circular(18),
        child: InkWell(
          borderRadius: BorderRadius.circular(18),
          onTap: onTap,
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [
                Icon(icon, color: count > 0 ? color : MoovColors.muted),
                const Spacer(),
                Text('$count',
                    style: TextStyle(fontSize: 26, fontWeight: FontWeight.w800, color: count > 0 ? color : MoovColors.muted)),
              ]),
              const Spacer(),
              Text(label, style: const TextStyle(fontWeight: FontWeight.w700)),
            ]),
          ),
        ),
      );

  Widget _stat(IconData icon, String label, int value) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 6),
        child: Row(children: [
          Icon(icon, size: 20, color: MoovColors.muted),
          const SizedBox(width: 12),
          Expanded(child: Text(label)),
          Text('$value', style: const TextStyle(fontWeight: FontWeight.w800)),
        ]),
      );
}
