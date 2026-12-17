import 'package:flutter/material.dart';

import '../../api/moov_api.dart';
import '../../models/support_models.dart';
import '../../theme.dart';
import '../../utils/format.dart';
import '../../widgets/common.dart';
import '../../widgets/report_sheet.dart';

/// Couleurs du statut d'une réclamation.
Widget complaintStatusPill(Complaint c) {
  switch (c.status) {
    case 'resolved':
      return Pill.green(c.statusLabel, icon: Icons.check_circle_outline);
    case 'rejected':
      return Pill(c.statusLabel, icon: Icons.block, color: MoovColors.muted, background: MoovColors.bg);
    case 'in_progress':
      return Pill(c.statusLabel, icon: Icons.autorenew, color: MoovColors.blue);
    default:
      return Pill(c.statusLabel, icon: Icons.schedule, color: MoovColors.orange, background: MoovColors.orangeSoft);
  }
}

/// « Aide et réclamations » : mes demandes au support, mes signalements et les réponses de l'équipe.
class SupportScreen extends StatefulWidget {
  const SupportScreen({super.key});

  @override
  State<SupportScreen> createState() => _SupportScreenState();
}

class _SupportScreenState extends State<SupportScreen> {
  List<Complaint>? _items;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _error = null);
    try {
      final items = await MoovApi.myComplaints();
      if (mounted) setState(() => _items = items);
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    }
  }

  Future<void> _new() async {
    if (await showReportSheet(context, kind: 'support', title: 'Contacter le support')) _load();
  }

  @override
  Widget build(BuildContext context) {
    final items = _items;
    return Scaffold(
      appBar: AppBar(title: const Text('Aide et réclamations')),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _new,
        icon: const Icon(Icons.add),
        label: const Text('Nouvelle demande'),
      ),
      body: _error != null
          ? ErrorView(message: _error!, onRetry: _load)
          : items == null
              ? const Loading()
              : RefreshIndicator(
                  onRefresh: _load,
                  child: items.isEmpty
                      ? ListView(children: const [
                          SizedBox(height: 60),
                          EmptyState(
                            icon: Icons.support_agent,
                            title: 'Aucune demande',
                            message: 'Un problème avec l’app, ton compte ou un trajet ? Écris à l’équipe MOOV.',
                          ),
                        ])
                      : ListView.separated(
                          padding: const EdgeInsets.fromLTRB(24, 8, 24, 100),
                          itemCount: items.length,
                          separatorBuilder: (_, __) => const SizedBox(height: 12),
                          itemBuilder: (_, i) => _tile(items[i]),
                        ),
                ),
    );
  }

  Widget _tile(Complaint c) {
    final subject = c.kind == 'user' && c.targetUser != null
        ? 'Signalement de ${c.targetUser!.fullName}'
        : c.kind == 'trip' && c.trip != null
            ? 'Trajet ${c.trip!.route}'
            : c.kindLabel;
    return MoovCard(
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          Expanded(child: Text(subject, style: const TextStyle(fontWeight: FontWeight.w700))),
          complaintStatusPill(c),
        ]),
        const SizedBox(height: 4),
        Text('${c.categoryLabel}${c.createdAt == null ? '' : ' · ${formatDayShort(c.createdAt!)}'}',
            style: Theme.of(context).textTheme.bodySmall),
        const SizedBox(height: 8),
        Text(c.message),
        if (c.staffReply.isNotEmpty) ...[
          const SizedBox(height: 10),
          Container(
            width: double.infinity,
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(color: MoovColors.soft, borderRadius: BorderRadius.circular(12)),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              const Text('Réponse de l’équipe MOOV',
                  style: TextStyle(fontWeight: FontWeight.w700, color: MoovColors.blue)),
              const SizedBox(height: 4),
              Text(c.staffReply),
            ]),
          ),
        ],
      ]),
    );
  }
}
