import 'package:flutter/material.dart';

import '../../api/moov_api.dart';
import '../../models/support_models.dart';
import '../../theme.dart';
import '../../widgets/common.dart';
import '../profile/support_screen.dart';
import '../trip/trip_detail_screen.dart';
import 'staff_common.dart';
import 'staff_user_screen.dart';

const _kindIcons = {'user': Icons.person_off_outlined, 'trip': Icons.flag_outlined, 'support': Icons.support_agent};

String complaintSubject(Complaint c) => c.kind == 'user' && c.targetUser != null
    ? 'Signalement de ${c.targetUser!.fullName}'
    : c.kind == 'trip' && c.trip != null
        ? 'Trajet ${c.trip!.route}'
        : 'Demande d’aide';

/// Réclamations reçues : signalements d'utilisateurs, de trajets et demandes au support.
class StaffComplaintsScreen extends StatefulWidget {
  const StaffComplaintsScreen({super.key, this.targetId, this.title = 'Réclamations'});

  /// Seulement les signalements visant ce membre (depuis sa fiche).
  final int? targetId;
  final String title;

  @override
  State<StaffComplaintsScreen> createState() => _StaffComplaintsScreenState();
}

class _StaffComplaintsScreenState extends State<StaffComplaintsScreen> {
  late String _status = widget.targetId == null ? 'active' : 'all';

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(widget.title)),
      body: StaffList<Complaint>(
        key: ValueKey(_status),
        load: () => MoovApi.staffComplaints(status: _status, targetId: widget.targetId),
        emptyIcon: Icons.support_agent,
        emptyTitle: _status == 'active' ? 'Aucune réclamation à traiter' : 'Aucune réclamation',
        header: FilterChips(
          value: _status,
          onChanged: (v) => setState(() => _status = v),
          options: const [('active', 'À traiter'), ('resolved', 'Résolues'), ('rejected', 'Classées'), ('all', 'Toutes')],
        ),
        itemBuilder: (context, c, reload) => MoovCard(
          highlight: !c.isClosed,
          onTap: () async {
            await Navigator.of(context)
                .push(MaterialPageRoute(builder: (_) => StaffComplaintScreen(complaint: c)));
            reload();
          },
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            CircleAvatar(
              backgroundColor: MoovColors.soft,
              child: Icon(_kindIcons[c.kind] ?? Icons.help_outline, color: MoovColors.blue),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(complaintSubject(c), style: const TextStyle(fontWeight: FontWeight.w700)),
                Text('${c.categoryLabel} · par ${c.author?.fullName ?? '?'}',
                    style: Theme.of(context).textTheme.bodySmall),
                const SizedBox(height: 4),
                Text(c.message, maxLines: 2, overflow: TextOverflow.ellipsis),
                const SizedBox(height: 6),
                Row(children: [
                  complaintStatusPill(c),
                  const Spacer(),
                  Text(formatWhen(c.createdAt), style: Theme.of(context).textTheme.bodySmall),
                ]),
              ]),
            ),
          ]),
        ),
      ),
    );
  }
}

/// Fiche d'une réclamation : contexte, message, réponse de l'équipe et statut.
class StaffComplaintScreen extends StatefulWidget {
  const StaffComplaintScreen({super.key, required this.complaint});
  final Complaint complaint;

  @override
  State<StaffComplaintScreen> createState() => _StaffComplaintScreenState();
}

class _StaffComplaintScreenState extends State<StaffComplaintScreen> {
  late Complaint _c = widget.complaint;
  late final _reply = TextEditingController(text: widget.complaint.staffReply);
  late String _status = widget.complaint.status == 'open' ? 'in_progress' : widget.complaint.status;
  bool _saving = false;

  @override
  void dispose() {
    _reply.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    setState(() => _saving = true);
    try {
      final c = await MoovApi.staffUpdateComplaint(_c.id, status: _status, reply: _reply.text.trim());
      if (!mounted) return;
      setState(() => _c = c);
      showSnack(context, _reply.text.trim().isEmpty ? 'Statut enregistré.' : 'Réponse envoyée à ${c.author?.firstName}.');
    } catch (e) {
      if (mounted) showSnack(context, e.toString(), error: true);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  void _openUser(int id) =>
      Navigator.of(context).push(MaterialPageRoute(builder: (_) => StaffUserScreen(userId: id)));

  @override
  Widget build(BuildContext context) {
    final c = _c;
    return Scaffold(
      appBar: AppBar(title: Text(c.kindLabel)),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(24, 8, 24, 32),
        children: [
          Row(children: [
            Expanded(child: Text(complaintSubject(c), style: Theme.of(context).textTheme.titleLarge)),
            complaintStatusPill(c),
          ]),
          const SizedBox(height: 4),
          Text('${c.categoryLabel} · ${formatWhen(c.createdAt)}', style: Theme.of(context).textTheme.bodySmall),
          const SizedBox(height: 12),
          MoovCard(soft: true, child: Text(c.message, style: const TextStyle(fontSize: 15))),
          const SizedBox(height: 8),
          if (c.author != null)
            infoRow(Icons.person_outline, 'Envoyée par · ${c.author!.email ?? ''}', c.author!.fullName,
                onTap: () => _openUser(c.author!.id)),
          if (c.targetUser != null)
            infoRow(Icons.person_off_outlined, 'Membre signalé · ${c.targetUser!.email ?? ''}', c.targetUser!.fullName,
                color: MoovColors.red, onTap: () => _openUser(c.targetUser!.id)),
          if (c.trip != null)
            infoRow(Icons.route, 'Trajet · ${formatWhen(c.trip!.departureTime)}', c.trip!.route,
                onTap: () => Navigator.of(context)
                    .push(MaterialPageRoute(builder: (_) => TripDetailScreen(tripId: c.trip!.id)))),
          if (c.handledBy.isNotEmpty)
            infoRow(Icons.badge_outlined, 'Traitée par', c.handledBy, color: MoovColors.muted),
          const Divider(height: 32),
          Text('Réponse et suivi', style: Theme.of(context).textTheme.titleMedium),
          const SizedBox(height: 10),
          Wrap(spacing: 8, children: [
            for (final (v, label) in const [('in_progress', 'En cours'), ('resolved', 'Résolue'), ('rejected', 'Classée')])
              ChoiceChip(label: Text(label), selected: _status == v, onSelected: (_) => setState(() => _status = v)),
          ]),
          const SizedBox(height: 12),
          TextField(
            controller: _reply,
            maxLines: 4,
            decoration: const InputDecoration(
              labelText: 'Réponse à l’auteur (facultatif)',
              helperText: 'Elle lui est envoyée en notification et visible dans « Aide et réclamations ».',
              alignLabelWithHint: true,
            ),
          ),
          const SizedBox(height: 16),
          MoovButton(label: 'Enregistrer', icon: Icons.check, loading: _saving, onPressed: _saving ? null : _save),
        ],
      ),
    );
  }
}
