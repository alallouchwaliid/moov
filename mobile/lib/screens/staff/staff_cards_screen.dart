import 'package:flutter/material.dart';

import '../../api/moov_api.dart';
import '../../models/support_models.dart';
import '../../theme.dart';
import '../../widgets/common.dart';
import 'staff_common.dart';
import 'staff_user_screen.dart';

/// Cartes étudiant à valider : photo en grand, puis Valider ou Refuser (avec motif).
class StaffCardsScreen extends StatefulWidget {
  const StaffCardsScreen({super.key});

  @override
  State<StaffCardsScreen> createState() => _StaffCardsScreenState();
}

class _StaffCardsScreenState extends State<StaffCardsScreen> {
  String _status = 'pending';
  final Set<int> _busy = {};

  Future<void> _decide(StaffCard c, bool approve, VoidCallback reload) async {
    String reason = '';
    if (!approve) {
      final r = await askText(context,
          title: 'Refuser la carte',
          hint: 'Motif envoyé à l’étudiant',
          confirm: 'Refuser',
          required: true,
          suggestions: const ['Photo floue', 'Carte expirée', 'Nom différent du compte', 'Pas une carte étudiant']);
      if (r == null) return;
      reason = r;
    }
    setState(() => _busy.add(c.id));
    try {
      await MoovApi.staffCardDecision(c.id, approve, reason: reason);
      if (mounted) showSnack(context, approve ? '${c.user.firstName} est validé(e).' : 'Carte refusée.');
      reload();
    } catch (e) {
      if (mounted) showSnack(context, e.toString(), error: true);
    } finally {
      if (mounted) setState(() => _busy.remove(c.id));
    }
  }

  void _zoom(String url) {
    showDialog<void>(
      context: context,
      builder: (ctx) => Dialog(
        insetPadding: const EdgeInsets.all(12),
        child: InteractiveViewer(maxScale: 5, child: Image.network(url, fit: BoxFit.contain)),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Cartes étudiant')),
      body: StaffList<StaffCard>(
        key: ValueKey(_status),
        load: () => MoovApi.staffCards(status: _status),
        emptyIcon: Icons.badge_outlined,
        emptyTitle: _status == 'pending' ? 'Aucune carte à valider' : 'Aucune carte',
        header: FilterChips(
          value: _status,
          onChanged: (v) => setState(() => _status = v),
          options: const [('pending', 'À valider'), ('verified', 'Validées'), ('rejected', 'Refusées')],
        ),
        itemBuilder: (context, c, reload) => MoovCard(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            InkWell(
              onTap: () => Navigator.of(context)
                  .push(MaterialPageRoute(builder: (_) => StaffUserScreen(userId: c.user.id))),
              child: Row(children: [
                UserAvatar(c.user, size: 44),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(c.user.fullName, style: const TextStyle(fontWeight: FontWeight.w700)),
                    Text(c.user.email ?? '', style: Theme.of(context).textTheme.bodySmall),
                    Text('École : ${c.community}', style: const TextStyle(color: MoovColors.blue, fontSize: 13)),
                  ]),
                ),
                Text(formatWhen(c.createdAt), style: Theme.of(context).textTheme.bodySmall),
              ]),
            ),
            const SizedBox(height: 12),
            if (c.cardUrl.isNotEmpty)
              GestureDetector(
                onTap: () => _zoom(c.cardUrl),
                child: ClipRRect(
                  borderRadius: BorderRadius.circular(12),
                  child: Container(
                    color: MoovColors.bg,
                    height: 200,
                    width: double.infinity,
                    child: Image.network(c.cardUrl, fit: BoxFit.contain,
                        errorBuilder: (_, __, ___) => const Center(child: Text('Photo indisponible'))),
                  ),
                ),
              )
            else
              Text(c.status == 'pending' ? 'Pas de photo.' : 'Photo supprimée après décision (données personnelles).',
                  style: Theme.of(context).textTheme.bodySmall),
            if (c.rejectionReason.isNotEmpty) ...[
              const SizedBox(height: 8),
              Text('Motif du refus : ${c.rejectionReason}', style: const TextStyle(color: MoovColors.red)),
            ],
            if (c.status == 'pending') ...[
              const SizedBox(height: 12),
              Row(children: [
                Expanded(
                  child: OutlinedButton(
                    onPressed: _busy.contains(c.id) ? null : () => _decide(c, false, reload),
                    style: OutlinedButton.styleFrom(foregroundColor: MoovColors.red, minimumSize: const Size(0, 44)),
                    child: const Text('Refuser'),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: FilledButton(
                    onPressed: _busy.contains(c.id) ? null : () => _decide(c, true, reload),
                    style: FilledButton.styleFrom(minimumSize: const Size(0, 44)),
                    child: const Text('Valider'),
                  ),
                ),
              ]),
            ],
          ]),
        ),
      ),
    );
  }
}
