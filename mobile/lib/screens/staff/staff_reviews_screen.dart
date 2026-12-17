import 'package:flutter/material.dart';

import '../../api/moov_api.dart';
import '../../models/support_models.dart';
import '../../theme.dart';
import '../../widgets/common.dart';
import 'staff_common.dart';

/// Avis signalés par les membres : les masquer ou les garder.
class StaffReviewsScreen extends StatelessWidget {
  const StaffReviewsScreen({super.key});

  Future<void> _decide(BuildContext context, StaffReview r, bool hide, VoidCallback reload) async {
    try {
      await MoovApi.staffReviewDecision(r.id, hide);
      if (context.mounted) showSnack(context, hide ? 'Avis masqué.' : 'Avis conservé.');
      reload();
    } catch (e) {
      if (context.mounted) showSnack(context, e.toString(), error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Avis signalés')),
      body: StaffList<StaffReview>(
        load: MoovApi.staffReviews,
        emptyIcon: Icons.reviews_outlined,
        emptyTitle: 'Aucun avis signalé',
        itemBuilder: (context, r, reload) => MoovCard(
          highlight: !r.isHidden,
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              Expanded(
                child: Text('${r.author.fullName} → ${r.target.fullName}',
                    style: const TextStyle(fontWeight: FontWeight.w700)),
              ),
              if (r.isHidden) const Pill('Masqué', icon: Icons.visibility_off, color: MoovColors.muted, background: MoovColors.bg),
            ]),
            const SizedBox(height: 4),
            Stars(r.rating),
            const SizedBox(height: 6),
            Text(r.comment.isEmpty ? '(sans commentaire)' : '« ${r.comment} »'),
            if (r.reportReason.isNotEmpty) ...[
              const SizedBox(height: 6),
              Text('Signalé : ${r.reportReason}', style: const TextStyle(color: MoovColors.red)),
            ],
            const SizedBox(height: 10),
            Row(children: [
              Expanded(
                child: OutlinedButton(
                  onPressed: () => _decide(context, r, false, reload),
                  child: const Text('Garder l’avis'),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: FilledButton(
                  onPressed: r.isHidden ? null : () => _decide(context, r, true, reload),
                  style: FilledButton.styleFrom(backgroundColor: MoovColors.red),
                  child: const Text('Masquer'),
                ),
              ),
            ]),
          ]),
        ),
      ),
    );
  }
}
