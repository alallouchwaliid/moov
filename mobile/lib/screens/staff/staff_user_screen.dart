import 'package:flutter/material.dart';

import '../../api/moov_api.dart';
import '../../models/support_models.dart';
import '../../theme.dart';
import '../../utils/format.dart';
import '../../widgets/common.dart';
import 'staff_common.dart';
import 'staff_complaints_screen.dart';

/// Recherche des membres (nom, email, téléphone) et accès à leur fiche.
class StaffUsersScreen extends StatefulWidget {
  const StaffUsersScreen({super.key});

  @override
  State<StaffUsersScreen> createState() => _StaffUsersScreenState();
}

class _StaffUsersScreenState extends State<StaffUsersScreen> {
  final _search = TextEditingController();
  String _query = '';
  String _filter = 'all';

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Utilisateurs')),
      body: Column(children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(20, 8, 20, 8),
          child: TextField(
            controller: _search,
            textInputAction: TextInputAction.search,
            decoration: InputDecoration(
              prefixIcon: const Icon(Icons.search),
              hintText: 'Nom, email ou téléphone',
              suffixIcon: _query.isEmpty
                  ? null
                  : IconButton(
                      icon: const Icon(Icons.close),
                      onPressed: () => setState(() {
                        _search.clear();
                        _query = '';
                      }),
                    ),
            ),
            onSubmitted: (v) => setState(() => _query = v.trim()),
          ),
        ),
        Expanded(
          child: StaffList<StaffUser>(
            key: ValueKey('$_query|$_filter'),
            load: () => MoovApi.staffUsers(search: _query, blocked: _filter == 'blocked' ? true : null),
            emptyIcon: Icons.person_search,
            emptyTitle: 'Aucun membre trouvé',
            header: FilterChips(
              value: _filter,
              onChanged: (v) => setState(() => _filter = v),
              options: const [('all', 'Tous'), ('blocked', 'Bloqués')],
            ),
            itemBuilder: (context, su, reload) {
              final u = su.user;
              return MoovCard(
                onTap: () async {
                  await Navigator.of(context).push(MaterialPageRoute(builder: (_) => StaffUserScreen(userId: u.id)));
                  reload();
                },
                child: Row(children: [
                  UserAvatar(u, size: 44),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Text(u.fullName, style: const TextStyle(fontWeight: FontWeight.w700)),
                      Text(u.email ?? '', style: Theme.of(context).textTheme.bodySmall),
                      Text('${plural(su.tripsCount, 'trajet')} · ${plural(su.bookingsCount, 'réservation')}'
                          '${su.complaintsCount > 0 ? ' · ${plural(su.complaintsCount, 'signalement')}' : ''}',
                          style: TextStyle(
                              fontSize: 13, color: su.complaintsCount > 0 ? MoovColors.red : MoovColors.muted)),
                    ]),
                  ),
                  if (!u.isActive)
                    const Pill('Bloqué', icon: Icons.block, color: MoovColors.red, background: MoovColors.redSoft)
                  else if (u.isStaff)
                    const Pill('Équipe', icon: Icons.shield_outlined),
                ]),
              );
            },
          ),
        ),
      ]),
    );
  }
}

/// Fiche d'un membre pour l'équipe : coordonnées, activité, signalements, blocage.
class StaffUserScreen extends StatefulWidget {
  const StaffUserScreen({super.key, required this.userId});
  final int userId;

  @override
  State<StaffUserScreen> createState() => _StaffUserScreenState();
}

class _StaffUserScreenState extends State<StaffUserScreen> {
  StaffUser? _su;
  String? _error;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _error = null);
    try {
      final su = await MoovApi.staffUser(widget.userId);
      if (mounted) setState(() => _su = su);
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    }
  }

  Future<void> _toggleBlock() async {
    final u = _su!.user;
    final block = u.isActive;
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(block ? 'Bloquer ${u.firstName} ?' : 'Débloquer ${u.firstName} ?'),
        content: Text(block
            ? 'Il ne pourra plus se connecter. Ses trajets à venir seront annulés et ses passagers prévenus.'
            : 'Il pourra de nouveau se connecter à MOOV.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Annuler')),
          FilledButton(
            onPressed: () => Navigator.pop(ctx, true),
            style: block ? FilledButton.styleFrom(backgroundColor: MoovColors.red) : null,
            child: Text(block ? 'Bloquer' : 'Débloquer'),
          ),
        ],
      ),
    );
    if (ok != true) return;
    setState(() => _busy = true);
    try {
      final su = await MoovApi.staffBlockUser(u.id, block);
      if (!mounted) return;
      setState(() => _su = su);
      showSnack(context, block ? '${u.firstName} est bloqué(e).' : '${u.firstName} est débloqué(e).');
    } catch (e) {
      if (mounted) showSnack(context, e.toString(), error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final su = _su;
    return Scaffold(
      appBar: AppBar(title: Text(su?.user.fullName ?? 'Membre')),
      body: su == null
          ? (_error != null ? ErrorView(message: _error!, onRetry: _load) : const Loading())
          : RefreshIndicator(onRefresh: _load, child: _content(su)),
    );
  }

  Widget _content(StaffUser su) {
    final u = su.user;
    return ListView(
      padding: const EdgeInsets.fromLTRB(24, 8, 24, 32),
      children: [
        Center(child: UserAvatar(u, size: 84)),
        const SizedBox(height: 10),
        Text(u.fullName, textAlign: TextAlign.center, style: Theme.of(context).textTheme.titleLarge),
        Text(ratingText(u), textAlign: TextAlign.center, style: const TextStyle(color: MoovColors.muted)),
        const SizedBox(height: 10),
        Wrap(alignment: WrapAlignment.center, spacing: 8, runSpacing: 8, children: [
          if (!u.isActive) const Pill('Compte bloqué', icon: Icons.block, color: MoovColors.red, background: MoovColors.redSoft),
          if (u.isStaff) const Pill('Équipe MOOV', icon: Icons.shield_outlined),
          for (final c in u.communities) CommunityPill(c),
          if (u.communities.isEmpty)
            const Pill('Aucune école vérifiée', icon: Icons.school_outlined, color: MoovColors.orange,
                background: MoovColors.orangeSoft),
        ]),
        const SizedBox(height: 12),
        infoRow(Icons.mail_outline, 'Email', u.email ?? '',
            onTap: (u.email ?? '').isEmpty ? null : () => openLink(context, 'mailto:${u.email}')),
        infoRow(Icons.phone_outlined, 'Téléphone', u.phone,
            onTap: u.phone.isEmpty ? null : () => callPhone(context, u.phone)),
        infoRow(Icons.calendar_month_outlined, 'Membre depuis',
            u.dateJoined == null ? '' : formatDayLong(u.dateJoined!)),
        infoRow(Icons.login, 'Dernière connexion', formatWhen(su.lastLogin)),
        const SizedBox(height: 8),
        Row(children: [
          _stat('${su.tripsCount}', 'trajets publiés'),
          const SizedBox(width: 10),
          _stat('${su.bookingsCount}', 'réservations'),
          const SizedBox(width: 10),
          _stat('${su.complaintsCount}', 'signalements', alert: su.complaintsCount > 0),
        ]),
        const SizedBox(height: 16),
        if (su.complaintsCount > 0)
          MoovButton(
            label: 'Voir les signalements reçus',
            icon: Icons.flag_outlined,
            secondary: true,
            onPressed: () => Navigator.of(context).push(MaterialPageRoute(
                builder: (_) => StaffComplaintsScreen(targetId: u.id, title: 'Signalements · ${u.firstName}'))),
          ),
        const SizedBox(height: 12),
        if (!u.isStaff || !u.isActive)
          MoovButton(
            label: u.isActive ? 'Bloquer ce compte' : 'Débloquer ce compte',
            icon: u.isActive ? Icons.block : Icons.lock_open,
            danger: u.isActive,
            loading: _busy,
            onPressed: _busy ? null : _toggleBlock,
          ),
      ],
    );
  }

  Widget _stat(String value, String label, {bool alert = false}) => Expanded(
        child: Container(
          padding: const EdgeInsets.symmetric(vertical: 12),
          decoration: BoxDecoration(
              color: alert ? MoovColors.redSoft : MoovColors.bg, borderRadius: BorderRadius.circular(14)),
          child: Column(children: [
            Text(value,
                style: TextStyle(fontSize: 20, fontWeight: FontWeight.w800, color: alert ? MoovColors.red : MoovColors.navy)),
            Text(label, style: const TextStyle(fontSize: 12, color: MoovColors.muted)),
          ]),
        ),
      );
}
