import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../api/moov_api.dart';
import '../../models/models.dart';
import '../../state/auth_provider.dart';
import '../../theme.dart';
import '../../widgets/common.dart';
import 'join_community_screen.dart';

/// « Mes communautés » : écoles rejointes, statut de vérification, rejoindre une école.
class CommunitiesScreen extends StatefulWidget {
  const CommunitiesScreen({super.key});

  @override
  State<CommunitiesScreen> createState() => _CommunitiesScreenState();
}

class _CommunitiesScreenState extends State<CommunitiesScreen> {
  List<Membership>? _items;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _error = null);
    try {
      final items = await MoovApi.myCommunities();
      if (mounted) setState(() => _items = items);
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    }
  }

  Future<void> _join() async {
    final changed = await Navigator.of(context)
        .push<bool>(MaterialPageRoute(builder: (_) => const PickCommunityScreen()));
    if (changed == true && mounted) {
      await _load();
      if (mounted) await context.read<AuthProvider>().refreshMe();
    }
  }

  Future<void> _open(Membership m) async {
    final changed = await Navigator.of(context)
        .push<bool>(MaterialPageRoute(builder: (_) => JoinCommunityScreen(community: m.community)));
    if (changed == true && mounted) {
      await _load();
      if (mounted) await context.read<AuthProvider>().refreshMe();
    }
  }

  Future<void> _leave(Membership m) async {
    final ok = await confirmDialog(context,
        title: 'Quitter ${m.community.label} ?',
        message: 'Tu ne verras plus les trajets réservés à cette école. Tu pourras la rejoindre à nouveau plus tard.',
        confirm: 'Quitter',
        danger: true);
    if (!ok) return;
    try {
      await MoovApi.leaveCommunity(m.community.id);
      await _load();
      if (mounted) await context.read<AuthProvider>().refreshMe();
    } catch (e) {
      if (mounted) showSnack(context, e.toString(), error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final items = _items;
    return Scaffold(
      appBar: AppBar(title: const Text('Mes communautés')),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _join,
        icon: const Icon(Icons.school_outlined),
        label: const Text('Rejoindre une école'),
      ),
      body: items == null
          ? (_error != null ? ErrorView(message: _error!, onRetry: _load) : const Loading())
          : RefreshIndicator(
              onRefresh: _load,
              child: ListView(
                padding: const EdgeInsets.fromLTRB(24, 8, 24, 96),
                children: [
                  const InfoCallout(
                    icon: Icons.groups_outlined,
                    title: 'Voyage entre étudiants de ton école',
                    text: 'Rejoins la communauté de ton école pour voir les trajets réservés à ses membres '
                        'et proposer les tiens uniquement à tes camarades.',
                  ),
                  const SizedBox(height: 18),
                  if (items.isEmpty)
                    EmptyState(
                      icon: Icons.school_outlined,
                      title: 'Aucune communauté',
                      message: 'Vérifie ton école avec ton email étudiant ou ta carte étudiant.',
                      actionLabel: 'Rejoindre mon école',
                      onAction: _join,
                    )
                  else
                    for (final m in items) _membershipCard(m),
                ],
              ),
            ),
    );
  }

  Widget _membershipCard(Membership m) {
    final c = m.community;
    Widget status;
    String detail;
    if (m.isActive) {
      status = const Pill.green('Vérifié', icon: Icons.verified_outlined);
      detail = m.method == 'email' ? 'Vérifié avec ${m.schoolEmail}' : 'Vérifié avec ta carte étudiant';
      if (m.expiresAt != null) detail += ' · jusqu’au ${m.expiresAt!.day}/${m.expiresAt!.month}/${m.expiresAt!.year}';
    } else if (m.isPending) {
      status = const Pill('En attente', icon: Icons.schedule, color: MoovColors.orange, background: MoovColors.orangeSoft);
      detail = m.hasCard
          ? 'Ta carte est en cours de vérification par l’équipe MOOV.'
          : 'Vérification non terminée : touche pour continuer.';
    } else if (m.isExpired) {
      status = const Pill('Expiré', icon: Icons.history, color: MoovColors.orange, background: MoovColors.orangeSoft);
      detail = 'Nouvelle année universitaire : vérifie-toi à nouveau.';
    } else {
      status = const Pill('Refusé', icon: Icons.block, color: MoovColors.red, background: MoovColors.redSoft);
      detail = m.rejectionReason.isNotEmpty ? m.rejectionReason : 'Vérification refusée. Réessaie.';
    }
    return MoovCard(
      onTap: m.isActive ? null : () => _open(m),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          const CircleAvatar(
            backgroundColor: MoovColors.soft,
            child: Icon(Icons.school, color: MoovColors.blue),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(c.label, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16)),
              Text(c.universityName, style: Theme.of(context).textTheme.bodySmall),
            ]),
          ),
          status,
        ]),
        const SizedBox(height: 10),
        Text(detail, style: Theme.of(context).textTheme.bodySmall),
        Align(
          alignment: Alignment.centerRight,
          child: TextButton(
            onPressed: () => _leave(m),
            style: TextButton.styleFrom(foregroundColor: MoovColors.red),
            child: const Text('Quitter'),
          ),
        ),
      ]),
    );
  }
}

/// Liste des écoles, avec recherche.
class PickCommunityScreen extends StatefulWidget {
  const PickCommunityScreen({super.key, this.selectOnly = false});

  /// Inscription : on choisit seulement l'école (renvoyée), la vérification vient après.
  final bool selectOnly;

  @override
  State<PickCommunityScreen> createState() => _PickCommunityScreenState();
}

class _PickCommunityScreenState extends State<PickCommunityScreen> {
  final _search = TextEditingController();
  List<Community>? _all;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
    _search.addListener(() => setState(() {}));
  }

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    setState(() => _error = null);
    try {
      final all = await MoovApi.communities();
      if (mounted) setState(() => _all = all);
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    }
  }

  List<Community> get _filtered {
    final q = _search.text.trim().toLowerCase();
    final list = _all ?? [];
    if (q.isEmpty) return list;
    return list
        .where((c) => [c.label, c.name, c.universityName, c.universityShort]
            .any((v) => v.toLowerCase().contains(q)))
        .toList();
  }

  @override
  Widget build(BuildContext context) {
    final list = _filtered;
    return Scaffold(
      appBar: AppBar(title: const Text('Choisis ton école')),
      body: _all == null
          ? (_error != null ? ErrorView(message: _error!, onRetry: _load) : const Loading())
          : Column(children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(20, 4, 20, 8),
                child: TextField(
                  controller: _search,
                  decoration: const InputDecoration(
                    hintText: 'ENSA, EMI, UM6P, Marrakech…',
                    prefixIcon: Icon(Icons.search),
                  ),
                ),
              ),
              Expanded(
                child: list.isEmpty
                    ? const EmptyState(
                        icon: Icons.search_off,
                        title: 'École introuvable',
                        message: 'Ton école n’est pas encore dans la liste ? Écris-nous pour l’ajouter.',
                      )
                    : ListView.separated(
                        itemCount: list.length,
                        separatorBuilder: (_, __) => const Divider(height: 1, indent: 72),
                        itemBuilder: (_, i) {
                          final c = list[i];
                          return ListTile(
                            contentPadding: const EdgeInsets.symmetric(horizontal: 20, vertical: 4),
                            leading: const CircleAvatar(
                              backgroundColor: MoovColors.soft,
                              child: Icon(Icons.school_outlined, color: MoovColors.blue),
                            ),
                            title: Text(c.label, style: const TextStyle(fontWeight: FontWeight.w600)),
                            subtitle: Text('${c.universityShort} · ${plural(c.membersCount)}'),
                            trailing: const Icon(Icons.chevron_right),
                            onTap: () async {
                              if (widget.selectOnly) {
                                Navigator.of(context).pop(c);
                                return;
                              }
                              final ok = await Navigator.of(context).push<bool>(
                                  MaterialPageRoute(builder: (_) => JoinCommunityScreen(community: c)));
                              if (ok == true && context.mounted) Navigator.of(context).pop(true);
                            },
                          );
                        },
                      ),
              ),
            ]),
    );
  }

  String plural(int n) => n == 0 ? 'nouvelle communauté' : (n == 1 ? '1 membre' : '$n membres');
}
