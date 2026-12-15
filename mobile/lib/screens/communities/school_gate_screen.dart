import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../api/moov_api.dart';
import '../../models/models.dart';
import '../../state/auth_provider.dart';
import '../../theme.dart';
import '../../widgets/common.dart';
import 'communities_screen.dart';
import 'join_community_screen.dart';

/// Passage obligatoire tant que l'étudiant n'est pas membre vérifié d'une école :
/// MOOV ne montre que les trajets de son école.
class SchoolGateScreen extends StatefulWidget {
  const SchoolGateScreen({super.key});

  @override
  State<SchoolGateScreen> createState() => _SchoolGateScreenState();
}

class _SchoolGateScreenState extends State<SchoolGateScreen> {
  List<Membership>? _memberships;
  String? _error;
  bool _refreshing = false;

  @override
  void initState() {
    super.initState();
    _load();
    // Juste après l'inscription : le code est déjà parti sur l'email étudiant, on ouvre sa saisie.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      final auth = context.read<AuthProvider>();
      final sent = auth.signupCode;
      final school = auth.chosenSchool;
      auth.signupCode = null;
      if (sent != null && sent['sent'] == true && school != null) {
        _verify(school, codeSent: true, info: sent['detail'] as String?, devCode: sent['dev_code']?.toString());
      }
    });
  }

  Future<void> _load() async {
    setState(() => _error = null);
    try {
      final items = await MoovApi.myCommunities();
      if (mounted) setState(() => _memberships = items);
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    }
  }

  /// Relit le profil : dès qu'une école est vérifiée, l'app s'ouvre toute seule.
  Future<void> _refresh() async {
    setState(() => _refreshing = true);
    try {
      await context.read<AuthProvider>().refreshMe();
      await _load();
    } catch (e) {
      if (mounted) showSnack(context, e.toString(), error: true);
    } finally {
      if (mounted) setState(() => _refreshing = false);
    }
  }

  Future<void> _verify(Community school, {bool codeSent = false, String? info, String? devCode}) async {
    final email = context.read<AuthProvider>().user?.email;
    final accepted = email != null && school.domains.any((d) {
      final host = email.split('@').last.toLowerCase();
      return host == d || host.endsWith('.$d');
    });
    final ok = await Navigator.of(context).push<bool>(MaterialPageRoute(
      builder: (_) => JoinCommunityScreen(
        community: school,
        initialEmail: accepted ? email : null,
        codeAlreadySent: codeSent,
        info: info,
        devCode: devCode,
      ),
    ));
    if (ok == true && mounted) await _refresh();
  }

  Future<void> _pickSchool() async {
    final ok = await Navigator.of(context)
        .push<bool>(MaterialPageRoute(builder: (_) => const PickCommunityScreen()));
    if (ok == true && mounted) await _refresh();
  }

  @override
  Widget build(BuildContext context) {
    final auth = context.watch<AuthProvider>();
    final chosen = auth.chosenSchool;
    final memberships = _memberships;
    final pending = memberships?.where((m) => m.isPending && m.hasCard).toList() ?? [];
    final others = memberships?.where((m) => !(m.isPending && m.hasCard)).toList() ?? [];
    // École choisie à l'inscription, sauf si elle apparaît déjà dans la liste.
    final showChosen = chosen != null && !(memberships ?? []).any((m) => m.community.id == chosen.id);

    return Scaffold(
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: _refresh,
          child: ListView(
            padding: const EdgeInsets.fromLTRB(24, 24, 24, 32),
            children: [
              Row(children: [
                ClipRRect(
                  borderRadius: BorderRadius.circular(12),
                  child: Image.asset('assets/logo.jpeg', width: 44, height: 44),
                ),
                const SizedBox(width: 12),
                const Text('MOOV', style: TextStyle(fontSize: 24, fontWeight: FontWeight.w800, color: MoovColors.blue)),
                const Spacer(),
                TextButton(
                  onPressed: () => context.read<AuthProvider>().logout(),
                  child: const Text('Déconnexion'),
                ),
              ]),
              const SizedBox(height: 28),
              Text('Rejoins ton école', style: Theme.of(context).textTheme.headlineMedium),
              const SizedBox(height: 8),
              Text(
                'Bonjour ${auth.user?.firstName ?? ''} ! Sur MOOV, tu voyages uniquement entre étudiants de ton école. '
                'Vérifie que tu en fais partie pour voir ses trajets et publier les tiens.',
                style: const TextStyle(fontSize: 16, color: MoovColors.muted, height: 1.5),
              ),
              const SizedBox(height: 24),
              if (memberships == null && _error == null)
                const Padding(padding: EdgeInsets.all(24), child: Loading())
              else if (_error != null)
                ErrorView(message: _error!, onRetry: _load)
              else ...[
                for (final m in pending) _pendingCard(m),
                if (showChosen) _schoolCard(chosen, 'Ton école', onTap: () => _verify(chosen)),
                for (final m in others)
                  _schoolCard(
                    m.community,
                    m.isExpired
                        ? 'Nouvelle année : vérifie-toi à nouveau'
                        : (m.rejectionReason.isNotEmpty
                            ? 'Refusé : ${m.rejectionReason}'
                            : (m.schoolEmail.isNotEmpty
                                ? 'Entre le code envoyé à ${m.schoolEmail}'
                                : 'Vérification à terminer')),
                    onTap: () => _verify(m.community),
                  ),
                const SizedBox(height: 8),
                if (pending.isEmpty && (showChosen || others.isNotEmpty)) ...[
                  MoovButton(
                    label: 'Vérifier mon école',
                    icon: Icons.verified_outlined,
                    onPressed: () => _verify(showChosen ? chosen : others.first.community),
                  ),
                  const SizedBox(height: 12),
                  MoovButton(label: 'Choisir une autre école', secondary: true, onPressed: _pickSchool),
                ] else if (pending.isEmpty)
                  MoovButton(label: 'Choisir mon école', icon: Icons.school_outlined, onPressed: _pickSchool)
                else
                  MoovButton(
                    label: 'Actualiser',
                    icon: Icons.refresh,
                    loading: _refreshing,
                    onPressed: _refresh,
                  ),
                const SizedBox(height: 20),
                const InfoCallout(
                  icon: Icons.lock_outline,
                  text: 'Avec l’email de ton école, c’est immédiat (code à 6 chiffres). Avec ta carte étudiant, '
                      'l’équipe MOOV la vérifie sous 48 h et la photo est supprimée ensuite.',
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }

  Widget _schoolCard(Community c, String subtitle, {required VoidCallback onTap}) => MoovCard(
        onTap: onTap,
        child: Row(children: [
          const CircleAvatar(backgroundColor: MoovColors.soft, child: Icon(Icons.school, color: MoovColors.blue)),
          const SizedBox(width: 12),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(c.label, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16)),
              Text(subtitle, style: Theme.of(context).textTheme.bodySmall),
            ]),
          ),
          const Icon(Icons.chevron_right),
        ]),
      );

  Widget _pendingCard(Membership m) => MoovCard(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            const CircleAvatar(backgroundColor: MoovColors.orangeSoft, child: Icon(Icons.schedule, color: MoovColors.orange)),
            const SizedBox(width: 12),
            Expanded(
              child: Text(m.community.label, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16)),
            ),
          ]),
          const SizedBox(height: 10),
          Text(
            'Ta carte étudiant est en cours de vérification. Tu recevras une notification dès qu’elle sera validée. '
            'Tu peux aussi te vérifier tout de suite avec l’email de ton école.',
            style: Theme.of(context).textTheme.bodySmall,
          ),
          Align(
            alignment: Alignment.centerRight,
            child: TextButton(
              onPressed: () => _verify(m.community),
              child: const Text('Utiliser mon email d’école'),
            ),
          ),
        ]),
      );
}
